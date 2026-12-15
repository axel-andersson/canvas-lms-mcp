"""MCP tools, grouped by component. See config.py for the switches.

    browse/   course_overview, list_items, open: live content, one item at a time
    search/   search: indexed chunks, retrieved literally and/or semantically, with or
              without graph context (literal, semantic, graph)

Every tool shares one Session (session.py): course context and which external pages the
agent may open.
"""

from mcp.server.mcpserver import MCPServer

from canvas_mcp.canvas import CourseAPI
from canvas_mcp.config import Settings
from canvas_mcp.tools import browse, search
from canvas_mcp.tools.session import Session
from canvas_mcp.web import WebFetcher


def check_components(settings: Settings) -> None:
    if settings.graph and not settings.search:
        raise ValueError("graph adds context to search results: turn on literal or semantic")


def register_tools(
    mcp: MCPServer, settings: Settings, course: CourseAPI, web: WebFetcher | None = None
) -> Session:
    """Register the tools of every component that is on. Returns the shared Session."""
    check_components(settings)
    session = Session(course, settings.base_url, web)
    if settings.browse:
        browse.register(mcp, session=session, settings=settings)
    if settings.search:
        search.register(mcp, session=session, settings=settings)
    return session
