"""Builds the MCP server and registers the requested toolsets."""

from mcp.server.mcpserver import MCPServer

from canvas_mcp.canvas import make_course_api
from canvas_mcp.config import Settings
from canvas_mcp.tools import register_toolsets


def build_server(settings: Settings, toolsets: list[str]) -> MCPServer:
    mcp = MCPServer("canvas")
    course = make_course_api(settings)
    register_toolsets(mcp, toolsets, course=course, settings=settings)
    return mcp
