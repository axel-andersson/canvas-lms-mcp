"""Resolve hrefs in Canvas HTML to refs we can open, or to clean URLs.

Canvas annotates links to its own objects with `data-api-endpoint` (see the docs page
file.endpoint_attributes.html); otherwise we match the href path. Verifiers and other
query parameters are stripped from Canvas URLs: a verifier grants access without auth.
"""

import re
from urllib.parse import urljoin, urlsplit, urlunsplit

from canvas_mcp.canvas.models import Kind, Ref
from canvas_mcp.parse.models import Link, ParseContext

_ID = r"(?:\d+~)?\d+"  # Canvas ids may be shard-qualified: 123~456
_COURSE_PATH = re.compile(
    rf"^(?:/api/v1)?/courses/(?P<course>{_ID})/(?P<kind>pages|files|assignments|modules|"
    rf"discussion_topics|quizzes|announcements)/(?P<id>[^/?#]+)"
)
_ANY_FILE = re.compile(rf"^(?:/api/v1)?/(?:users/{_ID}/)?files/(?P<id>{_ID})")
_KINDS = {
    "pages": Kind.PAGE,
    "files": Kind.FILE,
    "assignments": Kind.ASSIGNMENT,
    "modules": Kind.MODULE,
}
_UNSERVED = {"discussion_topics": "discussion", "quizzes": "quiz", "announcements": "discussion"}


def _strip_query(url: str) -> str:
    parts = urlsplit(url)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, "", parts.fragment))


def resolve(
    href: str | None, text: str, ctx: ParseContext, api_endpoint: str | None = None
) -> Link:
    """Turn one anchor into a Link."""
    if not href and not api_endpoint:
        return Link(text=text)
    absolute = urljoin(ctx.base_url + "/", href or "")
    host = urlsplit(ctx.base_url).netloc
    if urlsplit(absolute).netloc != host and not api_endpoint:
        return Link(text=text, url=absolute)  # external: kept as is

    path = urlsplit(api_endpoint or absolute).path
    if m := _COURSE_PATH.match(path):
        kind, id_ = m["kind"], m["id"]
        same_course = m["course"] == ctx.course_id
        if kind == "files":
            return Link(text=text, ref=Ref(kind=Kind.FILE, id=id_))  # files open across contexts
        if id_ == "syllabus":
            return Link(text=text, url=_strip_query(absolute), note="syllabus, in course overview")
        if kind in _KINDS and same_course:
            return Link(text=text, ref=Ref(kind=_KINDS[kind], id=id_))
        note = _UNSERVED.get(kind, kind) if same_course else "other course"
        return Link(text=text, url=_strip_query(absolute), note=f"{note}, not available")
    if m := _ANY_FILE.match(path):
        return Link(text=text, ref=Ref(kind=Kind.FILE, id=m["id"]))
    return Link(text=text, url=_strip_query(absolute), note="canvas, not available")
