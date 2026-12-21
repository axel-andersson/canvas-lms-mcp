"""ChunkStore: replacing a course, literal search and nearest vectors (search-plan.md, steps 3
and 5)."""

import sqlite3
import unicodedata
from pathlib import Path

import pytest
from canvas_mcp.canvas.models import Kind, Ref
from canvas_mcp.index.chunk import PartChunker
from canvas_mcp.index.models import Chunk
from canvas_mcp.index.store.connect import load_vec
from canvas_mcp.index.store.store import ChunkStore
from index_fakes import FakeEmbedder, samples, vectors


def _chunk(course_id: str, number: int, text: str, **fields: object) -> Chunk:
    values: dict[str, object] = {
        "chunk_id": f"{course_id}:page:p{number}:0",
        "course_id": course_id,
        "ref": Ref(kind=Kind.PAGE, id=f"p{number}"),
        "title": f"Page {number}",
        "url": None,
        "parts": None,
        "label": None,
        "text": text,
    }
    return Chunk(**(values | fields))


def _course_chunks() -> list[Chunk]:
    chunker = PartChunker(1500, 80, FakeEmbedder().count_tokens)
    return [chunk for parsed in samples().values() for chunk in chunker.chunk(parsed, "7")]


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "search.db"


@pytest.fixture
def writer(path: Path) -> ChunkStore:
    store = ChunkStore.writer(path, FakeEmbedder.dim)
    _replace(store, "7", _course_chunks())
    return store


@pytest.fixture
def reader(writer: ChunkStore, path: Path) -> ChunkStore:
    return ChunkStore.reader(path)


def _replace(store: ChunkStore, course_id: str, chunks: list[Chunk]) -> None:
    store.replace_course(course_id, chunks, vectors(chunks))


def _refs(store: ChunkStore, query: str, courses: list[str]) -> list[str]:
    return [str(hit.chunk.ref) for hit in store.literal(query, 10, courses)]


def _nearest(store: ChunkStore, query: str, courses: list[str]) -> list[str]:
    vector = FakeEmbedder().embed_query(query)
    return [str(hit.chunk.ref) for hit in store.nearest(vector, 10, courses)]


def _count(path: Path, table: str) -> int:
    conn = sqlite3.connect(path)
    load_vec(conn)
    counts = {
        "items": "SELECT count(*) FROM items",
        "chunks": "SELECT count(*) FROM chunks",
        "chunks_fts": "SELECT count(*) FROM chunks_fts",
        "chunks_vec": "SELECT count(*) FROM chunks_vec",
    }
    return conn.execute(counts[table]).fetchone()[0]


def test_a_fake_course_is_searchable_read_only(reader: ChunkStore) -> None:
    hits = reader.literal("tokeniser", 10, ["7"])

    assert hits
    assert str(hits[0].chunk.ref) == "assignment:9"
    assert all(hit.score > 0 for hit in hits)


def test_better_matches_score_higher(reader: ChunkStore) -> None:
    scores = [hit.score for hit in reader.literal("Labs forum questions", 10, ["7"])]

    assert scores == sorted(scores, reverse=True)


def test_get_returns_the_stored_chunk(writer: ChunkStore) -> None:
    for chunk in _course_chunks():
        stored = writer.get(chunk.chunk_id)
        assert stored is not None
        assert stored.model_dump() == chunk.model_dump()

    assert writer.get("7:page:missing:0") is None


def test_other_courses_never_appear(writer: ChunkStore) -> None:
    _replace(writer, "8", [_chunk("8", 1, "tokeniser in another course")])

    assert all(hit.chunk.course_id == "7" for hit in writer.literal("tokeniser", 50, ["7"]))
    assert {hit.chunk.course_id for hit in writer.literal("tokeniser", 50, ["7", "8"])} == {
        "7",
        "8",
    }


def test_indexing_twice_leaves_no_duplicates(writer: ChunkStore, path: Path) -> None:
    tables = ("items", "chunks", "chunks_fts", "chunks_vec")
    before = {table: _count(path, table) for table in tables}
    _replace(writer, "7", _course_chunks())

    assert {table: _count(path, table) for table in before} == before
    assert before["items"] == len(samples())


def test_a_reader_sees_the_old_course_until_commit(
    writer: ChunkStore, reader: ChunkStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    old = _refs(reader, "tokeniser", ["7"])
    insert = writer._insert_chunks

    def insert_and_look(chunks: list[Chunk], chunk_vectors: list[list[float]]) -> None:
        insert(chunks, chunk_vectors)
        assert _refs(reader, "tokeniser", ["7"]) == old  # deleted and inserted, not committed

    monkeypatch.setattr(writer, "_insert_chunks", insert_and_look)
    _replace(writer, "7", [_chunk("7", 1, "something new")])

    assert _refs(reader, "tokeniser", ["7"]) == []
    assert _refs(reader, "new", ["7"]) == ["page:p1"]


def test_a_failed_replace_keeps_the_old_course(writer: ChunkStore) -> None:
    duplicate = _chunk("7", 1, "first")
    with pytest.raises(sqlite3.IntegrityError):
        _replace(writer, "7", [duplicate, duplicate])

    assert _refs(writer, "tokeniser", ["7"])


def test_chunks_of_another_course_are_refused(writer: ChunkStore) -> None:
    with pytest.raises(ValueError, match="other courses"):
        _replace(writer, "7", [_chunk("8", 1, "text")])


def test_courses_must_not_be_empty(reader: ChunkStore) -> None:
    with pytest.raises(ValueError, match="courses"):
        reader.literal("tokeniser", 10, [])


def test_nothing_searchable_returns_no_hits(reader: ChunkStore) -> None:
    assert reader.literal('?! "" *', 10, ["7"]) == []


@pytest.mark.parametrize("n", [0, -1])
def test_n_below_one_returns_one_hit(path: Path, n: int) -> None:
    store = ChunkStore.writer(path, FakeEmbedder.dim)
    chunks = [_chunk("7", number, "common word") for number in range(3)]
    _replace(store, "7", chunks)

    assert len(store.literal("common", n, ["7"])) == 1


def test_text_is_cleaned_before_it_is_stored(path: Path) -> None:
    store = ChunkStore.writer(path, FakeEmbedder.dim)
    nfd = unicodedata.normalize("NFD", "får")
    chunk = _chunk("7", 1, f"Vi {nfd}\x00 gå\tut\n", title=" Week\n 2 ", label="A \t B")
    _replace(store, "7", [chunk])

    stored = store.get(chunk.chunk_id)
    assert stored is not None
    assert stored.text == unicodedata.normalize("NFC", "Vi får gå\tut\n")
    assert (stored.title, stored.label) == ("Week 2", "A B")
    assert _refs(store, nfd, ["7"]) == ["page:p1"]
    assert _refs(store, "far", ["7"]) == []


def test_recreate_empties_the_index_for_running_readers(
    writer: ChunkStore, reader: ChunkStore
) -> None:
    assert _refs(reader, "tokeniser", ["7"])

    writer.recreate()

    assert _refs(reader, "tokeniser", ["7"]) == []


def test_a_read_only_store_cannot_write(reader: ChunkStore) -> None:
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        reader.replace_course("7", [], [])


def test_a_read_only_store_cannot_recreate(reader: ChunkStore) -> None:
    with pytest.raises(sqlite3.OperationalError, match="read-only"):
        reader.recreate()


def test_nearest_finds_chunks_that_share_words(reader: ChunkStore) -> None:
    hits = reader.nearest(FakeEmbedder().embed_query("Slide text attention transformers"), 3, ["7"])

    assert str(hits[0].chunk.ref) == "file:12"
    assert len(hits) == 3
    assert all(-1.0 <= hit.score <= 1.0 + 1e-6 for hit in hits)
    assert [hit.score for hit in hits] == sorted((hit.score for hit in hits), reverse=True)


def test_nearest_scores_identical_text_as_one(path: Path) -> None:
    store = ChunkStore.writer(path, FakeEmbedder.dim)
    _replace(store, "7", [_chunk("7", 1, "attention heads"), _chunk("7", 2, "exam dates")])

    best = store.nearest(FakeEmbedder().embed_query("attention heads"), 1, ["7"])[0]
    assert str(best.chunk.ref) == "page:p1"
    assert best.score == pytest.approx(1.0, abs=1e-6)


def test_nearest_never_returns_other_courses(writer: ChunkStore) -> None:
    _replace(writer, "8", [_chunk("8", 1, "Slide text attention transformers")])

    vector = FakeEmbedder().embed_query("Slide text attention transformers")
    assert {hit.chunk.course_id for hit in writer.nearest(vector, 50, ["7"])} == {"7"}
    assert {hit.chunk.course_id for hit in writer.nearest(vector, 50, ["8"])} == {"8"}


def test_nearest_needs_courses(reader: ChunkStore) -> None:
    with pytest.raises(ValueError, match="courses"):
        reader.nearest(FakeEmbedder().embed_query("x"), 10, [])


def test_vectors_must_match_the_chunks(writer: ChunkStore) -> None:
    with pytest.raises(ValueError, match="vectors"):
        writer.replace_course("7", [_chunk("7", 1, "text")], [])

    assert _refs(writer, "tokeniser", ["7"])


def test_recreate_empties_the_vectors(writer: ChunkStore, reader: ChunkStore) -> None:
    writer.recreate()

    assert _nearest(reader, "tokeniser", ["7"]) == []


def test_a_bad_dimension_is_refused(path: Path) -> None:
    with pytest.raises(ValueError, match="dimension"):
        ChunkStore.writer(path, 0)
