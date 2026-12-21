"""Course edges are written in the same transaction as their source chunks."""

import sqlite3
from collections.abc import Sequence
from contextlib import closing
from pathlib import Path

import pytest
from canvas_mcp.canvas.models import Ref
from canvas_mcp.index.graph.sqlite_store import SQLiteGraphStore
from canvas_mcp.index.models import Chunk, Edge
from canvas_mcp.index.store.store import ChunkStore


def _lab_chunk(course_id: str, text: str) -> Chunk:
    return Chunk(
        chunk_id=f"{course_id}:page:lab:0",
        course_id=course_id,
        ref=Ref.parse("page:lab"),
        title="Lab",
        url=None,
        parts=None,
        label=None,
        text=text,
    )


def _stored_edges(path: Path) -> list[tuple[str, str, str, str | None]]:
    with closing(sqlite3.connect(path)) as conn:
        return conn.execute(
            """
            SELECT course_id, source_chunk_id, target_ref, anchor_text
            FROM graph_edges
            ORDER BY course_id, source_chunk_id, target_ref
            """
        ).fetchall()


def test_replacing_course_edges_deduplicates_and_preserves_other_courses(tmp_path: Path) -> None:
    path = tmp_path / "search.db"
    lab = _lab_chunk("42", "Read the guide.")
    other_lab = _lab_chunk("43", "Read the other guide.")
    guide = Edge(source=lab.chunk_id, target="file:678", anchor_text="guide")
    other_guide = Edge(source=other_lab.chunk_id, target="file:678")

    with closing(ChunkStore.writer(path, dim=2)) as store:
        store.replace_course("42", [lab], [[1.0, 0.0]], edges=[guide, guide])
        store.replace_course("43", [other_lab], [[0.0, 1.0]], edges=[other_guide])
        assert _stored_edges(path) == [
            ("42", "42:page:lab:0", "file:678", "guide"),
            ("43", "43:page:lab:0", "file:678", None),
        ]

        updated_guide = Edge(source=lab.chunk_id, target="file:789")
        store.replace_course("42", [lab], [[1.0, 0.0]], edges=[updated_guide])
        assert _stored_edges(path) == [
            ("42", "42:page:lab:0", "file:789", None),
            ("43", "43:page:lab:0", "file:678", None),
        ]

        store.recreate()
        assert _stored_edges(path) == []


def test_graph_write_failure_rolls_back_chunks_and_edges(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "search.db"
    old_lab = _lab_chunk("42", "Read the old guide.")
    new_lab = _lab_chunk("42", "Read the new guide.")
    old_guide = Edge(source=old_lab.chunk_id, target="file:678")
    new_guide = Edge(source=new_lab.chunk_id, target="file:789")
    replace_edges = SQLiteGraphStore.replace_course_edges

    def write_then_fail(graph: SQLiteGraphStore, course_id: str, edges: Sequence[Edge]) -> None:
        replace_edges(graph, course_id, edges)
        raise sqlite3.OperationalError("simulated graph write failure")

    with closing(ChunkStore.writer(path, dim=2)) as store:
        store.replace_course("42", [old_lab], [[1.0, 0.0]], edges=[old_guide])
        monkeypatch.setattr(SQLiteGraphStore, "replace_course_edges", write_then_fail)

        with pytest.raises(sqlite3.OperationalError, match="simulated graph write failure"):
            store.replace_course("42", [new_lab], [[0.0, 1.0]], edges=[new_guide])

        assert store.get(old_lab.chunk_id) == old_lab
        assert _stored_edges(path) == [("42", "42:page:lab:0", "file:678", None)]
        assert store.nearest([1.0, 0.0], 1, ["42"])[0].score == pytest.approx(1.0)


def test_graph_lookup_can_keep_the_same_snapshot_as_the_source_chunk(tmp_path: Path) -> None:
    path = tmp_path / "search.db"
    lab = _lab_chunk("42", "Read the guide.")
    old_guide = Edge(source=lab.chunk_id, target="file:678")
    new_guide = Edge(source=lab.chunk_id, target="file:789")

    with closing(ChunkStore.writer(path, dim=2)) as writer:
        writer.replace_course("42", [lab], [[1.0, 0.0]], edges=[old_guide])
        with closing(ChunkStore.reader(path, snapshot=True)) as reader:
            assert reader.get(lab.chunk_id) == lab
            writer.replace_course("42", [lab], [[1.0, 0.0]], edges=[new_guide])
            assert reader.outgoing_edges("42", lab.chunk_id) == [old_guide]
            assert reader.incoming_edges("42", "file:678") == [old_guide]
        assert writer.outgoing_edges("42", lab.chunk_id) == [new_guide]
