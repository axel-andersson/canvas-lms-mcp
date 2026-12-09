"""Anthropic provider, on the official `anthropic` SDK. Reads ANTHROPIC_API_KEY.

Prompt caching is on (top-level `cache_control`): every turn resends the conversation.
Usage reports total input tokens, cached or not.
"""

from typing import Any

import anthropic

from canvas_eval.llm.base import ContextLimitExceeded, Message, Response, ToolCall, ToolSpec, Usage

DEFAULT_MAX_TOKENS = 4096


class AnthropicLLM:
    provider = "anthropic"

    def __init__(self, model: str, params: dict[str, Any], client: Any = None) -> None:
        self.model = model
        self.params = {"max_tokens": DEFAULT_MAX_TOKENS, **params}
        self.client = client or anthropic.AsyncAnthropic()

    async def complete(
        self, system: str, messages: list[Message], tools: list[ToolSpec]
    ) -> Response:
        kwargs: dict[str, Any] = {
            "model": self.model,
            "system": system,
            "messages": _to_anthropic(messages),
            "cache_control": {"type": "ephemeral"},
            **self.params,
        }
        if tools:
            kwargs["tools"] = [t.model_dump() for t in tools]
        try:
            reply = await self.client.messages.create(**kwargs)
        except anthropic.BadRequestError as e:
            if "prompt is too long" in str(e):
                raise ContextLimitExceeded(str(e)) from e
            raise
        if reply.stop_reason == "model_context_window_exceeded":
            raise ContextLimitExceeded("model context window exceeded")
        return _from_anthropic(reply)


def _to_anthropic(messages: list[Message]) -> list[dict[str, Any]]:
    """Our messages as Anthropic messages. Consecutive tool results form one user message."""
    out: list[dict[str, Any]] = []
    for m in messages:
        if m.role == "tool":
            block = {
                "type": "tool_result",
                "tool_use_id": m.tool_call_id,
                "content": m.content,
                "is_error": m.is_error,
            }
            if out and out[-1]["role"] == "user" and isinstance(out[-1]["content"], list):
                out[-1]["content"].append(block)
            else:
                out.append({"role": "user", "content": [block]})
        elif m.role == "assistant":
            out.append({"role": "assistant", "content": m.raw or _assistant_blocks(m)})
        else:
            out.append({"role": "user", "content": m.content})
    return out


def _assistant_blocks(m: Message) -> list[dict[str, Any]]:
    blocks: list[dict[str, Any]] = [{"type": "text", "text": m.content}] if m.content else []
    blocks += [
        {"type": "tool_use", "id": c.id, "name": c.name, "input": c.arguments} for c in m.tool_calls
    ]
    return blocks


def _from_anthropic(reply: Any) -> Response:
    text = "".join(b.text for b in reply.content if b.type == "text")
    calls = [
        ToolCall(id=b.id, name=b.name, arguments=dict(b.input))
        for b in reply.content
        if b.type == "tool_use"
    ]
    u = reply.usage
    usage = Usage(
        input_tokens=u.input_tokens
        + (u.cache_creation_input_tokens or 0)
        + (u.cache_read_input_tokens or 0),
        output_tokens=u.output_tokens,
    )
    raw = [b.model_dump(mode="json", exclude_none=True) for b in reply.content]
    message = Message(role="assistant", content=text, tool_calls=calls, raw=raw)
    return Response(message=message, usage=usage, stop_reason=reply.stop_reason or "")
