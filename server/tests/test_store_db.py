"""search.db: schema and connections (search-plan.md, steps 3 and 5)."""

import sqlite3
import stat
import struct
from pathlib import Path

import pytest
from canvas_mcp.index.store.connect import load_vec, open_db
from canvas_mcp.index.store.schema import create_schema, drop_schema

DIM = 4


def _mode(path: Path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


def _tables(conn: sqlite3.Connection) -> set[str]:
    rows = conn.execute("SELECT name FROM sqlite_schema WHERE type = 'table'").fetchall()
    return {name for (name,) in rows}


def _writer(tmp_path: Path) -> sqlite3.Connection:
    conn = open_db(tmp_path / "data" / "search.db", read_only=False)
    load_vec(conn)
    create_schema(conn, DIM)
    return conn


def test_writer_creates_a_private_folder_and_file(tmp_path: Path) -> None:
    _writer(tmp_path).close()

    assert _mode(tmp_path / "data") == 0o700
    assert _mode(tmp_path / "data" / "search.db") == 0o600


def test_writer_uses_wal_and_distrusts_the_schema(tmp_path: Path) -> None:
    conn = _writer(tmp_path)

    assert conn.execute("PRAGMA journal_mode").fetchone() == ("wal",)
    assert conn.execute("PRAGMA trusted_schema").fetchone() == (0,)


def test_create_schema_twice_is_harmless(tmp_path: Path) -> None:
    conn = _writer(tmp_path)
    create_schema(conn, DIM)

    assert {"meta", "items", "chunks", "chunks_fts", "chunks_vec"} <= _tables(conn)


def test_drop_and_create_in_one_transaction(tmp_path: Path) -> None:
    conn = _writer(tmp_path)
    conn.execute("INSERT INTO meta (key, value) VALUES (?, ?)", ("k", "v"))

    conn.execute("BEGIN")
    drop_schema(conn)
    create_schema(conn, DIM)
    conn.execute("COMMIT")

    assert conn.execute("SELECT count(*) FROM meta").fetchone() == (0,)


def test_reader_cannot_write(tmp_path: Path) -> None:
    _writer(tmp_path).close()
    reader = open_db(tmp_path / "data" / "search.db", read_only=True)

    assert reader.execute("PRAGMA trusted_schema").fetchone() == (0,)
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        reader.execute("INSERT INTO meta (key, value) VALUES (?, ?)", ("k", "v"))


def test_a_reader_without_sqlite_vec_reads_the_other_tables(tmp_path: Path) -> None:
    _writer(tmp_path).close()
    reader = open_db(tmp_path / "data" / "search.db", read_only=True)

    assert reader.execute("SELECT count(*) FROM chunks").fetchone() == (0,)
    with pytest.raises(sqlite3.OperationalError, match="vec0"):
        reader.execute("SELECT count(*) FROM chunks_vec").fetchone()


def test_vectors_of_another_dimension_are_refused(tmp_path: Path) -> None:
    conn = _writer(tmp_path)

    with pytest.raises(sqlite3.OperationalError, match="[Dd]imension"):
        conn.execute(
            "INSERT INTO chunks_vec (rowid, course_id, embedding) VALUES (1, '7', ?)",
            (struct.pack("3f", 1, 0, 0),),
        )


def test_reader_does_not_create_a_missing_file(tmp_path: Path) -> None:
    with pytest.raises(sqlite3.OperationalError):
        open_db(tmp_path / "search.db", read_only=True)

    assert not (tmp_path / "search.db").exists()


def test_paths_with_spaces_and_uri_characters(tmp_path: Path) -> None:
    folder = tmp_path / "Application Support" / "a?b#c%20"
    conn = open_db(folder / "search.db", read_only=False)
    load_vec(conn)
    create_schema(conn, DIM)

    assert (folder / "search.db").exists()
