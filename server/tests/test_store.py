"""ChunkStore: replacing a course and literal search (search-plan.md, step 3)."""

import sqlite3
import unicodedata
from pathlib import Path

import pytest
from canvas_mcp.canvas.models import Kind, Ref
from canvas_mcp.index.chunk import PartChunker, estimate_tokens
from canvas_mcp.index.models import Chunk
from canvas_mcp.index.store.store import MAX_N, ChunkStore
from index_fakes import samples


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
    chunker = PartChunker(1500, 80, estimate_tokens)
    return [chunk for parsed in samples().values() for chunk in chunker.chunk(parsed, "7")]


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "search.db"


@pytest.fixture
def writer(path: Path) -> ChunkStore:
    store = ChunkStore(path, read_only=False)
    store.replace_course("7", _course_chunks())
    return store


@pytest.fixture
def reader(writer: ChunkStore, path: Path) -> ChunkStore:
    return ChunkStore(path, read_only=True)


def _refs(store: ChunkStore, query: str, courses: list[str]) -> list[str]:
    return [str(hit.chunk.ref) for hit in store.literal(query, 10, courses)]


def _count(path: Path, table: str) -> int:
    conn = sqlite3.connect(path)
    counts = {
        "items": "SELECT count(*) FROM items",
        "chunks": "SELECT count(*) FROM chunks",
        "chunks_fts": "SELECT count(*) FROM chunks_fts",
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
        assert writer.get(chunk.chunk_id) == chunk

    assert writer.get("7:page:missing:0") is None


def test_other_courses_never_appear(writer: ChunkStore) -> None:
    writer.replace_course("8", [_chunk("8", 1, "tokeniser in another course")])

    assert all(hit.chunk.course_id == "7" for hit in writer.literal("tokeniser", 50, ["7"]))
    assert {hit.chunk.course_id for hit in writer.literal("tokeniser", 50, ["7", "8"])} == {
        "7",
        "8",
    }


def test_indexing_twice_leaves_no_duplicates(writer: ChunkStore, path: Path) -> None:
    before = {table: _count(path, table) for table in ("items", "chunks", "chunks_fts")}
    writer.replace_course("7", _course_chunks())

    assert {table: _count(path, table) for table in before} == before
    assert before["items"] == len(samples())


def test_a_reader_sees_the_old_course_until_commit(
    writer: ChunkStore, reader: ChunkStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    old = _refs(reader, "tokeniser", ["7"])
    insert = writer._insert_chunks

    def insert_and_look(chunks: list[Chunk]) -> None:
        insert(chunks)
        assert _refs(reader, "tokeniser", ["7"]) == old  # deleted and inserted, not committed

    monkeypatch.setattr(writer, "_insert_chunks", insert_and_look)
    writer.replace_course("7", [_chunk("7", 1, "something new")])

    assert _refs(reader, "tokeniser", ["7"]) == []
    assert _refs(reader, "new", ["7"]) == ["page:p1"]


def test_a_failed_replace_keeps_the_old_course(writer: ChunkStore) -> None:
    duplicate = _chunk("7", 1, "first")
    with pytest.raises(sqlite3.IntegrityError):
        writer.replace_course("7", [duplicate, duplicate])

    assert _refs(writer, "tokeniser", ["7"])


def test_chunks_of_another_course_are_refused(writer: ChunkStore) -> None:
    with pytest.raises(ValueError, match="other courses"):
        writer.replace_course("7", [_chunk("8", 1, "text")])


def test_courses_must_not_be_empty(reader: ChunkStore) -> None:
    with pytest.raises(ValueError, match="courses"):
        reader.literal("tokeniser", 10, [])


def test_nothing_searchable_returns_no_hits(reader: ChunkStore) -> None:
    assert reader.literal('?! "" *', 10, ["7"]) == []


def test_n_is_clamped(path: Path) -> None:
    store = ChunkStore(path, read_only=False)
    chunks = [_chunk("7", number, "common word") for number in range(MAX_N + 5)]
    store.replace_course("7", chunks)

    assert len(store.literal("common", 0, ["7"])) == 1
    assert len(store.literal("common", 10_000, ["7"])) == MAX_N


def test_text_is_cleaned_before_it_is_stored(path: Path) -> None:
    store = ChunkStore(path, read_only=False)
    nfd = unicodedata.normalize("NFD", "får")
    chunk = _chunk("7", 1, f"Vi {nfd}\x00 gå\tut\n", title=" Week\n 2 ", label="A \t B")
    store.replace_course("7", [chunk])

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
        reader.replace_course("7", [])
