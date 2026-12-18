"""Opening search.db. `serve` reads through a read-only connection; `canvas-mcp index` writes
in WAL mode, so running servers keep reading while it writes.

Connections are in autocommit mode: the store opens its transactions with BEGIN itself.
`check_same_thread=False` because tools run in worker threads; the store serialises use of
its one connection with a lock.

sqlite-vec (the `[index]` extra) is loaded only by connections that touch chunks_vec: the
writer always, a reader at its first vector search. Without it, the other tables still read.
"""

import sqlite3
from pathlib import Path


def open_db(path: Path, read_only: bool) -> sqlite3.Connection:
    if read_only:
        conn = _connect(f"{path.as_uri()}?mode=ro")
    else:
        _create_private(path)
        conn = _connect(f"{path.as_uri()}?mode=rwc")
        conn.execute("PRAGMA journal_mode=WAL")

    conn.execute("PRAGMA trusted_schema=OFF")
    conn.execute("PRAGMA busy_timeout=5000")  # wait up to 5 s for the writer
    return conn


def load_vec(conn: sqlite3.Connection) -> None:
    """Load sqlite-vec into `conn`. Extension loading is enabled only around the load."""
    import sqlite_vec

    conn.enable_load_extension(True)
    try:
        sqlite_vec.load(conn)
    finally:
        conn.enable_load_extension(False)


def _connect(uri: str) -> sqlite3.Connection:
    return sqlite3.connect(uri, uri=True, check_same_thread=False, autocommit=True)


def _create_private(path: Path) -> None:
    """Create the data folder 0700 and the database file 0600, if they don't exist. SQLite
    gives the -wal and -shm files the database file's permissions."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.touch(mode=0o600, exist_ok=True)
