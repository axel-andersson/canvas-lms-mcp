"""Answers a search query from the index: literal (BM25), semantic (nearest vectors), or both
fused by reciprocal rank fusion, as the server's switches say.

The store is opened read-only on the first search that finds search.db, and kept: an index
built after startup starts working, and `--rebuild` swaps the tables inside the same file.
The manifest is checked on every search, so a rebuild with other settings is caught. The
embedding model loads at the first semantic search; only then is the vector dimension
checked, so a literal-only server never loads it. After a database error the store is
dropped and reopened on the next search.

The agent never sees SQL or paths: errors are logged, and the agent gets a fixed message.
"""

import logging
import sqlite3
import threading
from dataclasses import replace

from canvas_mcp.config import Settings
from canvas_mcp.index.embed import make_embedder
from canvas_mcp.index.manifest import REBUILD_HINT, IndexMismatchError, Manifest, check_manifest
from canvas_mcp.index.models import Hit
from canvas_mcp.index.store import db_path
from canvas_mcp.index.store.store import ChunkStore
from canvas_mcp.tools.search.fusion import reciprocal_rank_fusion
from canvas_mcp.tools.search.hits import render_hits
from canvas_mcp.tools.session import Session

log = logging.getLogger(__name__)

NO_INDEX = (
    "Search is not available: the search index has not been built. The user can build it "
    "with `canvas-mcp index`."
)
CORRUPT_INDEX = f"Search is not available: the search index is damaged. {REBUILD_HINT}"
SEARCH_FAILED = "Search failed: the search index could not be read. Try again later."

# Primary SQLite result codes meaning the file itself is broken, not just busy.
_CORRUPT_CODES = {sqlite3.SQLITE_CORRUPT, sqlite3.SQLITE_NOTADB}


class Searcher:
    def __init__(self, settings: Settings, session: Session) -> None:
        self.settings = settings
        self.session = session
        self._embedder = make_embedder(settings.embedder, settings.embed_model)  # loads lazily
        self._embed_lock = threading.Lock()  # one model load, one query on the device at once
        self._store: ChunkStore | None = None
        self._store_lock = threading.Lock()  # tools run in worker threads

    @property
    def has_index(self) -> bool:
        return db_path(self.settings.data_dir).exists()

    def search(self, query: str, course: str | None = None) -> str:
        courses = [self.settings.course_id]
        if course is not None and course not in courses:
            return f"Course {course} is not indexed on this server. Indexed: {', '.join(courses)}."

        if not self.has_index:
            return NO_INDEX

        try:
            hits = self._hits(query, [course] if course else courses)
        except IndexMismatchError as error:
            return f"Search is not available. {error}"
        except sqlite3.Error as error:
            log.exception("Search failed")
            self._drop_store()
            return CORRUPT_INDEX if _is_corrupt(error) else SEARCH_FAILED

        for hit in hits:
            if hit.chunk.ref:
                self.session.remember_ref(hit.chunk.ref)  # the walk reached it through the course

        return render_hits(query, hits)

    def _hits(self, query: str, courses: list[str]) -> list[Hit]:
        """The best `search_k` hits, after checking the manifest. With both switches on, the
        top `search_n` of each ranking are fused; literal comes first, so it wins exact ties."""
        store = self._open_store()
        meta = store.read_meta()
        manifest = Manifest.for_settings(self.settings, self._embedder.id)
        check_manifest(meta, manifest)  # before the model loads: an empty index says so at once
        n = self.settings.search_n
        rankings: list[list[Hit]] = []

        if self.settings.literal:
            rankings.append(store.literal(query, n, courses))

        if self.settings.semantic:
            vector = self._embed_query(query, meta, manifest)
            rankings.append(store.nearest(vector, n, courses))

        hits = rankings[0] if len(rankings) == 1 else reciprocal_rank_fusion(rankings)
        return hits[: self.settings.search_k]

    def _embed_query(self, query: str, meta: dict[str, str], manifest: Manifest) -> list[float]:
        """Embeds the query, then checks the vector dimension, known only once the model loads."""
        with self._embed_lock:
            dim = self._embedder.dim
            vector = self._embedder.embed_query(query)

        check_manifest(meta, replace(manifest, dim=dim))
        return vector

    def _open_store(self) -> ChunkStore:
        with self._store_lock:
            if self._store is None:
                self._store = ChunkStore.reader(db_path(self.settings.data_dir))
            return self._store

    def _drop_store(self) -> None:
        with self._store_lock:
            store, self._store = self._store, None

        if store is not None:
            store.close()


def _is_corrupt(error: sqlite3.Error) -> bool:
    code = getattr(error, "sqlite_errorcode", None)
    return code is not None and code & 0xFF in _CORRUPT_CODES  # low byte: the primary code
