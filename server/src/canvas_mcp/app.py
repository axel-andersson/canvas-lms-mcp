"""Builds the MCP server with the tools of every component switched on (config.py)."""

import logging

from mcp.server.mcpserver import MCPServer

from canvas_mcp.canvas import make_course_api
from canvas_mcp.config import Settings
from canvas_mcp.tools import register_tools
from canvas_mcp.web import make_web_fetcher


def build_server(settings: Settings) -> MCPServer:
    # httpx logs every request URL at INFO, and Canvas file downloads carry a verifier
    for name in ("httpx", "httpcore"):
        logging.getLogger(name).setLevel(logging.WARNING)
    mcp = MCPServer("canvas")
    register_tools(mcp, settings, make_course_api(settings), make_web_fetcher(settings))
    return mcp
