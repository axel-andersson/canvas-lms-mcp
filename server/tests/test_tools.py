"""Which tools are registered for which component switches."""

import asyncio

import pytest
from canvas_mcp.config import Settings
from canvas_mcp.tools import register_tools
from fakes import FakeCourse
from mcp.server.mcpserver import MCPServer

BROWSE = {"course_overview", "list_items", "open"}


def _settings(**switches) -> Settings:
    return Settings(_env_file=None, base_url="https://canvas.test", course_id="1", **switches)


def _tools(**switches) -> set[str]:
    mcp = MCPServer("t")
    register_tools(mcp, _settings(**switches), FakeCourse())
    return {t.name for t in asyncio.run(mcp.list_tools())}


def test_all_on_by_default():
    assert _tools() == BROWSE | {"search", "graph_links"}


@pytest.mark.parametrize(
    ("switches", "expected"),
    [
        ({"literal": False, "semantic": False, "graph": False}, BROWSE),
        ({"browse": False, "semantic": False, "graph": False}, {"search"}),
        ({"browse": False, "literal": False}, {"search", "graph_links"}),
        ({"browse": False, "literal": False, "semantic": False, "graph": False}, set()),
    ],
)
def test_switches_choose_tools(switches, expected):
    assert _tools(**switches) == expected


def test_graph_needs_search():
    with pytest.raises(ValueError, match="graph"):
        _tools(literal=False, semantic=False)
