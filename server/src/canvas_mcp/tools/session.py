"""State shared by every tool in one server process: course context and reachable URLs.

External pages (`web:` refs) open only when the course links to them, as a student
would reach them. Every item a tool shows the agent adds the external URLs it links to;
an external page adds the PDF/PPTX files it links to on the same host (the walk's follow
rules, walk.next_refs). Search will add the web refs it returns: the walk reached them
through the course at index time. A URL the agent guesses or remembers is refused until
something it was shown links to it.
"""

from functools import cached_property

from canvas_mcp.canvas import CourseAPI
from canvas_mcp.canvas.models import Kind, Ref
from canvas_mcp.parse import ParseContext, Parsed
from canvas_mcp.walk import next_refs
from canvas_mcp.web import WebFetcher


class Session:
    def __init__(self, course: CourseAPI, base_url: str, web: WebFetcher | None = None) -> None:
        self.course = course
        self.base_url = base_url.rstrip("/")
        self.web = web
        self.linked: set[str] = set()  # external URLs the agent has been shown links to

    @cached_property
    def ctx(self) -> ParseContext:
        """Fetched on first use, so building the server needs no network."""
        info = self.course.get_course()
        return ParseContext(base_url=self.base_url, course_id=info.id, time_zone=info.time_zone)

    def remember(self, parsed: Parsed) -> None:
        """Record the external URLs this item makes reachable."""
        self.linked.update(r.id for r in next_refs(parsed, self.web) if r.kind is Kind.WEB)

    def remember_ref(self, ref: Ref) -> None:
        """Record a web ref reached some other way (e.g. a search hit from the indexed walk)."""
        if ref.kind is Kind.WEB:
            self.linked.add(ref.id)

    def refuse_web(self, ref: Ref) -> str | None:
        """Why this web ref can't be opened, or None. Course refs are never refused here."""
        if ref.kind is not Kind.WEB:
            return None
        if self.web is None:
            return f"Cannot open {ref}: external pages are not enabled on this server."
        if reason := self.web.deny_reason(ref.id):
            return f"Cannot open {ref}: {reason}."
        if ref.id not in self.linked:
            return (
                f"Cannot open {ref}: it is not linked from anything opened so far. External "
                "pages open only through course content: open the course item that links "
                "to it first."
            )
        return None
