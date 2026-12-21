"""`canvas-mcp index`: walk one course, chunk what is indexable, embed the chunks, and replace
the course in search.db (docs/design/search.md, `canvas-mcp index`).

The manifest is checked before the walk, which takes minutes, so a mismatch is refused at
once. The course is replaced in one transaction after the walk, so running servers keep
searching the old version until the new one is complete.
"""

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from canvas_mcp.canvas import CourseAPI, make_course_api
from canvas_mcp.canvas.models import Kind
from canvas_mcp.config import Settings
from canvas_mcp.content import MB
from canvas_mcp.index.chunk import Chunker, make_chunker
from canvas_mcp.index.embed import Embedder, make_embedder
from canvas_mcp.index.manifest import Manifest, check_manifest, indexed_at_meta
from canvas_mcp.index.models import Chunk, Edge
from canvas_mcp.index.store import db_path
from canvas_mcp.index.store.clean import clean_text
from canvas_mcp.index.store.store import ChunkStore
from canvas_mcp.index.text import indexable
from canvas_mcp.parse import Parsed
from canvas_mcp.walk import next_refs, walk
from canvas_mcp.web import WebFetcher, make_web_fetcher, normalize

log = logging.getLogger(__name__)

Observer = Callable[[Parsed], None]  # sees every item the walk opens

NAME_WIDTH = 44  # columns for an item's ref in the progress lines


@dataclass
class BuildReport:
    items: int = 0  # indexed items
    chunks: int = 0
    skipped: list[str] = field(default_factory=list)  # visits that failed, with the error


def index_course(settings: Settings, rebuild: bool, limit: int, follow_web: bool) -> BuildReport:
    """Index `settings.course_id` into search.db. Raises IndexMismatchError when the index
    was built with other settings and `rebuild` is off."""
    embedder = make_embedder(settings.embedder, settings.embed_model)
    manifest = Manifest.for_settings(settings, embedder.id, embedder.dim)
    store = ChunkStore.writer(db_path(settings.data_dir), embedder.dim)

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
            make_chunker(settings, embedder.count_tokens),
            embedder,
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
    embedder: Embedder,
    *,
    base_url: str,
    limit: int,
    max_file_bytes: int,
    web: WebFetcher | None,
    observers: Sequence[Observer] = (),
) -> BuildReport:
    """Walk the course, chunk every indexable item, embed the chunks and replace the course
    in `store`.
    Visits that failed are logged and skipped, as in the dump. Logs one line per visit at
    INFO, so the command can show its progress."""
    _, visits = walk(course, base_url, limit=limit, max_file_bytes=max_file_bytes, web=web)
    report = BuildReport()
    chunks: list[Chunk] = []
    edges: list[Edge] = []
    external = False

    for number, visit in enumerate(visits, start=1):
        position = _position(number, visit.pending, limit)
        ref = str(visit.ref) if visit.ref else "course"
        name = _shorten(ref)

        if not external and visit.ref and visit.ref.kind is Kind.WEB:
            external = True  # the walk opens every course item before any external page
            log.info("--- external pages ---")

        if visit.parsed is None:
            log.warning("%s %-*s skipped: %s", position, NAME_WIDTH, name, visit.error)
            report.skipped.append(f"{ref}: {visit.error}")
            continue

        for observer in observers:
            observer(visit.parsed)

        if not indexable(visit.parsed):
            log.info("%s %-*s not indexed", position, NAME_WIDTH, name)
            continue

        item_chunks = chunker.chunk(visit.parsed, course_id)
        log.info("%s %-*s %s", position, NAME_WIDTH, name, _count(len(item_chunks), "chunk"))
        chunks.extend(item_chunks)

        targets = _graph_targets(visit.parsed, web)
        edges.extend(
            Edge(source=chunk.chunk_id, target=targets[target])
            for chunk in item_chunks
            for target in chunk.link_targets
            if target in targets
        )
        report.items += 1

    log.info("embedding %s …", _count(len(chunks), "chunk"))
    # The text as the store will keep it, so the vector matches what search returns.
    vectors = embedder.embed_documents([clean_text(chunk.text) for chunk in chunks])

    log.info("writing %s …", _count(len(chunks), "chunk"))
    store.replace_course(course_id, chunks, vectors, edges=edges)
    report.chunks = len(chunks)
    return report


def _graph_targets(parsed: Parsed, web: WebFetcher | None) -> dict[str, str]:
    """Map rendered link targets to the refs that the course walk can follow."""
    targets = {str(ref): str(ref) for ref in next_refs(parsed, web)}
    if web is not None:
        for link in parsed.links:
            if link.url and not link.note:
                target = f"web:{normalize(link.url)}"
                if target in targets:
                    targets[link.url] = target
    return targets


def _position(number: int, pending: int, limit: int) -> str:
    """[  49/ 120]: this visit's number, of all found so far. The total grows as the walk
    finds more, and stops at the limit (plus one for the course item)."""
    total = min(number + pending, limit + 1)
    return f"[{number:4d}/{total:4d}]"


def _shorten(name: str) -> str:
    """Long web refs cut to NAME_WIDTH, so the counts line up."""
    if len(name) <= NAME_WIDTH:
        return name
    return name[: NAME_WIDTH - 1] + "…"


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}" if number == 1 else f"{number} {noun}s"
