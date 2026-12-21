"""`canvas-mcp index`: walk, chunk and store one course (search-plan.md, step 3)."""

import argparse
import sqlite3
import unicodedata
from contextlib import closing
from pathlib import Path

import pymupdf
import pytest
from canvas_mcp.canvas.models import File, Kind, Module, ModuleItem, Page, Ref
from canvas_mcp.config import Settings
from canvas_mcp.index import build, cli
from canvas_mcp.index.build import build_course, index_course
from canvas_mcp.index.chunk import make_chunker
from canvas_mcp.index.manifest import IndexMismatchError, indexed_at
from canvas_mcp.index.store import db_path
from canvas_mcp.index.store.store import ChunkStore
from canvas_mcp.parse import Parsed
from fakes import FakeCourse
from index_fakes import FakeEmbedder

COURSE = "1"  # FakeCourse's id


def _page(slug: str, body: str, front: bool = False) -> Page:
    return Page(ref=Ref(kind=Kind.PAGE, id=slug), title=slug, body_html=body, front_page=front)


def _course() -> FakeCourse:
    home = _page(
        "home",
        '<p>Welcome. See <a href="/courses/1/pages/lab">the lab</a>'
        ' and <a href="/courses/1/pages/missing">this</a>.</p>',
        front=True,
    )
    lab = _page("lab", "<p>The tokeniser lab is due on Friday.</p>")
    module = Module(
        ref=Ref(kind=Kind.MODULE, id="3"),
        name="Week 1",
        items=[ModuleItem(title="lab", type="Page", target=lab.ref)],
    )
    return FakeCourse(pages=[home, lab], modules=[module])


def _settings(tmp_path: Path, **values: object) -> Settings:
    return Settings(
        _env_file=None,
        base_url="https://canvas.test",
        course_id=COURSE,
        data_dir=tmp_path,
        web_enabled=False,
        **values,
    )


@pytest.fixture
def fake_canvas(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(build, "make_course_api", lambda settings: _course())
    monkeypatch.setattr(build, "make_embedder", lambda name, model: FakeEmbedder())


def _search(settings: Settings, query: str) -> list[str]:
    store = ChunkStore.reader(db_path(settings.data_dir))
    return [str(hit.chunk.ref) for hit in store.literal(query, 10, [COURSE])]


def test_build_indexes_items_and_skips_modules_and_failures(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    store = ChunkStore.writer(db_path(tmp_path), FakeEmbedder.dim)
    seen: list[Parsed] = []

    report = build_course(
        _course(),
        COURSE,
        store,
        make_chunker(settings, FakeEmbedder().count_tokens),
        FakeEmbedder(),
        base_url=settings.base_url,
        limit=100,
        max_file_bytes=1000,
        web=None,
        observers=[seen.append],
    )

    assert report.items == 3  # course, home, lab
    assert report.chunks >= 3
    assert report.skipped == ["page:missing: NotFound: missing"]
    assert "module:3" in {str(parsed.ref) for parsed in seen}  # observers see modules
    assert _search(settings, "tokeniser") == ["page:lab"]
    assert _search(settings, "Week") == []  # the module isn't indexed


def test_build_saves_the_guide_edge_from_the_chunk_containing_the_link(tmp_path: Path) -> None:
    lab = _page(
        "lab",
        '<p>Read the <a href="/courses/1/files/678">guide</a>.</p>'
        '<p>See <a href="https://example.test/other.pdf">external material</a>.</p>',
    )
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((72, 72), "Save the text in SQLite.")
        data = pdf.tobytes()
    guide = File(
        ref=Ref.parse("file:678"),
        name="assignment1.pdf",
        content_type="application/pdf",
        size=len(data),
    )
    course = FakeCourse(pages=[lab], files={"678": (guide, data)})
    settings = _settings(tmp_path, chunk_tokens=13)
    embedder = FakeEmbedder()
    path = db_path(settings.data_dir)

    with closing(ChunkStore.writer(path, embedder.dim)) as store:
        build_course(
            course,
            COURSE,
            store,
            make_chunker(settings, embedder.count_tokens),
            embedder,
            base_url=settings.base_url,
            limit=100,
            max_file_bytes=1000,
            web=None,
        )
        source = store.get("1:page:lab:0")
        assert source is not None
        assert "Read the guide." in source.text and "file:678" not in source.text

    with closing(sqlite3.connect(path)) as conn:
        assert conn.execute(
            "SELECT course_id, source_chunk_id, target_ref FROM graph_edges"
        ).fetchall() == [("1", "1:page:lab:0", "file:678")]


def test_the_walk_limit_is_passed_on(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    store = ChunkStore.writer(db_path(tmp_path), FakeEmbedder.dim)

    report = build_course(
        _course(),
        COURSE,
        store,
        make_chunker(settings, FakeEmbedder().count_tokens),
        FakeEmbedder(),
        base_url=settings.base_url,
        limit=1,
        max_file_bytes=1000,
        web=None,
    )

    assert report.items == 2  # the course item, then one walked item


def test_index_course_records_the_manifest(tmp_path: Path, fake_canvas: None) -> None:
    settings = _settings(tmp_path)
    index_course(settings, rebuild=False, limit=100, follow_web=False)

    meta = ChunkStore.reader(db_path(tmp_path)).read_meta()
    assert meta["chunk_tokens"] == str(settings.chunk_tokens)
    assert (meta["embedder"], meta["dim"]) == (FakeEmbedder.id, str(FakeEmbedder.dim))
    assert indexed_at(meta, COURSE) is not None
    assert _search(settings, "tokeniser") == ["page:lab"]


def test_other_settings_are_refused_until_rebuild(tmp_path: Path, fake_canvas: None) -> None:
    index_course(_settings(tmp_path), rebuild=False, limit=100, follow_web=False)
    changed = _settings(tmp_path, chunk_tokens=300)

    with pytest.raises(IndexMismatchError, match="chunk_tokens"):
        index_course(changed, rebuild=False, limit=100, follow_web=False)

    index_course(changed, rebuild=True, limit=100, follow_web=False)
    assert _search(changed, "tokeniser") == ["page:lab"]


def test_rebuild_discards_other_courses(tmp_path: Path, fake_canvas: None) -> None:
    settings = _settings(tmp_path)
    index_course(settings.model_copy(update={"course_id": "2"}), False, 100, False)
    index_course(settings, rebuild=True, limit=100, follow_web=False)

    store = ChunkStore.reader(db_path(tmp_path))
    assert store.literal("tokeniser", 10, ["2"]) == []
    assert indexed_at(store.read_meta(), "2") is None


def _run_cli(settings: Settings, *arguments: str) -> int:
    parser = argparse.ArgumentParser()
    cli.add_parser(parser.add_subparsers(dest="command"))
    return cli.run(parser.parse_args(["index", *arguments]), settings)


def test_cli_indexes_the_given_course(
    tmp_path: Path, fake_canvas: None, capsys: pytest.CaptureFixture[str]
) -> None:
    settings = _settings(tmp_path).model_copy(update={"course_id": "999"})

    assert _run_cli(settings, "--course", COURSE, "--no-web") == 0
    output = capsys.readouterr()
    assert "indexed course 1: 3 items" in output.out
    assert _search(settings, "tokeniser") == ["page:lab"]


def test_cli_reports_a_mismatch(
    tmp_path: Path, fake_canvas: None, capsys: pytest.CaptureFixture[str]
) -> None:
    _run_cli(_settings(tmp_path), "--course", COURSE)

    assert _run_cli(_settings(tmp_path, chunk_tokens=300), "--course", COURSE) == 1
    assert "--rebuild" in capsys.readouterr().err


def test_cli_shows_one_line_per_item(
    tmp_path: Path, fake_canvas: None, capsys: pytest.CaptureFixture[str]
) -> None:
    _run_cli(_settings(tmp_path), "--course", COURSE)
    lines = capsys.readouterr().err.splitlines()

    assert lines[0] == "indexing course 1 (limit 1000, web on)"
    assert lines[1].startswith("[   1/   4] course") and lines[1].endswith(" chunk")
    assert any("module:3" in line and line.endswith("not indexed") for line in lines)
    assert any("page:missing" in line and "skipped: NotFound" in line for line in lines)
    assert lines[-1].startswith("writing ")
    assert "[   5/   5] page:missing" in "\n".join(lines)


def test_the_total_stops_at_the_limit(
    tmp_path: Path, fake_canvas: None, capsys: pytest.CaptureFixture[str]
) -> None:
    _run_cli(_settings(tmp_path), "--course", COURSE, "--limit", "1")
    lines = capsys.readouterr().err.splitlines()

    assert lines[1].startswith("[   1/   2] course")
    assert lines[2].startswith("[   2/   2] ")


class RecordingEmbedder(FakeEmbedder):
    """Records what it is asked to count and embed."""

    def __init__(self) -> None:
        self.counted: list[str] = []
        self.embedded: list[str] = []

    def count_tokens(self, text: str) -> int:
        self.counted.append(text)
        return super().count_tokens(text)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        self.embedded.extend(texts)
        return super().embed_documents(texts)


def test_chunks_are_sized_by_the_embedder_and_embedded_clean(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    nfd = unicodedata.normalize("NFD", "Vi får gå")
    course = FakeCourse(pages=[_page("home", f"<p>{nfd}\x00 till labbet.</p>", front=True)])
    embedder = RecordingEmbedder()
    monkeypatch.setattr(build, "make_course_api", lambda settings: course)
    monkeypatch.setattr(build, "make_embedder", lambda name, model: embedder)

    index_course(_settings(tmp_path), rebuild=False, limit=100, follow_web=False)

    assert embedder.counted  # the chunker counted with the embedder
    assert embedder.embedded
    assert all(text == unicodedata.normalize("NFC", text) for text in embedder.embedded)
    assert not any("\x00" in text for text in embedder.embedded)
    assert any("Vi får gå" in text for text in embedder.embedded)
