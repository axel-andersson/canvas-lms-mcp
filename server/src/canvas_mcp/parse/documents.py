"""One parser per domain model: what goes into readable text, what becomes metadata.

    parsed = parse(item, ctx)   # dispatches on the item's type

Text starts with a `# title` and an italic info line, then the body as Markdown.
"""

from datetime import datetime
from functools import singledispatch
from zoneinfo import ZoneInfo

from canvas_mcp.canvas.models import (
    Announcement,
    Assignment,
    Course,
    File,
    Locked,
    Module,
    ModuleItem,
    Page,
    RubricCriterion,
)
from canvas_mcp.parse.html import html_to_markdown
from canvas_mcp.parse.models import Link, ParseContext, Parsed


def local_time(dt: datetime | None, ctx: ParseContext) -> str | None:
    if dt is None:
        return None
    local = dt.astimezone(ZoneInfo(ctx.time_zone)) if ctx.time_zone else dt
    return local.strftime("%Y-%m-%d %H:%M")


def _head(title: str, *info: str | None) -> str:
    line = " · ".join(i for i in info if i)
    return f"# {title}\n\n_{line}_" if line else f"# {title}"


def _lock(item: Locked) -> str:
    if not item.locked:
        return ""
    return f"> **Locked:** {item.lock_explanation or 'not available yet'}"


def _join(*blocks: str) -> str:
    return "\n\n".join(b for b in blocks if b.strip())


def _points(p: float | None) -> str | None:
    if p is None:
        return None
    return f"{p:g} point" if p == 1 else f"{p:g} points"


@singledispatch
def parse(item: object, ctx: ParseContext) -> Parsed:
    raise TypeError(f"No parser for {type(item).__name__}")


@parse.register
def _(c: Course, ctx: ParseContext) -> Parsed:
    syllabus, links = html_to_markdown(c.syllabus_html, ctx)
    text = _join(
        _head(c.name, "Course", c.code, f"sections: {', '.join(c.sections)}" if c.sections else ""),
        f"## Syllabus\n\n{syllabus}" if syllabus else "",
    )
    meta = {"kind": "course", "id": c.id, "title": c.name, "default_view": c.default_view}
    return Parsed(ref=None, title=c.name, text=text, metadata=meta, links=links)


@parse.register
def _(p: Page, ctx: ParseContext) -> Parsed:
    body, links = html_to_markdown(p.body_html, ctx)
    updated = local_time(p.updated_at, ctx)
    text = _join(
        _head(
            p.title,
            "Front page" if p.front_page else "Page",
            str(p.ref),
            f"updated {updated}" if updated else None,
            f"by {p.author}" if p.author else None,
        ),
        _lock(p),
        body,
    )
    meta = {
        "kind": "page",
        "id": p.ref.id,
        "title": p.title,
        "url": p.url,
        "author": p.author,
        "updated_at": p.updated_at,
    }
    return Parsed(ref=p.ref, title=p.title, text=text, metadata=meta, links=links)


def _rubric(rubric: list[RubricCriterion]) -> str:
    if not rubric:
        return ""
    rows = ["| Criterion | Points | Ratings |", "|---|---|---|"]
    for c in rubric:
        name = " ".join(x for x in (c.description, c.long_description) if x)
        ratings = "; ".join(f"{r.description} ({r.points:g})" for r in c.ratings if r.description)
        pts = f"{c.points:g}" if c.points is not None else ""
        rows.append(f"| {name.replace('|', '/')} | {pts} | {ratings.replace('|', '/')} |")
    return "## Rubric\n\n" + "\n".join(rows)


@parse.register
def _(a: Assignment, ctx: ParseContext) -> Parsed:
    body, links = html_to_markdown(a.description_html, ctx)
    due = local_time(a.due_at, ctx)
    submit = ", ".join(t.replace("_", " ") for t in a.submission_types if t != "none")
    text = _join(
        _head(
            a.title,
            "Assignment",
            str(a.ref),
            f"due {due}" if due else "no due date",
            _points(a.points),
            f"submit: {submit}" if submit else None,
        ),
        _lock(a),
        body,
        _rubric(a.rubric),
    )
    meta = {
        "kind": "assignment",
        "id": a.ref.id,
        "title": a.title,
        "url": a.url,
        "due_at": a.due_at,
        "unlock_at": a.unlock_at,
        "lock_at": a.lock_at,
        "points": a.points,
    }
    return Parsed(ref=a.ref, title=a.title, text=text, metadata=meta, links=links)


@parse.register
def _(a: Announcement, ctx: ParseContext) -> Parsed:
    body, links = html_to_markdown(a.message_html, ctx)
    attached = [Link(text=f.name, ref=f.ref) for f in a.attachments]
    files = "\n".join(f"- [{x.text}]({x.ref})" for x in attached)
    posted = local_time(a.posted_at, ctx)
    text = _join(
        _head(
            a.title,
            "Announcement",
            str(a.ref),
            f"posted {posted}" if posted else None,
            f"by {a.author}" if a.author else None,
        ),
        _lock(a),
        body,
        f"## Attachments\n\n{files}" if files else "",
    )
    meta = {
        "kind": "announcement",
        "id": a.ref.id,
        "title": a.title,
        "url": a.url,
        "author": a.author,
        "posted_at": a.posted_at,
    }
    return Parsed(ref=a.ref, title=a.title, text=text, metadata=meta, links=links + attached)


def human_size(n: int | None) -> str | None:
    if n is None:
        return None
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return None


@parse.register
def _(f: File, ctx: ParseContext) -> Parsed:
    updated = local_time(f.updated_at, ctx)
    text = _join(
        _head(
            f.name,
            "File",
            str(f.ref),
            f.content_type,
            human_size(f.size),
            f"updated {updated}" if updated else None,
        ),
        _lock(f),
    )
    meta = {
        "kind": "file",
        "id": f.ref.id,
        "title": f.name,
        "url": f.url,
        "content_type": f.content_type,
        "size": f.size,
        "updated_at": f.updated_at,
    }
    return Parsed(ref=f.ref, title=f.name, text=text, metadata=meta)


def _module_line(i: ModuleItem, ctx: ParseContext) -> tuple[str, Link | None]:
    pad = "  " * i.indent
    due = local_time(i.due_at, ctx)
    extra = "".join([f" · due {due}" if due else "", " · locked" if i.locked else ""])
    if i.type == "SubHeader":
        return f"{pad}- **{i.title}**", None
    if i.target:
        return f"{pad}- [{i.title}]({i.target}){extra}", Link(text=i.title, ref=i.target)
    if i.external_url:
        return f"{pad}- [{i.title}]({i.external_url}){extra}", Link(
            text=i.title, url=i.external_url
        )
    return f"{pad}- {i.title} ({i.type}, not available){extra}", None


@parse.register
def _(m: Module, ctx: ParseContext) -> Parsed:
    lines, links = [], []
    for item in m.items:
        line, link = _module_line(item, ctx)
        lines.append(line)
        if link:
            links.append(link)
    unlock = local_time(m.unlock_at, ctx)
    text = _join(
        _head(m.name, "Module", str(m.ref), f"unlocks {unlock}" if unlock else None, m.state),
        "\n".join(lines),
    )
    meta = {"kind": "module", "id": m.ref.id, "title": m.name, "position": m.position}
    return Parsed(ref=m.ref, title=m.name, text=text, metadata=meta, links=links)
