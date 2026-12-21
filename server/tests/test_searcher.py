"""The search tool end to end: a search.db in tmp_path, searched through the MCP server. The
embedder is always FakeEmbedder, with the model name in its id."""

import asyncio
import json
import logging
from contextlib import closing
from pathlib import Path

import pymupdf
import pytest
from canvas_mcp.canvas.models import File, Page, Ref
from canvas_mcp.config import Settings
from canvas_mcp.index.manifest import REBUILD_HINT, Manifest
from canvas_mcp.index.models import Chunk, Edge, Hit
from canvas_mcp.index.store import db_path
from canvas_mcp.index.store.store import ChunkStore
from canvas_mcp.tools import register_tools
from canvas_mcp.tools.search import searcher
from canvas_mcp.tools.search.searcher import CORRUPT_INDEX, NO_INDEX
from fakes import FakeCourse
from index_fakes import FakeEmbedder, vectors
from mcp.server.mcpserver import MCPServer
from test_web import Site, make_fetcher

COURSE = "1"
BOOK_PDF = "web:https://book.test/slp/1.pdf"  # served by test_web.Site


def _fake_embedder(name: str, model: str) -> FakeEmbedder:
    embedder = FakeEmbedder()
    embedder.id = f"fake:{model}"
    return embedder


@pytest.fixture(autouse=True)
def fake_embedder(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(searcher, "make_embedder", _fake_embedder)


def _settings(tmp_path: Path, **values: object) -> Settings:
    return Settings(
        _env_file=None,
        base_url="https://canvas.test",
        course_id=COURSE,
        data_dir=tmp_path,
        **values,
    )


def _chunk(ref: str, text: str, course: str = COURSE) -> Chunk:
    return Chunk(
        chunk_id=f"{course}:{ref}:0",
        course_id=course,
        ref=Ref.parse(ref),
        title=ref,
        url=None,
        parts=None,
        label=None,
        text=text,
    )


def _index(settings: Settings, chunks: list[Chunk]) -> None:
    store = ChunkStore.writer(db_path(settings.data_dir), FakeEmbedder.dim)
    for course in {chunk.course_id for chunk in chunks}:
        course_chunks = [chunk for chunk in chunks if chunk.course_id == course]
        store.replace_course(course, course_chunks, vectors(course_chunks))
    embedder = _fake_embedder(settings.embedder, settings.embed_model)
    store.write_meta(Manifest.for_settings(settings, embedder.id, embedder.dim).as_meta())
    store.close()


def _server(settings: Settings, course: FakeCourse | None = None) -> MCPServer:
    mcp = MCPServer("t")
    register_tools(mcp, settings, course or FakeCourse(), web=make_fetcher(Site()))
    return mcp


def _call(mcp: MCPServer, tool: str, **arguments: object) -> str:
    return asyncio.run(mcp.call_tool(tool, arguments)).content[0].text


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    settings = _settings(tmp_path, search_k=2)
    _index(
        settings,
        [
            _chunk("page:lab", "The tokeniser lab is due on Friday."),
            _chunk("page:exam", "The exam covers the tokeniser and parsing."),
            _chunk("page:notes", "Tokeniser notes for the lab."),
            _chunk("assignment:9", "Write a tokeniser.", course="2"),
            _chunk(BOOK_PDF, "Chapter one: the tokeniser."),
        ],
    )
    return settings


def test_search_returns_the_best_k_hits(settings: Settings) -> None:
    out = _call(_server(settings), "search", query="tokeniser lab")

    assert out.startswith('<results query="tokeniser lab" count="2">')
    assert 'ref="page:lab"' in out
    assert 'course="2"' not in out  # another course's chunks never appear


def test_literal_search_without_matches(settings: Settings) -> None:
    literal = settings.model_copy(update={"literal": True, "semantic": False})

    assert "No passages matched" in _call(_server(literal), "search", query="zebra")
    assert 'count="0"' in _call(_server(literal), "search", query="!!!")


def test_course_argument_in_scope(settings: Settings) -> None:
    assert 'ref="page:lab"' in _call(_server(settings), "search", query="lab", course=COURSE)


def test_other_course_is_refused_without_a_query(settings: Settings, monkeypatch) -> None:
    monkeypatch.setattr(ChunkStore, "literal", lambda *args: pytest.fail("query ran"))

    out = _call(_server(settings), "search", query="tokeniser", course="2")

    assert out == "Course 2 is not indexed on this server. Indexed: 1."


def test_index_built_after_startup_starts_working(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    mcp = _server(settings)
    assert _call(mcp, "search", query="lab") == NO_INDEX

    _index(settings, [_chunk("page:lab", "The lab.")])

    assert 'ref="page:lab"' in _call(mcp, "search", query="lab")


def test_corrupt_index_gives_the_rebuild_hint(tmp_path: Path, caplog) -> None:
    settings = _settings(tmp_path)
    db_path(tmp_path).write_bytes(b"not a database, just garbage bytes" * 100)

    with caplog.at_level(logging.ERROR):
        out = _call(_server(settings), "search", query="lab")

    assert out == CORRUPT_INDEX
    assert REBUILD_HINT in out
    assert str(tmp_path) not in out
    assert "Search failed" in caplog.text  # logged for the user, with the SQL error


def test_corrupt_index_recovers_after_rebuild(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    db_path(tmp_path).write_bytes(b"garbage" * 1000)
    mcp = _server(settings)
    assert _call(mcp, "search", query="lab") == CORRUPT_INDEX

    db_path(tmp_path).unlink()
    _index(settings, [_chunk("page:lab", "The lab.")])

    assert 'ref="page:lab"' in _call(mcp, "search", query="lab")


def test_mismatched_manifest_gives_the_rebuild_hint(settings: Settings) -> None:
    other = _settings(settings.data_dir, chunk_tokens=settings.chunk_tokens + 1)

    out = _call(_server(other), "search", query="lab")

    assert out.startswith("Search is not available.")
    assert "chunk_tokens" in out
    assert REBUILD_HINT in out
    assert str(settings.data_dir) not in out


def test_another_embedding_model_is_refused_for_literal_search_too(settings: Settings) -> None:
    other = _settings(settings.data_dir, embed_model="intfloat/multilingual-e5-base")

    out = _call(_server(other), "search", query="lab")

    assert out.startswith("Search is not available.")
    assert "embedder" in out


def test_empty_index_says_to_index(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    ChunkStore.writer(db_path(tmp_path), FakeEmbedder.dim).close()  # tables, but no manifest

    assert "canvas-mcp index" in _call(_server(settings), "search", query="lab")


def test_web_hit_can_then_be_opened(settings: Settings) -> None:
    mcp = _server(settings)
    assert "not linked" in _call(mcp, "open", ref=BOOK_PDF)

    assert f'ref="{BOOK_PDF}"' in _call(mcp, "search", query="chapter")

    assert "Chapter one" in _call(mcp, "open", ref=BOOK_PDF)


def test_agent_can_search_choose_graph_direction_and_open_the_guide(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = _settings(tmp_path, semantic=False)
    lab = _chunk("page:lab", "Read the coursework guide.").model_copy(update={"parts": "2"})
    guide = _chunk("file:678", "Save the text in SQLite.")
    with closing(ChunkStore.writer(db_path(tmp_path), FakeEmbedder.dim)) as store:
        store.replace_course(
            COURSE,
            [lab, guide],
            vectors([lab, guide]),
            edges=[Edge(source=lab.chunk_id, target="file:678")],
        )
        embedder = _fake_embedder(settings.embedder, settings.embed_model)
        store.write_meta(Manifest.for_settings(settings, embedder.id, embedder.dim).as_meta())

    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((72, 72), guide.text)
        data = pdf.tobytes()
    file = File(
        ref=Ref.parse("file:678"),
        name="assignment1.pdf",
        size=len(data),
        content_type="application/pdf",
    )
    page = Page(
        ref=Ref.parse("page:lab"),
        title="Lab",
        body_html="<h2>Overview</h2><p>Lab.</p><h2>Guide</h2><p>Read the coursework guide.</p>",
    )
    mcp = _server(settings, FakeCourse(pages=[page], files={"678": (file, data)}))

    with monkeypatch.context() as patch:
        patch.setattr(ChunkStore, "outgoing_edges", lambda *args: pytest.fail("graph ran"))
        patch.setattr(ChunkStore, "incoming_edges", lambda *args: pytest.fail("graph ran"))
        assert f'chunk_id="{lab.chunk_id}"' in _call(mcp, "search", query="coursework")

    outgoing = json.loads(_call(mcp, "graph_links", chunk_id=lab.chunk_id, direction="outgoing"))
    assert outgoing == [{"ref": "file:678"}]
    assert guide.text in _call(mcp, "open", **outgoing[0])

    assert f'chunk_id="{guide.chunk_id}"' in _call(mcp, "search", query="SQLite")
    incoming = json.loads(_call(mcp, "graph_links", chunk_id=guide.chunk_id, direction="incoming"))
    assert incoming == [{"ref": "page:lab", "pages": "2"}]
    assert lab.text in _call(mcp, "open", **incoming[0])


def test_graph_tool_marks_an_external_link_as_reached_without_opening_it(settings: Settings):
    lab = _chunk("page:lab", "Read chapter one.")
    with closing(ChunkStore.writer(db_path(settings.data_dir), FakeEmbedder.dim)) as store:
        store.replace_course(
            COURSE,
            [lab],
            vectors([lab]),
            edges=[Edge(source=lab.chunk_id, target=BOOK_PDF)],
        )

    mcp = _server(settings)
    assert "not linked" in _call(mcp, "open", ref=BOOK_PDF)
    assert json.loads(_call(mcp, "graph_links", chunk_id=lab.chunk_id, direction="outgoing")) == [
        {"ref": BOOK_PDF}
    ]
    assert "Chapter one" in _call(mcp, "open", ref=BOOK_PDF)


def test_graph_tool_rejects_another_courses_chunk(settings: Settings) -> None:
    out = _call(_server(settings), "graph_links", chunk_id="2:assignment:9:0", direction="outgoing")
    assert out.startswith("Unknown chunk in this course.")


def _semantic(settings: Settings, **values: object) -> Settings:
    return settings.model_copy(update={"literal": False, "semantic": True} | values)


def test_semantic_search_ranks_by_vectors(settings: Settings, monkeypatch) -> None:
    monkeypatch.setattr(ChunkStore, "literal", lambda *args: pytest.fail("literal ran"))

    out = _call(_server(_semantic(settings)), "search", query="tokeniser lab Friday")

    assert out.startswith('<results query="tokeniser lab Friday" count="2">')
    assert out.index('ref="page:lab"') < out.index('ref="page:notes"')
    assert 'course="2"' not in out  # another course's vectors never appear


def test_semantic_search_answers_any_query(settings: Settings) -> None:
    out = _call(_server(_semantic(settings)), "search", query="!!!")

    assert 'count="2"' in out  # nearest vectors exist for any query, unlike BM25


def test_literal_search_never_loads_the_model(settings: Settings, monkeypatch) -> None:
    monkeypatch.setattr(FakeEmbedder, "embed_query", lambda *args: pytest.fail("embedded"))
    literal = settings.model_copy(update={"literal": True, "semantic": False})

    assert 'ref="page:lab"' in _call(_server(literal), "search", query="tokeniser lab")


def _ranking(*refs: str) -> list[Hit]:
    return [Hit(chunk=_chunk(ref, ref), score=1.0) for ref in refs]


def test_both_fuse_the_two_rankings(settings: Settings, monkeypatch) -> None:
    monkeypatch.setattr(ChunkStore, "literal", lambda *args: _ranking("page:lab", "page:notes"))
    monkeypatch.setattr(ChunkStore, "nearest", lambda *args: _ranking("page:exam", "page:notes"))

    out = _call(_server(settings), "search", query="tokeniser lab")

    assert out.index('ref="page:notes"') < out.index('ref="page:lab"')  # found by both
    assert 'ref="page:exam"' not in out  # loses the tie with lab to literal, then cut by k=2


def test_both_search_the_index_end_to_end(settings: Settings) -> None:
    out = _call(_server(settings), "search", query="tokeniser lab")

    assert out.startswith('<results query="tokeniser lab" count="2">')
    assert 'ref="page:lab"' in out
    assert 'course="2"' not in out  # another course's chunks never appear


def test_both_answer_a_query_without_words(settings: Settings) -> None:
    out = _call(_server(settings), "search", query="!!!")

    assert 'count="2"' in out  # literal finds nothing; the semantic ranking still counts


def test_both_refuse_another_dimension(settings: Settings, monkeypatch) -> None:
    monkeypatch.setattr(FakeEmbedder, "dim", 8)

    out = _call(_server(settings), "search", query="lab")

    assert out.startswith("Search is not available.")
    assert "dim" in out


def test_semantic_search_refuses_another_dimension(settings: Settings, monkeypatch) -> None:
    monkeypatch.setattr(FakeEmbedder, "dim", 8)

    out = _call(_server(_semantic(settings)), "search", query="lab")

    assert out.startswith("Search is not available.")
    assert "dim" in out
    assert REBUILD_HINT in out


def test_semantic_search_on_an_empty_index_never_loads_the_model(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr(FakeEmbedder, "embed_query", lambda *args: pytest.fail("embedded"))
    ChunkStore.writer(db_path(tmp_path), FakeEmbedder.dim).close()

    out = _call(_server(_semantic(_settings(tmp_path))), "search", query="lab")

    assert "canvas-mcp index" in out
