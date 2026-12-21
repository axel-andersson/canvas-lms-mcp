"""Read and write course link edges using the index's SQLite connection."""

import sqlite3
from collections.abc import Sequence

from canvas_mcp.index.models import Edge


class SQLiteGraphStore:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def replace_course_edges(self, course_id: str, edges: Sequence[Edge]) -> None:
        """Replace one course's edges inside the caller's transaction."""
        self._conn.execute("DELETE FROM graph_edges WHERE course_id = ?", (course_id,))
        self._conn.executemany(
            """
            INSERT INTO graph_edges (course_id, source_chunk_id, target_ref, anchor_text)
            VALUES (?, ?, ?, ?)
            ON CONFLICT (course_id, source_chunk_id, target_ref) DO NOTHING
            """,
            ((course_id, edge.source, edge.target, edge.anchor_text) for edge in edges),
        )

    def incoming_edges(self, course_id: str, target_ref: str) -> list[Edge]:
        return self._read_edges(
            """
            SELECT source_chunk_id, target_ref, anchor_text
            FROM graph_edges
            WHERE course_id = ? AND target_ref = ?
            ORDER BY source_chunk_id
            """,
            course_id,
            target_ref,
        )

    def outgoing_edges(self, course_id: str, source_chunk_id: str) -> list[Edge]:
        return self._read_edges(
            """
            SELECT source_chunk_id, target_ref, anchor_text
            FROM graph_edges
            WHERE course_id = ? AND source_chunk_id = ?
            ORDER BY target_ref
            """,
            course_id,
            source_chunk_id,
        )

    def _read_edges(self, query: str, course_id: str, key: str) -> list[Edge]:
        rows = self._conn.execute(query, (course_id, key))
        return [
            Edge(source=source, target=target, anchor_text=anchor)
            for source, target, anchor in rows
        ]
