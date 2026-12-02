"""Provider-independent LLM interface. Providers convert to/from these types."""

from typing import Any, Literal, Protocol

from pydantic import BaseModel


class ToolSpec(BaseModel):
    name: str
    description: str
    input_schema: dict[str, Any]


class ToolCall(BaseModel):
    id: str
    name: str
    arguments: dict[str, Any]


class Usage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0


class Message(BaseModel):
    role: Literal["user", "assistant", "tool"]
    content: str = ""
    tool_calls: list[ToolCall] = []
    tool_call_id: str | None = None  # for role="tool"
    is_error: bool = False
    raw: Any = None  # provider-native content, replayed unchanged (e.g. thinking blocks)


class Response(BaseModel):
    message: Message
    usage: Usage
    stop_reason: str


class LLM(Protocol):
    def complete(
        self, system: str, messages: list[Message], tools: list[ToolSpec]
    ) -> Response: ...
