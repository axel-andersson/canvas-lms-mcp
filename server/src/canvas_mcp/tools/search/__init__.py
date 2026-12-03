"""Search: find indexed chunks of course content. Needs `canvas-mcp index`.

One tool whatever the switches, so the agent sees the same name, schema and description
in every configuration; only the results differ:
    literal    exact / keyword matching (BM25)
    semantic   embedding similarity
    both       the two rankings fused (hybrid)
    graph      each hit also carries link-graph context: what links to it, the anchor
               text and sentences pointing at it, neighbouring items

Hits carry the chunk text plus its ref and part (e.g. "Page 12"), so they are useful
without browse, and `open(ref, pages="12")` reads around them when browse is on. Web refs
returned are recorded in the Session so `open` accepts them.
"""

from mcp.server.mcpserver import MCPServer

from canvas_mcp.config import Settings
from canvas_mcp.tools.session import Session


def register(mcp: MCPServer, *, session: Session, settings: Settings) -> None:
    # TODO: load the index; build the retriever from settings.literal / semantic / graph
    @mcp.tool()
    def search(query: str, k: int = 5) -> str:
        """Search the course's pages, assignments, announcements, files and the external
        pages they link to. Returns the best matching passages, each with the ref and
        page or section it comes from."""
        raise NotImplementedError
