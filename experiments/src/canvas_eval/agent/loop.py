"""Plain tool-use loop: call the LLM, run the tools it asks for, repeat until it answers.

The first reply without tool calls is the answer. Stops early at `max_turns` (model calls),
when the context window is full, or on any other error; the answer is then empty.
Bad tool calls (unknown tool, arguments that are not JSON, a tool that fails) are not
errors: the model gets the error as the tool result and can try again.
"""

import time
from datetime import UTC, datetime

from mcp import Client, MCPError
from mcp.types import CallToolResult, TextContent

from canvas_eval.agent.mcp_client import ServerFactory, connect, list_tools
from canvas_eval.agent.trace import StoppedBy, ToolEvent, Trace, Turn
from canvas_eval.llm import LLM, ContextLimitExceeded, Message, ToolCall


class ToolUseAgent:
    def __init__(
        self,
        llm: LLM,
        *,
        system: str,
        max_turns: int,
        components: str,
        server: ServerFactory | None,
    ) -> None:
        self.llm = llm
        self.system = system
        self.max_turns = max_turns
        self.components = components  # Components.key, recorded in the trace
        self.server = server  # None = baseline, no tools

    async def run(self, question_id: str, question: str) -> Trace:
        started_at, t0 = datetime.now(UTC), time.monotonic()
        messages = [Message(role="user", content=question)]
        turns: list[Turn] = []
        answer, error = "", None
        stopped_by: StoppedBy = "max_turns"
        try:
            async with connect(self.server) as client:
                tools = await list_tools(client)
                names = {t.name for t in tools}
                for _ in range(self.max_turns):
                    response = await self.llm.complete(self.system, messages, tools)
                    messages.append(response.message)
                    turn = Turn(usage=response.usage)
                    turns.append(turn)
                    if not response.message.tool_calls:
                        answer, stopped_by = response.message.content, "answer"
                        break
                    for call in response.message.tool_calls:
                        event = await _call_tool(client, names, call)
                        turn.tool_events.append(event)
                        messages.append(
                            Message(
                                role="tool",
                                content=event.result,
                                tool_call_id=call.id,
                                is_error=event.is_error,
                            )
                        )
        except Exception as e:  # noqa: BLE001 - every failure is recorded in the trace
            exc = _leaf(e)
            stopped_by = "context_limit" if isinstance(exc, ContextLimitExceeded) else "error"
            error = str(exc) if stopped_by == "context_limit" else f"{type(exc).__name__}: {exc}"
        return Trace(
            question_id=question_id,
            components=self.components,
            provider=self.llm.provider,
            model=self.llm.model,
            answer=answer,
            stopped_by=stopped_by,
            error=error,
            turns=turns,
            messages=messages,
            started_at=started_at,
            duration_s=time.monotonic() - t0,
        )


async def _call_tool(client: Client | None, names: set[str], call: ToolCall) -> ToolEvent:
    started_at, t0 = datetime.now(UTC), time.monotonic()
    if call.name not in names or client is None:
        result, is_error = f"Unknown tool {call.name!r}. Available: {sorted(names)}", True
    elif call.invalid_arguments is not None:
        result = f"Arguments are not valid JSON: {call.invalid_arguments!r}"
        is_error = True
    else:
        try:
            out = await client.call_tool(call.name, call.arguments)
            result, is_error = _text(out), out.is_error
        except MCPError as e:
            result, is_error = f"Tool error: {e}", True
    return ToolEvent(
        name=call.name,
        arguments=call.arguments,
        result=result,
        is_error=is_error,
        started_at=started_at,
        duration_s=time.monotonic() - t0,
    )


def _text(result: CallToolResult) -> str:
    parts = [
        b.text if isinstance(b, TextContent) else f"[{b.type} omitted]" for b in result.content
    ]
    return "\n".join(parts)


def _leaf(e: BaseException) -> BaseException:
    """The first real exception inside (possibly nested) exception groups from task groups."""
    while isinstance(e, BaseExceptionGroup) and e.exceptions:
        e = e.exceptions[0]
    return e
