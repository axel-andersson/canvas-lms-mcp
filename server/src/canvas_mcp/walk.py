"""Walk a course: start from every entry point, follow refs until nothing new is found.

Entry points are the course (syllabus), the front page, modules, and every list Canvas
lets this user see. Lists may be unavailable and modules may not exist, so no single
entry point is relied on. Items are fetched once each and parsed; file contents are
downloaded and extracted when small enough and of a supported type (content.open_item).

With a WebFetcher, external links are followed too, after every course item: each URL a
course item links to (one hop), and from an external HTML page only links to files on
the same host (PDF, PPTX; at most MAX_FILES_PER_PAGE, e.g. a textbook's chapter PDFs).
Nothing is followed from external files.
"""

from collections import deque
from collections.abc import Callable, Iterator
from dataclasses import dataclass

from canvas_mcp.canvas import CourseAPI, NotAvailable, NotFound
from canvas_mcp.canvas.models import Kind, Ref
from canvas_mcp.content import MB, open_item
from canvas_mcp.parse import ParseContext, Parsed, parse
from canvas_mcp.parse.web import looks_like_file
from canvas_mcp.web import WebFetcher, normalize
from canvas_mcp.web.policy import same_host


@dataclass
class Visit:
    ref: Ref | None  # None for the course itself
    found_via: str  # entry point or the ref that linked here
    parsed: Parsed | None = None
    error: str | None = None


@dataclass
class EntryPoint:
    name: str
    status: str  # ok | not available | none
    count: int = 0


MAX_FILES_PER_PAGE = 100  # a textbook has ~60; more means a repository or an archive


def next_refs(parsed: Parsed, web: WebFetcher | None) -> list[Ref]:
    """Refs to visit from this item: course refs always, web refs by the rules above."""
    refs = [link.ref for link in parsed.links if link.ref]
    if web is None:
        return refs
    urls = [link.url for link in parsed.links if link.url and not link.note]
    if parsed.ref and parsed.ref.kind is Kind.WEB:
        if not parsed.metadata.get("html"):
            return []  # an external file: a leaf
        page = parsed.ref.id
        urls = [u for u in urls if same_host(u, page) and looks_like_file(u)]
        urls = urls[:MAX_FILES_PER_PAGE]
    urls = [normalize(u) for u in urls if web.deny_reason(u) is None]
    return refs + [Ref(kind=Kind.WEB, id=u) for u in urls]


def walk(
    course: CourseAPI,
    base_url: str,
    limit: int = 1000,
    max_file_bytes: int = 20 * MB,
    web: WebFetcher | None = None,
) -> tuple[list[EntryPoint], Iterator[Visit]]:
    """Returns entry point results and a lazy iterator over every reachable item."""
    info = course.get_course()
    ctx = ParseContext(base_url=base_url, course_id=info.id, time_zone=info.time_zone)
    queue: deque[tuple[Ref, str]] = deque()
    entries: list[EntryPoint] = []

    def seed(name: str, fetch: Callable[[], list]) -> None:
        try:
            items = fetch()
        except NotAvailable:
            entries.append(EntryPoint(name, "not available"))
            return
        queue.extend((x.ref, name) for x in items)
        entries.append(EntryPoint(name, "ok" if items else "none", len(items)))

    front = course.get_front_page()
    seed("front page", lambda: [front] if front else [])
    seed("modules", course.list_modules)
    seed("pages", course.list_pages)
    seed("assignments", course.list_assignments)
    seed("announcements", course.list_announcements)
    seed("files", course.list_files)

    def visits() -> Iterator[Visit]:
        root = parse(info, ctx)
        yield Visit(ref=None, found_via="course", parsed=root)
        external: deque[tuple[Ref, str]] = deque()  # after every course item

        def enqueue(refs: list[Ref], via: str, front: bool = False) -> None:
            course_refs = [(r, via) for r in refs if r.kind is not Kind.WEB]
            external.extend((r, via) for r in refs if r.kind is Kind.WEB)
            if front:
                queue.extendleft(reversed(course_refs))
            else:
                queue.extend(course_refs)

        enqueue(next_refs(root, web), "syllabus", front=True)
        seen: set[Ref] = set()
        while (queue or external) and len(seen) < limit:
            ref, via = queue.popleft() if queue else external.popleft()
            if ref in seen:
                continue
            seen.add(ref)
            try:
                parsed = open_item(course, ref, ctx, max_file_bytes, web)
            except (NotAvailable, NotFound) as e:
                yield Visit(ref=ref, found_via=via, error=f"{type(e).__name__}: {e}")
                continue
            yield Visit(ref=ref, found_via=via, parsed=parsed)
            enqueue(next_refs(parsed, web), str(ref))

    return entries, visits()
