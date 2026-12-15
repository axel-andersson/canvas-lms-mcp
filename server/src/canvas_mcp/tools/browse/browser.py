"""What the browse tools do, independent of MCP: overview, lists and opening one item.

Everything is fetched live on each call; nothing is indexed beforehand. Every item shown
is recorded in the Session, which decides which external pages may be opened.
"""

from urllib.parse import urlsplit

from canvas_mcp.canvas import NotAvailable, NotFound
from canvas_mcp.canvas.models import Kind, Ref
from canvas_mcp.content import open_item
from canvas_mcp.parse import ParseContext, Parsed, parse
from canvas_mcp.parse.links import resolve
from canvas_mcp.tools.browse.listing import KINDS, fetch_list, module_parses, render_list
from canvas_mcp.tools.browse.paging import render
from canvas_mcp.tools.session import Session
from canvas_mcp.web import normalize

COURSE = "course"  # pseudo-ref for the course itself (info and syllabus)


class Browser:
    def __init__(self, session: Session, max_file_bytes: int, max_chars: int) -> None:
        self._s = session
        self._course = session.course
        self._max_file_bytes = max_file_bytes
        self._max_chars = max_chars

    @property
    def ctx(self) -> ParseContext:
        return self._s.ctx

    def _remember(self, parsed: Parsed) -> None:
        self._s.remember(parsed)

    # tools

    def overview(self) -> str:
        course = parse(self._course.get_course(), self.ctx)
        self._remember(course)
        blocks = [render(course, COURSE, None, self._max_chars)]
        front = self._course.get_front_page()
        if front:
            page = parse(front, self.ctx)
            self._remember(page)
            blocks.append(
                f"---\n\n**Front page** ({front.ref}):\n\n"
                + render(page, str(front.ref), None, self._max_chars)
            )
        lines = []
        for kind in KINDS:
            items = fetch_list(self._course, kind)
            if kind == "modules" and items:
                for p in module_parses(items, self.ctx):
                    self._remember(p)
            status = "not available" if items is None else f"{len(items)}"
            lines.append(f"- {kind}: {status}")
        blocks.append(
            "---\n\n## Course lists\n\n"
            + "\n".join(lines)
            + "\n\nUse list_items(kind) to see a list, and open(ref) to read an item."
        )
        return "\n\n".join(blocks)

    def list_items(self, kind: str) -> str:
        kind = kind.strip().lower()
        if kind not in KINDS:
            return f"Unknown kind {kind!r}. Use one of: {', '.join(KINDS)}."
        items = fetch_list(self._course, kind)
        if kind == "modules" and items:
            for p in module_parses(items, self.ctx):
                self._remember(p)
        return render_list(kind, items, self.ctx)

    def open(self, target: str, pages: str | None = None) -> str:
        if target.strip() == COURSE:
            parsed = parse(self._course.get_course(), self.ctx)
            self._remember(parsed)
            return render(parsed, COURSE, pages, self._max_chars)
        ref = self._to_ref(target)
        if isinstance(ref, str):
            return ref  # an explanation why it can't be opened
        if refusal := self._s.refuse_web(ref):
            return refusal
        try:
            parsed = open_item(self._course, ref, self.ctx, self._max_file_bytes, self._s.web)
        except (NotAvailable, NotFound) as e:
            return f"Could not open {ref}: {type(e).__name__}: {e}"
        self._remember(parsed)
        return render(parsed, str(ref), pages, self._max_chars)

    # targets

    def _to_ref(self, target: str) -> Ref | str:
        """A Ref, or a message saying why the target can't be opened."""
        t = target.strip().strip("<>").strip()
        if t.startswith(("http://", "https://")):
            if urlsplit(t).netloc != urlsplit(self._s.base_url).netloc:
                return Ref(kind=Kind.WEB, id=normalize(t))
            link = resolve(t, "", self.ctx)
            if link.ref:
                return link.ref
            return f"Cannot open {link.url}: {link.note}."
        try:
            ref = Ref.parse(t)
        except ValueError:
            kinds = ", ".join(k.value for k in Kind)
            return (
                f"Not a ref or URL: {target!r}. Refs look like kind:id with kind one of "
                f"{kinds} (e.g. page:week-2, file:123, web:https://...), or use {COURSE!r}."
            )
        if ref.kind is Kind.WEB:
            return Ref(kind=Kind.WEB, id=normalize(ref.id))
        return ref
