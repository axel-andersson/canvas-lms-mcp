"""`canvas-mcp index`: walk one course, chunk what is indexable, and replace the course in
search.db (docs/design/search.md, `canvas-mcp index`).

The manifest is checked before the walk, which takes minutes, so a mismatch is refused at
once. The course is replaced in one transaction after the walk, so running servers keep
searching the old version until the new one is complete.
"""

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from canvas_mcp.canvas import CourseAPI, make_course_api
from canvas_mcp.config import Settings
from canvas_mcp.content import MB
from canvas_mcp.index.chunk import Chunker, estimate_tokens, make_chunker
from canvas_mcp.index.manifest import Manifest, check_manifest, indexed_at_meta
from canvas_mcp.index.models import Chunk
from canvas_mcp.index.store import db_path
from canvas_mcp.index.store.store import ChunkStore
from canvas_mcp.index.text import indexable
from canvas_mcp.parse import Parsed
from canvas_mcp.walk import walk
from canvas_mcp.web import WebFetcher, make_web_fetcher

log = logging.getLogger(__name__)

Observer = Callable[[Parsed], None]  # sees every item the walk opens; graph's hook


@dataclass
class BuildReport:
    items: int = 0  # indexed items
    chunks: int = 0
    skipped: list[str] = field(default_factory=list)  # visits that failed, with the error


def index_course(settings: Settings, rebuild: bool, limit: int, follow_web: bool) -> BuildReport:
    """Index `settings.course_id` into search.db. Raises IndexMismatchError when the index
    was built with other settings and `rebuild` is off."""
    manifest = Manifest.for_settings(settings)
    store = ChunkStore(db_path(settings.data_dir), read_only=False)

    try:
        if rebuild:
            store.recreate()

        meta = store.read_meta()
        if meta:
            check_manifest(meta, manifest)

        report = build_course(
            make_course_api(settings),
            settings.course_id,
            store,
            make_chunker(settings, estimate_tokens),
            base_url=settings.base_url,
            limit=limit,
            max_file_bytes=int(settings.max_file_mb * MB),
            web=make_web_fetcher(settings) if follow_web else None,
        )

        store.write_meta(manifest.as_meta() | indexed_at_meta(settings.course_id))
    finally:
        store.close()

    return report


def build_course(
    course: CourseAPI,
    course_id: str,
    store: ChunkStore,
    chunker: Chunker,
    *,
    base_url: str,
    limit: int,
    max_file_bytes: int,
    web: WebFetcher | None,
    observers: Sequence[Observer] = (),
) -> BuildReport:
    """Walk the course, chunk every indexable item and replace the course in `store`.
    Visits that failed are logged and skipped, as in the dump."""
    _, visits = walk(course, base_url, limit=limit, max_file_bytes=max_file_bytes, web=web)
    report = BuildReport()
    chunks: list[Chunk] = []

    for visit in visits:
        if visit.parsed is None:
            log.warning("Skipped %s: %s", visit.ref or "course", visit.error)
            report.skipped.append(f"{visit.ref or 'course'}: {visit.error}")
            continue

        for observer in observers:
            observer(visit.parsed)

        if not indexable(visit.parsed):
            continue

        chunks.extend(chunker.chunk(visit.parsed, course_id))
        report.items += 1

    store.replace_course(course_id, chunks)
    report.chunks = len(chunks)
    return report
