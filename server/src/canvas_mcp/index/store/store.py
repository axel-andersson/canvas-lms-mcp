"""ChunkStore: the chunks of every indexed course in search.db, with their vectors, and
literal (BM25) and nearest-vector search.

SQL rules (search-plan.md, step 3): SQL text comes only from the literals below, every value
is bound with `?`, and course scope is always a non-empty list bound as one JSON value.
`serve` opens the store with `reader`; `canvas-mcp index` with `writer`.
"""

import hashlib
import json
import sqlite3
import struct
import threading
from collections import defaultdict
from collections.abc import Generator, Mapping, Sequence
from contextlib import contextmanager
from pathlib import Path

from canvas_mcp.canvas.models import Ref
from canvas_mcp.index.graph import GraphStore, SQLiteGraphStore
from canvas_mcp.index.models import Chunk, Edge, Hit
from canvas_mcp.index.store.clean import clean_line, clean_text
from canvas_mcp.index.store.connect import load_vec, open_db
from canvas_mcp.index.store.fts import to_match
from canvas_mcp.index.store.schema import create_schema, drop_schema

Vector = Sequence[float]


class ChunkStore:
    """Open one with `reader` or `writer`."""

    def __init__(self, conn: sqlite3.Connection, dim: int | None) -> None:
        self._conn = conn
        self._conn.row_factory = sqlite3.Row  # columns are read by name
        self._graph: GraphStore = SQLiteGraphStore(conn)
        self._lock = threading.Lock()  # tools run in worker threads; one connection
        self._dim = dim  # the writer's vector dimension; None for a reader
        self._vec_loaded = False

    @classmethod
    def reader(cls, path: Path, *, snapshot: bool = False) -> "ChunkStore":
        """Read-only. sqlite-vec is loaded at the first `nearest`, so literal search works
        without it. A snapshot pins one index version for a multi-step lookup."""
        conn = open_db(path, read_only=True)
        if snapshot:
            conn.execute("BEGIN")
        return cls(conn, dim=None)

    @classmethod
    def writer(cls, path: Path, dim: int) -> "ChunkStore":
        """Creates the tables, with `dim`-dimensional vectors, if they don't exist."""
        store = cls(open_db(path, read_only=False), dim)
        store._load_vec()
        create_schema(store._conn, dim)
        return store

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def recreate(self) -> None:
        """Drop and recreate every table in one transaction, for `--rebuild`. Running
        servers keep reading the same file and see the empty index once this commits."""
        dim = self._writer_dim()

        with self._lock, _transaction(self._conn):
            drop_schema(self._conn)
            create_schema(self._conn, dim)

    def replace_course(
        self,
        course_id: str,
        chunks: Sequence[Chunk],
        vectors: Sequence[Vector],
        *,
        edges: Sequence[Edge] = (),
    ) -> None:
        """Replace a course's items, chunks, vectors and edges in one transaction, so a
        reader sees either the old course or the new one, never half of it. `vectors[i]` is
        the embedding of `chunks[i]`."""
        if len(vectors) != len(chunks):
            raise ValueError(f"{len(vectors)} vectors for {len(chunks)} chunks")

        other_courses = {chunk.course_id for chunk in chunks} - {course_id}
        if other_courses:
            raise ValueError(
                f"Chunks of other courses {sorted(other_courses)} in course {course_id}"
            )

        cleaned = [_clean(chunk) for chunk in chunks]

        with self._lock, _transaction(self._conn):
            self._delete_course(course_id)
            self._insert_items(course_id, cleaned)
            self._insert_chunks(cleaned, vectors)
            self._graph.replace_course_edges(course_id, edges)

    def read_meta(self) -> dict[str, str]:
        """The meta table as a dict: what built the index, and when each course was indexed
        (see index/manifest.py)."""
        with self._lock:
            rows = self._conn.execute("SELECT key, value FROM meta").fetchall()

        return {row["key"]: row["value"] for row in rows}

    def write_meta(self, values: Mapping[str, str]) -> None:
        """Set the given keys, in one transaction; other keys are kept."""
        with self._lock, _transaction(self._conn):
            self._conn.executemany(
                "INSERT INTO meta (key, value) VALUES (?, ?)"
                " ON CONFLICT (key) DO UPDATE SET value = excluded.value",
                values.items(),
            )

    def get(self, chunk_id: str) -> Chunk | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT chunk_id, course_id, ref, title, url, parts, label, text"
                " FROM chunks WHERE chunk_id = ?",
                (chunk_id,),
            ).fetchone()

        return _chunk(row) if row else None

    def incoming_edges(self, course_id: str, target_ref: str) -> list[Edge]:
        with self._lock:
            return self._graph.incoming_edges(course_id, target_ref)

    def outgoing_edges(self, course_id: str, source_chunk_id: str) -> list[Edge]:
        with self._lock:
            return self._graph.outgoing_edges(course_id, source_chunk_id)

    def literal(self, query: str, n: int, courses: Sequence[str]) -> list[Hit]:
        """The `n` best chunks for `query` by BM25, from `courses` only. A query with
        nothing searchable in it returns no hits without running."""
        if not courses:
            raise ValueError("courses must not be empty")

        match = to_match(query)
        if match is None:
            return []

        limit = max(n, 1)  # LIMIT -1 would mean no limit in SQLite

        with self._lock:
            rows = self._conn.execute(
                """
                SELECT c.chunk_id, c.course_id, c.ref, c.title, c.url, c.parts, c.label,
                       c.text, bm25(chunks_fts) AS bm25
                FROM chunks_fts
                JOIN chunks AS c ON c.id = chunks_fts.rowid
                WHERE chunks_fts MATCH ?
                  AND c.course_id IN (SELECT value FROM json_each(?))
                ORDER BY bm25
                LIMIT ?
                """,
                (match, json.dumps(list(courses)), limit),
            ).fetchall()

        # bm25() is lower for better matches; a Hit's score is higher for better ones.
        return [Hit(chunk=_chunk(row), score=-row["bm25"]) for row in rows]

    def nearest(self, vector: Vector, n: int, courses: Sequence[str]) -> list[Hit]:
        """The `n` chunks whose vectors are closest to `vector`, from `courses` only. A Hit's
        score is the cosine similarity."""
        if not courses:
            raise ValueError("courses must not be empty")

        limit = max(n, 1)  # vec0 refuses k = 0

        with self._lock:
            self._load_vec()
            rows = self._conn.execute(
                """
                WITH knn AS (
                    SELECT rowid, distance
                    FROM chunks_vec
                    WHERE embedding MATCH ?
                      AND k = ?
                      AND course_id IN (SELECT value FROM json_each(?))
                )
                SELECT c.chunk_id, c.course_id, c.ref, c.title, c.url, c.parts, c.label,
                       c.text, knn.distance
                FROM knn
                JOIN chunks AS c ON c.id = knn.rowid
                ORDER BY knn.distance
                """,
                (_blob(vector), limit, json.dumps(list(courses))),
            ).fetchall()

        return [Hit(chunk=_chunk(row), score=1 - row["distance"]) for row in rows]

    def _load_vec(self) -> None:
        """Load sqlite-vec once per connection. Callers other than `writer` hold the lock."""
        if not self._vec_loaded:
            load_vec(self._conn)
            self._vec_loaded = True

    def _writer_dim(self) -> int:
        if self._dim is None:
            raise sqlite3.OperationalError("The search index is open read-only")
        return self._dim

    def _delete_course(self, course_id: str) -> None:
        # chunks_fts and chunks_vec first: they find their rows through the ids in chunks.
        self._conn.execute(
            "DELETE FROM chunks_fts WHERE rowid IN (SELECT id FROM chunks WHERE course_id = ?)",
            (course_id,),
        )
        self._conn.execute(
            "DELETE FROM chunks_vec WHERE rowid IN (SELECT id FROM chunks WHERE course_id = ?)",
            (course_id,),
        )
        self._conn.execute("DELETE FROM chunks WHERE course_id = ?", (course_id,))
        self._conn.execute("DELETE FROM items WHERE course_id = ?", (course_id,))

    def _insert_items(self, course_id: str, chunks: Sequence[Chunk]) -> None:
        """One row per item, with a hash of its chunks' text in order (to re-embed only
        changed items later)."""
        texts_by_ref: defaultdict[str | None, list[str]] = defaultdict(list)
        for chunk in chunks:
            texts_by_ref[_stored_ref(chunk.ref)].append(chunk.text)

        rows = [(course_id, ref, _hash(texts)) for ref, texts in texts_by_ref.items()]
        self._conn.executemany(
            "INSERT INTO items (course_id, ref, content_hash) VALUES (?, ?, ?)", rows
        )

    def _insert_chunks(self, chunks: Sequence[Chunk], vectors: Sequence[Vector]) -> None:
        """Each chunk goes into chunks, its text into chunks_fts and its vector into
        chunks_vec, all under the same id, which is how searches join them."""
        for chunk, vector in zip(chunks, vectors, strict=True):
            cursor = self._conn.execute(
                "INSERT INTO chunks (chunk_id, course_id, ref, title, url, parts, label, text)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    chunk.chunk_id,
                    chunk.course_id,
                    _stored_ref(chunk.ref),
                    chunk.title,
                    chunk.url,
                    chunk.parts,
                    chunk.label,
                    chunk.text,
                ),
            )

            chunk_row_id = cursor.lastrowid
            self._conn.execute(
                "INSERT INTO chunks_fts (rowid, text) VALUES (?, ?)", (chunk_row_id, chunk.text)
            )
            self._conn.execute(
                "INSERT INTO chunks_vec (rowid, course_id, embedding) VALUES (?, ?, ?)",
                (chunk_row_id, chunk.course_id, _blob(vector)),
            )


def _clean(chunk: Chunk) -> Chunk:
    """The chunk as it is stored: see clean.py."""
    return chunk.model_copy(
        update={
            "title": clean_line(chunk.title),
            "url": clean_line(chunk.url),
            "label": clean_line(chunk.label),
            "text": clean_text(chunk.text),
        }
    )


@contextmanager
def _transaction(conn: sqlite3.Connection) -> Generator[None, None, None]:
    """BEGIN IMMEDIATE ... COMMIT, or ROLLBACK if the block raises. IMMEDIATE takes the
    write lock at the start, so a second writer waits (busy_timeout) instead of failing
    halfway. The connection is in autocommit mode, so nothing else opens transactions."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield
    except BaseException:
        conn.execute("ROLLBACK")
        raise

    conn.execute("COMMIT")


def _chunk(row: sqlite3.Row) -> Chunk:
    return Chunk(
        chunk_id=row["chunk_id"],
        course_id=row["course_id"],
        ref=Ref.parse(row["ref"]) if row["ref"] else None,
        title=row["title"],
        url=row["url"],
        parts=row["parts"],
        label=row["label"],
        text=row["text"],
    )


def _stored_ref(ref: Ref | None) -> str | None:
    """A ref as stored: `page:week-2`, or NULL for the course item. `_chunk` parses it back."""
    return str(ref) if ref else None


def _blob(vector: Vector) -> bytes:
    """A vector as sqlite-vec stores it: packed float32."""
    return struct.pack(f"{len(vector)}f", *vector)


def _hash(texts: list[str]) -> str:
    return hashlib.sha256("\n\n".join(texts).encode()).hexdigest()
