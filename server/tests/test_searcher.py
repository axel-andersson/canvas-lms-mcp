"""The search tool end to end: a search.db in tmp_path, searched through the MCP server."""

import asyncio
import logging
from pathlib import Path

import pytest
from canvas_mcp.canvas.models import Ref
from canvas_mcp.config import Settings
from canvas_mcp.index.embed import make_embedder
from canvas_mcp.index.manifest import REBUILD_HINT, Manifest
from canvas_mcp.index.models import Chunk
from canvas_mcp.index.store import db_path
from canvas_mcp.index.store.store import ChunkStore
from canvas_mcp.tools import register_tools
from canvas_mcp.tools.search.searcher import CORRUPT_INDEX, NO_INDEX
from fakes import FakeCourse
from index_fakes import FakeEmbedder, vectors
from mcp.server.mcpserver import MCPServer
from test_web import Site, make_fetcher

COURSE = "1"
BOOK_PDF = "web:https://book.test/slp/1.pdf"  # served by test_web.Site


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


def _index(settings: Settings, chunks: list[Chunk], manifest: Manifest | None = None) -> None:
    store = ChunkStore.writer(db_path(settings.data_dir), FakeEmbedder.dim)
    for course in {chunk.course_id for chunk in chunks}:
        course_chunks = [chunk for chunk in chunks if chunk.course_id == course]
        store.replace_course(course, course_chunks, vectors(course_chunks))
    embedder = make_embedder(settings.embedder, settings.embed_model).id
    store.write_meta((manifest or Manifest.for_settings(settings, embedder, 384)).as_meta())
    store.close()


def _server(settings: Settings) -> MCPServer:
    mcp = MCPServer("t")
    register_tools(mcp, settings, FakeCourse(), web=make_fetcher(Site()))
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


def test_search_without_matches(settings: Settings) -> None:
    assert "No passages matched" in _call(_server(settings), "search", query="zebra")
    assert 'count="0"' in _call(_server(settings), "search", query="!!!")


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
