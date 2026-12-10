"""Connects to the MCP server and exposes its tools. The only link to the server.

A ServerFactory makes the server to connect to: `stdio(launch)` starts `canvas-mcp serve` as
a subprocess; tests pass an in-process MCPServer. It is called once per question, so every
question gets a fresh server with no state from earlier questions.
"""

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from pathlib import Path

from mcp import Client, StdioServerParameters
from mcp.server.mcpserver import MCPServer

from canvas_eval.components import ServerLaunch
from canvas_eval.llm import ToolSpec

ServerFactory = Callable[[], StdioServerParameters | MCPServer]


def stdio(launch: ServerLaunch, cwd: Path | None = None) -> ServerFactory:
    """Start the server as a subprocess, in `cwd` (where its .env lives)."""
    params = StdioServerParameters(
        command=launch.command, args=launch.args, env=launch.env or None, cwd=cwd
    )
    return lambda: params


@asynccontextmanager
async def connect(server: ServerFactory | None) -> AsyncIterator[Client | None]:
    """A connected client, or None when there is no server (baseline)."""
    if server is None:
        yield None
        return
    async with Client(server()) as client:
        yield client


async def list_tools(client: Client | None) -> list[ToolSpec]:
    if client is None:
        return []
    result = await client.list_tools()
    return [
        ToolSpec(name=t.name, description=t.description or "", input_schema=t.input_schema)
        for t in result.tools
    ]
