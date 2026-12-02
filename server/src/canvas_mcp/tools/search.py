"""Search toolset: semantic search over the indexed course content."""

from mcp.server.mcpserver import MCPServer

from canvas_mcp.config import Settings


def register(mcp: MCPServer, *, settings: Settings, **_) -> None:
    # TODO: load embedder + vector store via make_embedder / make_vector_store
    @mcp.tool()
    def search_course(query: str, k: int = 5) -> list[dict]:
        """Semantic search over pages, assignments, files and linked web pages."""
        raise NotImplementedError
