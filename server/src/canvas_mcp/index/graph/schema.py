"""SQLite tables owned by the course link graph."""

import sqlite3

GRAPH_EDGES = """
CREATE TABLE IF NOT EXISTS graph_edges (
    course_id TEXT NOT NULL,
    source_chunk_id TEXT NOT NULL,
    target_ref TEXT NOT NULL,
    anchor_text TEXT,
    PRIMARY KEY (course_id, source_chunk_id, target_ref)
)"""


def create_graph_schema(conn: sqlite3.Connection) -> None:
    conn.execute(GRAPH_EDGES)
    conn.execute(
        "CREATE INDEX IF NOT EXISTS graph_edges_target ON graph_edges (course_id, target_ref)"
    )


def drop_graph_schema(conn: sqlite3.Connection) -> None:
    conn.execute("DROP TABLE IF EXISTS graph_edges")
