"""Anthropic provider. Implement against the official `anthropic` SDK."""

from canvas_eval.llm.base import Message, Response, ToolSpec


class AnthropicLLM:
    def __init__(self, model: str) -> None:
        self.model = model

    def complete(self, system: str, messages: list[Message], tools: list[ToolSpec]) -> Response:
        raise NotImplementedError
