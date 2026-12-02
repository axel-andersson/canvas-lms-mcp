"""Walk a course: start from every entry point, follow refs until nothing new is found.

Entry points are the course (syllabus), the front page, modules, and every list Canvas
lets this user see. Lists may be unavailable and modules may not exist, so no single
entry point is relied on. Items are fetched once each and parsed; file contents are
downloaded and extracted when small enough and of a supported type (content.open_item).
"""

from collections import deque
from collections.abc import Callable, Iterator
from dataclasses import dataclass

from canvas_mcp.canvas import CourseAPI, NotAvailable, NotFound
from canvas_mcp.canvas.models import Ref
from canvas_mcp.content import MB, open_item
from canvas_mcp.parse import ParseContext, Parsed, parse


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


def walk(
    course: CourseAPI, base_url: str, limit: int = 1000, max_file_bytes: int = 20 * MB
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
        queue.extendleft((link.ref, "syllabus") for link in reversed(root.links) if link.ref)
        seen: set[Ref] = set()
        while queue and len(seen) < limit:
            ref, via = queue.popleft()
            if ref in seen:
                continue
            seen.add(ref)
            try:
                parsed = open_item(course, ref, ctx, max_file_bytes)
            except (NotAvailable, NotFound) as e:
                yield Visit(ref=ref, found_via=via, error=f"{type(e).__name__}: {e}")
                continue
            yield Visit(ref=ref, found_via=via, parsed=parsed)
            queue.extend((link.ref, str(ref)) for link in parsed.links if link.ref)

    return entries, visits()
