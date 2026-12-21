"""Tables of search.db. No migrations: the index is derived from Canvas, so a schema change
bumps SCHEMA_VERSION and the fix is `canvas-mcp index --rebuild`.

Refs are stored as text (`page:week-2`), NULL for the course item. Graph creates its own
tables in its own module. The functions here never commit: the caller owns the transaction.
"""

import sqlite3

from canvas_mcp.index.graph.schema import create_graph_schema, drop_graph_schema

SCHEMA_VERSION = 1

META = """
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
)"""

ITEMS = """
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY,
    course_id TEXT NOT NULL,
    ref TEXT,
    content_hash TEXT NOT NULL
)"""

CHUNKS = """
CREATE TABLE IF NOT EXISTS chunks (
    id INTEGER PRIMARY KEY,
    chunk_id TEXT NOT NULL UNIQUE,
    course_id TEXT NOT NULL,
    ref TEXT,
    title TEXT NOT NULL,
    url TEXT,
    parts TEXT,
    label TEXT,
    text TEXT NOT NULL
)"""

# Diacritics kept: "får" is not "far". No stemming, since stemming is per language.
# A row's rowid is the id of its row in chunks.
CHUNKS_FTS = """
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
    text,
    tokenize = 'unicode61 remove_diacritics 0'
)"""

# A row's rowid is the id of its row in chunks. The course is the partition key, so a search
# scoped to some courses reads only their vectors. Vectors are normalised; cosine distance is
# 1 - similarity. The dimension is the embedder's, so the statement is built in chunks_vec().
CHUNKS_VEC = """
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_vec USING vec0(
    course_id TEXT PARTITION KEY,
    embedding FLOAT[{dim}] DISTANCE_METRIC=cosine
)"""

INDEXES = (
    "CREATE INDEX IF NOT EXISTS items_course ON items (course_id)",
    "CREATE INDEX IF NOT EXISTS chunks_course ON chunks (course_id)",
)

DROPS = (
    "DROP TABLE IF EXISTS meta",
    "DROP TABLE IF EXISTS items",
    "DROP TABLE IF EXISTS chunks",
    "DROP TABLE IF EXISTS chunks_fts",
    "DROP TABLE IF EXISTS chunks_vec",
)


def create_schema(conn: sqlite3.Connection, dim: int) -> None:
    """Needs sqlite-vec loaded into `conn`."""
    for statement in (META, ITEMS, CHUNKS, CHUNKS_FTS, chunks_vec(dim), *INDEXES):
        conn.execute(statement)
    create_graph_schema(conn)


def drop_schema(conn: sqlite3.Connection) -> None:
    """Drop every table, so `--rebuild` can recreate them inside the same file. Needs
    sqlite-vec loaded into `conn`."""
    drop_graph_schema(conn)
    for statement in DROPS:
        conn.execute(statement)


def chunks_vec(dim: int) -> str:
    """The CREATE statement for chunks_vec. `dim` is checked to be a positive int, the only
    value ever put into SQL text."""
    if type(dim) is not int or dim <= 0:
        raise ValueError(f"Bad vector dimension: {dim!r}")
    return CHUNKS_VEC.format(dim=dim)
