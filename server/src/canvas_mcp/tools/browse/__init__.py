"""Browse: navigate the course live, one item at a time, following forward links. No index.

    course_overview()          course info, syllabus, front page, which lists exist
    list_items(kind)           modules, pages, assignments, announcements or files
    open(ref, pages=None)      any item as Markdown, long ones in parts

The logic lives in browser.py; this module only declares the MCP tools.
Everything is fetched fresh on every call.
"""

from mcp.server.mcpserver import MCPServer

from canvas_mcp.config import Settings
from canvas_mcp.content import MB
from canvas_mcp.tools.browse.browser import Browser
from canvas_mcp.tools.session import Session


def register(mcp: MCPServer, *, session: Session, settings: Settings) -> None:
    browser = Browser(
        session,
        max_file_bytes=int(settings.max_file_mb * MB),
        max_chars=settings.browse_max_chars,
    )

    @mcp.tool()
    def course_overview() -> str:
        """Start here. The course's name, syllabus and front page, and which course lists
        (modules, pages, assignments, announcements, files) can be listed and how long they
        are. Links are given as refs to pass to `open`."""
        return browser.overview()

    @mcp.tool()
    def list_items(kind: str) -> str:
        """List one kind of course item, each with a ref to pass to `open`.

        kind: "modules" (the course structure, with each module's items), "pages",
        "assignments" (sorted by due date), "announcements" (newest first) or "files".
        Some lists are hidden from students; their items can still be found through
        modules and links in other items."""
        return browser.list_items(kind)

    @mcp.tool(name="open")
    def open_ref(ref: str, pages: str | None = None) -> str:
        """Read one item as Markdown, with a Links section of refs you can open next.

        ref: a ref such as "page:week-2", "assignment:123", "announcement:45", "file:678",
        "module:9" or "web:https://...", a URL found in the course, or "course" for the
        course info and syllabus. External pages open only when something you opened links
        to them.

        pages: for long items, which part to read: page or slide numbers for files
        ("3", "3-5", "1,4"), section numbers from the outline otherwise. Without it, a long
        item shows an outline and its first part."""
        return browser.open(ref, pages)
