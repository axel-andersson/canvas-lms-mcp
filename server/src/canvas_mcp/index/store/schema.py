"""Tables of search.db. No migrations: the index is derived from Canvas, so a schema change
bumps SCHEMA_VERSION and the fix is `canvas-mcp index --rebuild`.

Refs are stored as text (`page:week-2`), NULL for the course item. Graph creates its own
tables in its own module. The functions here never commit: the caller owns the transaction.
"""

import sqlite3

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

INDEXES = (
    "CREATE INDEX IF NOT EXISTS items_course ON items (course_id)",
    "CREATE INDEX IF NOT EXISTS chunks_course ON chunks (course_id)",
)

DROPS = (
    "DROP TABLE IF EXISTS meta",
    "DROP TABLE IF EXISTS items",
    "DROP TABLE IF EXISTS chunks",
    "DROP TABLE IF EXISTS chunks_fts",
)


def create_schema(conn: sqlite3.Connection) -> None:
    for statement in (META, ITEMS, CHUNKS, CHUNKS_FTS, *INDEXES):
        conn.execute(statement)


def drop_schema(conn: sqlite3.Connection) -> None:
    """Drop every table, so `--rebuild` can recreate them inside the same file."""
    for statement in DROPS:
        conn.execute(statement)
