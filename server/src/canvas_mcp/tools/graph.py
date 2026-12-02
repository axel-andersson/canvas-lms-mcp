"""Graph toolset: navigate the link graph built at index time."""

from mcp.server.mcpserver import MCPServer

from canvas_mcp.config import Settings


def register(mcp: MCPServer, *, settings: Settings, **_) -> None:
    # TODO: load graph store via make_graph_store
    @mcp.tool()
    def related_content(item_id: str, depth: int = 1) -> list[dict]:
        """Items linked to or from the given item, with link context."""
        raise NotImplementedError
