"""OpenAI-compatible chat completions, for vLLM (`vllm serve ... --enable-auto-tool-choice`).

Nothing vLLM-specific: `params` from configs/agent.yaml go to the create call unchanged,
e.g. `extra_body: {chat_template_kwargs: {enable_thinking: false}}` for Qwen.
Reads OPENAI_API_KEY if the server needs one.
"""

import json
import os
import re
from typing import Any

import openai

from canvas_eval.llm.base import ContextLimitExceeded, Message, Response, ToolCall, ToolSpec, Usage

# vLLM: "This model's maximum context length is N tokens", "... longer than the maximum
# model length", "input tokens ... exceed"
CONTEXT_ERROR = re.compile(
    r"context length|model length|context window|input tokens", re.IGNORECASE
)


class OpenAICompatLLM:
    provider = "openai_compat"

    def __init__(
        self, model: str, base_url: str | None, params: dict[str, Any], client: Any = None
    ) -> None:
        self.model = model
        self.params = params
        self.client = client or openai.AsyncOpenAI(
            base_url=base_url, api_key=os.environ.get("OPENAI_API_KEY", "EMPTY")
        )

    async def complete(
        self, system: str, messages: list[Message], tools: list[ToolSpec]
    ) -> Response:
        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, *map(_to_openai, messages)],
            **self.params,
        }
        if tools:
            kwargs["tools"] = [
                {
                    "type": "function",
                    "function": {
                        "name": t.name,
                        "description": t.description,
                        "parameters": t.input_schema,
                    },
                }
                for t in tools
            ]
        try:
            reply = await self.client.chat.completions.create(**kwargs)
        except openai.BadRequestError as e:
            if CONTEXT_ERROR.search(str(e)):
                raise ContextLimitExceeded(str(e)) from e
            raise
        return _from_openai(reply)


def _to_openai(m: Message) -> dict[str, Any]:
    if m.role == "tool":
        return {"role": "tool", "tool_call_id": m.tool_call_id, "content": m.content}
    if m.role == "user":
        return {"role": "user", "content": m.content}
    out: dict[str, Any] = {"role": "assistant", "content": m.content or None}
    if m.tool_calls:
        out["tool_calls"] = [
            {
                "id": c.id,
                "type": "function",
                "function": {
                    "name": c.name,
                    "arguments": c.invalid_arguments
                    if c.invalid_arguments is not None
                    else json.dumps(c.arguments),
                },
            }
            for c in m.tool_calls
        ]
    return out


def _from_openai(reply: Any) -> Response:
    choice = reply.choices[0]
    calls = [_tool_call(c) for c in choice.message.tool_calls or []]
    message = Message(role="assistant", content=choice.message.content or "", tool_calls=calls)
    u = reply.usage
    usage = Usage(
        input_tokens=u.prompt_tokens if u else 0, output_tokens=u.completion_tokens if u else 0
    )
    return Response(message=message, usage=usage, stop_reason=choice.finish_reason or "")


def _tool_call(c: Any) -> ToolCall:
    raw = c.function.arguments or "{}"
    try:
        arguments = json.loads(raw)
    except json.JSONDecodeError:
        arguments = None
    if not isinstance(arguments, dict):
        return ToolCall(id=c.id, name=c.function.name, arguments={}, invalid_arguments=raw)
    return ToolCall(id=c.id, name=c.function.name, arguments=arguments)
