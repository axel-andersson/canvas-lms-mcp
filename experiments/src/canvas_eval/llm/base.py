"""Provider-independent LLM interface. Providers convert to/from these types."""

from typing import Any, Literal, Protocol

from pydantic import BaseModel


class LLMConfig(BaseModel):
    """The `llm:` section of configs/agent.yaml."""

    provider: Literal["anthropic", "openai_compat"]
    model: str
    base_url: str | None = None  # openai_compat only, e.g. http://localhost:8000/v1 for vLLM
    params: dict[str, Any] = {}  # passed unchanged to the SDK's create call


class ToolSpec(BaseModel):
    name: str
    description: str
    input_schema: dict[str, Any]


class ToolCall(BaseModel):
    id: str
    name: str
    arguments: dict[str, Any]
    invalid_arguments: str | None = None  # raw arguments text that was not a JSON object


class Usage(BaseModel):
    """Tokens for one model call. `input_tokens` includes cached input: totals, not billing."""

    input_tokens: int = 0
    output_tokens: int = 0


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


class ContextLimitExceeded(Exception):
    """The conversation no longer fits the model's context window."""


class LLM(Protocol):
    provider: str
    model: str

    async def complete(
        self, system: str, messages: list[Message], tools: list[ToolSpec]
    ) -> Response: ...
