"""Providers against fake SDK clients: message conversion, usage, context-limit errors."""

from types import SimpleNamespace

import anthropic
import httpx
import openai
import pytest
from anthropic.types import Message as AnthropicMessage
from canvas_eval.llm import ContextLimitExceeded, Message, ToolCall, ToolSpec
from canvas_eval.llm.anthropic import AnthropicLLM
from canvas_eval.llm.openai_compat import OpenAICompatLLM
from openai.types.chat import ChatCompletion

pytestmark = pytest.mark.anyio

TOOLS = [ToolSpec(name="open", description="Open", input_schema={"type": "object"})]
HISTORY = [
    Message(role="user", content="Q?"),
    Message(
        role="assistant",
        tool_calls=[
            ToolCall(id="a", name="open", arguments={"ref": "x"}),
            ToolCall(id="b", name="open", arguments={}, invalid_arguments="{bad"),
        ],
    ),
    Message(role="tool", content="X", tool_call_id="a"),
    Message(role="tool", content="err", tool_call_id="b", is_error=True),
]
REQUEST = httpx.Request("POST", "http://test")


class FakeCreate:
    def __init__(self, result):
        self.result, self.kwargs = result, None

    async def __call__(self, **kwargs):
        self.kwargs = kwargs
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def anthropic_llm(result, params=None):
    create = FakeCreate(result)
    client = SimpleNamespace(messages=SimpleNamespace(create=create))
    return AnthropicLLM("claude-test", params or {}, client=client), create


def anthropic_message(content, stop_reason="end_turn"):
    return AnthropicMessage.model_validate(
        {
            "id": "m",
            "type": "message",
            "role": "assistant",
            "model": "claude-test",
            "content": content,
            "stop_reason": stop_reason,
            "usage": {
                "input_tokens": 5,
                "cache_creation_input_tokens": 100,
                "cache_read_input_tokens": 1000,
                "output_tokens": 7,
            },
        }
    )


async def test_anthropic_request_and_response():
    reply = anthropic_message(
        [
            {"type": "text", "text": "Let me look."},
            {"type": "tool_use", "id": "t1", "name": "open", "input": {"ref": "y"}},
        ],
        stop_reason="tool_use",
    )
    llm, create = anthropic_llm(reply, {"temperature": 0})
    response = await llm.complete("sys", HISTORY, TOOLS)

    kw = create.kwargs
    assert kw["system"] == "sys" and kw["temperature"] == 0 and kw["max_tokens"] > 0
    assert kw["cache_control"] == {"type": "ephemeral"}
    assert kw["tools"] == [
        {"name": "open", "description": "Open", "input_schema": {"type": "object"}}
    ]
    assert [m["role"] for m in kw["messages"]] == ["user", "assistant", "user"]
    results = kw["messages"][2]["content"]  # both tool results in one user message
    assert [(r["tool_use_id"], r["is_error"]) for r in results] == [("a", False), ("b", True)]

    assert response.message.content == "Let me look."
    assert response.message.tool_calls == [ToolCall(id="t1", name="open", arguments={"ref": "y"})]
    assert (response.usage.input_tokens, response.usage.output_tokens) == (1105, 7)


async def test_anthropic_replays_raw_content():
    reply = anthropic_message([{"type": "text", "text": "Hi"}])
    llm, create = anthropic_llm(reply)
    first = await llm.complete("sys", [Message(role="user", content="Q")], [])
    await llm.complete("sys", [Message(role="user", content="Q"), first.message], [])

    assert "tools" not in create.kwargs
    assert create.kwargs["messages"][1]["content"] == [{"type": "text", "text": "Hi"}]


@pytest.mark.parametrize(
    "result",
    [
        anthropic.BadRequestError(
            "prompt is too long: 210000 tokens > 200000 maximum",
            response=httpx.Response(400, request=REQUEST),
            body=None,
        ),
        anthropic_message([], stop_reason="model_context_window_exceeded"),
    ],
)
async def test_anthropic_context_limit(result):
    llm, _ = anthropic_llm(result)
    with pytest.raises(ContextLimitExceeded):
        await llm.complete("sys", HISTORY, TOOLS)


def openai_llm(result, params=None):
    create = FakeCreate(result)
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    return OpenAICompatLLM("qwen", "http://x/v1", params or {}, client=client), create


def completion(message, finish_reason="stop"):
    return ChatCompletion.model_validate(
        {
            "id": "c",
            "object": "chat.completion",
            "created": 0,
            "model": "qwen",
            "choices": [{"index": 0, "message": message, "finish_reason": finish_reason}],
            "usage": {"prompt_tokens": 50, "completion_tokens": 8, "total_tokens": 58},
        }
    )


async def test_openai_request_and_response():
    reply = completion(
        {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": "t1",
                    "type": "function",
                    "function": {"name": "open", "arguments": '{"ref": "y"}'},
                },
                {"id": "t2", "type": "function", "function": {"name": "open", "arguments": "nope"}},
            ],
        },
        finish_reason="tool_calls",
    )
    params = {"temperature": 0, "extra_body": {"chat_template_kwargs": {"enable_thinking": False}}}
    llm, create = openai_llm(reply, params)
    response = await llm.complete("sys", HISTORY, TOOLS)

    kw = create.kwargs
    assert kw["model"] == "qwen" and kw["temperature"] == 0 and "extra_body" in kw
    assert [m["role"] for m in kw["messages"]] == ["system", "user", "assistant", "tool", "tool"]
    sent = kw["messages"][2]["tool_calls"]
    assert [c["function"]["arguments"] for c in sent] == ['{"ref": "x"}', "{bad"]
    assert kw["tools"][0]["function"]["parameters"] == {"type": "object"}

    calls = response.message.tool_calls
    assert calls[0] == ToolCall(id="t1", name="open", arguments={"ref": "y"})
    assert (calls[1].arguments, calls[1].invalid_arguments) == ({}, "nope")
    assert (response.usage.input_tokens, response.usage.output_tokens) == (50, 8)
    assert response.stop_reason == "tool_calls"


async def test_openai_context_limit():
    error = openai.BadRequestError(
        "This model's maximum context length is 32768 tokens.",
        response=httpx.Response(400, request=REQUEST),
        body=None,
    )
    llm, _ = openai_llm(error)
    with pytest.raises(ContextLimitExceeded):
        await llm.complete("sys", HISTORY, TOOLS)


async def test_openai_other_bad_requests_propagate():
    error = openai.BadRequestError(
        "unknown model", response=httpx.Response(400, request=REQUEST), body=None
    )
    llm, _ = openai_llm(error)
    with pytest.raises(openai.BadRequestError):
        await llm.complete("sys", HISTORY, TOOLS)
