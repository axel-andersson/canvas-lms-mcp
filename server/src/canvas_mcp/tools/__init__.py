"""MCP toolsets. Each module exposes `register(mcp, **deps)`."""

from collections.abc import Callable

from mcp.server.mcpserver import MCPServer

from canvas_mcp.tools import browse, graph, search

TOOLSETS: dict[str, Callable[..., None]] = {
    "browse": browse.register,
    "search": search.register,
    "graph": graph.register,
}


def register_toolsets(mcp: MCPServer, names: list[str], **deps) -> None:
    unknown = set(names) - TOOLSETS.keys()
    if unknown:
        raise ValueError(f"Unknown toolsets: {sorted(unknown)}. Available: {sorted(TOOLSETS)}")
    for name in names:
        TOOLSETS[name](mcp, **deps)
