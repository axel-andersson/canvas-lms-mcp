"""Starts the MCP server as a subprocess and exposes its tools. The only link to the server."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from canvas_eval.conditions import ServerLaunch


@asynccontextmanager
async def connect(launch: ServerLaunch) -> AsyncIterator[ClientSession]:
    params = StdioServerParameters(command=launch.command, args=launch.args, env=launch.env or None)
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        yield session
