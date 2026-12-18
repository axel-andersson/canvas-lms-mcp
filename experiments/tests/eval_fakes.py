"""Fakes for tests: a scripted LLM and a small in-process MCP server."""

from canvas_eval.llm import Message, Response, ToolCall, ToolSpec, Usage
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError


def answer(text: str, tokens: int = 10) -> Response:
    return Response(
        message=Message(role="assistant", content=text),
        usage=Usage(input_tokens=tokens, output_tokens=1),
        stop_reason="end_turn",
    )


def tool_use(*calls: ToolCall, tokens: int = 10) -> Response:
    return Response(
        message=Message(role="assistant", tool_calls=list(calls)),
        usage=Usage(input_tokens=tokens, output_tokens=2),
        stop_reason="tool_use",
    )


def call(name: str, id: str = "c1", **arguments) -> ToolCall:
    return ToolCall(id=id, name=name, arguments=arguments)


class ScriptedLLM:
    """Returns (or raises) the scripted items in order; repeats the last one when exhausted."""

    provider = "fake"
    model = "scripted"

    def __init__(self, *script: Response | Exception) -> None:
        self.script = list(script)
        self.calls: list[tuple[str, list[Message], list[ToolSpec]]] = []

    async def complete(
        self, system: str, messages: list[Message], tools: list[ToolSpec]
    ) -> Response:
        self.calls.append((system, list(messages), tools))
        item = self.script.pop(0) if len(self.script) > 1 else self.script[0]
        if isinstance(item, Exception):
            raise item
        return item


def make_server() -> MCPServer:
    """A server with an `echo` tool, a `fail` tool, and a `count` tool that shows state is
    per server process: it counts calls on this server instance."""
    mcp = MCPServer("fake")
    calls = {"n": 0}

    @mcp.tool()
    def echo(text: str) -> str:
        """Return the text."""
        return f"echo: {text}"

    @mcp.tool()
    def fail() -> str:
        """Always fails."""
        raise ToolError("boom")

    @mcp.tool()
    def count() -> str:
        """How many times count was called on this server."""
        calls["n"] += 1
        return str(calls["n"])

    return mcp
