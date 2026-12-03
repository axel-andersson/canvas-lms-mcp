"""Compact Markdown lists of course items, each line carrying a ref to open."""

from collections.abc import Callable
from datetime import UTC, datetime

from canvas_mcp.canvas import CourseAPI, NotAvailable
from canvas_mcp.canvas.models import Announcement, Assignment, File, Module, Page
from canvas_mcp.parse import ParseContext, Parsed, parse
from canvas_mcp.parse.documents import human_size, local_time

KINDS = ("modules", "pages", "assignments", "announcements", "files")

_FAR = datetime.max.replace(tzinfo=UTC)


def _line(title: str, ref: object, *info: str | None, locked: bool = False) -> str:
    extra = [i for i in info if i] + (["locked"] if locked else [])
    return f"- [{title}]({ref})" + "".join(f" · {i}" for i in extra)


def _page(p: Page, ctx: ParseContext) -> str:
    updated = local_time(p.updated_at, ctx)
    front = "front page" if p.front_page else None
    return _line(p.title, p.ref, front, f"updated {updated}" if updated else None, locked=p.locked)


def _assignment(a: Assignment, ctx: ParseContext) -> str:
    due = local_time(a.due_at, ctx)
    points = f"{a.points:g} points" if a.points is not None else None
    return _line(a.title, a.ref, f"due {due}" if due else "no due date", points, locked=a.locked)


def _announcement(a: Announcement, ctx: ParseContext) -> str:
    posted = local_time(a.posted_at, ctx)
    return _line(a.title, a.ref, f"posted {posted}" if posted else None, a.author)


def _file(f: File, ctx: ParseContext) -> str:
    updated = local_time(f.updated_at, ctx)
    when = f"updated {updated}" if updated else None
    return _line(f.name, f.ref, f.content_type, human_size(f.size), when, locked=f.locked)


def _module(m: Module, ctx: ParseContext) -> str:
    text = parse(m, ctx).text
    return "#" + text  # demote "# name" to "## name" under the list heading


def _sorted(kind: str, items: list) -> list:
    if kind == "assignments":
        return sorted(items, key=lambda a: a.due_at or _FAR)
    if kind == "announcements":
        return sorted(items, key=lambda a: a.posted_at or _FAR, reverse=True)
    if kind in ("pages", "files"):
        return sorted(items, key=lambda x: (getattr(x, "title", None) or x.name).lower())
    return items


_FETCH: dict[str, Callable[[CourseAPI], list]] = {
    "modules": lambda c: c.list_modules(),
    "pages": lambda c: c.list_pages(),
    "assignments": lambda c: c.list_assignments(),
    "announcements": lambda c: c.list_announcements(),
    "files": lambda c: c.list_files(),
}
_LINE: dict[str, Callable] = {
    "modules": _module,
    "pages": _page,
    "assignments": _assignment,
    "announcements": _announcement,
    "files": _file,
}


def fetch_list(course: CourseAPI, kind: str) -> list | None:
    """The items, or None when Canvas hides this list from the user."""
    try:
        return _FETCH[kind](course)
    except NotAvailable:
        return None


def render_list(kind: str, items: list | None, ctx: ParseContext) -> str:
    if items is None:
        return (
            f"# {kind.capitalize()}\n\n_The {kind} list is not available to students in this "
            "course. Its items can still be opened: find them through modules, the course "
            "overview, or links in other items._"
        )
    if not items:
        return f"# {kind.capitalize()}\n\n_None._"
    sep = "\n\n" if kind == "modules" else "\n"
    body = sep.join(_LINE[kind](x, ctx) for x in _sorted(kind, items))
    return f"# {kind.capitalize()} ({len(items)})\n\n{body}"


def module_parses(items: list[Module], ctx: ParseContext) -> list[Parsed]:
    """Parsed modules, so their external links can be remembered as seen."""
    return [parse(m, ctx) for m in items]
