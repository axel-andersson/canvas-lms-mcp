from canvas_eval.llm.base import LLM, Message, Response, ToolCall, ToolSpec, Usage

__all__ = ["LLM", "Message", "Response", "ToolCall", "ToolSpec", "Usage", "make_llm"]


def make_llm(provider: str, model: str) -> LLM:
    match provider:
        case "anthropic":
            from canvas_eval.llm.anthropic import AnthropicLLM

            return AnthropicLLM(model)
    raise ValueError(f"Unknown LLM provider: {provider}")
