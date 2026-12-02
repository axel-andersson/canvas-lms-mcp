import pytest
from canvas_mcp.tools import register_toolsets
from fakes import FakeCourse
from mcp.server.mcpserver import MCPServer


def test_unknown_toolset_rejected():
    with pytest.raises(ValueError):
        register_toolsets(MCPServer("t"), ["nope"], course=FakeCourse(), settings=None)


def test_browse_registers():
    register_toolsets(MCPServer("t"), ["browse"], course=FakeCourse(), settings=None)
