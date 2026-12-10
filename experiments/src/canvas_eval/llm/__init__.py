from canvas_eval.llm.base import (
    LLM,
    ContextLimitExceeded,
    LLMConfig,
    Message,
    Response,
    ToolCall,
    ToolSpec,
    Usage,
)

__all__ = [
    "LLM",
    "ContextLimitExceeded",
    "LLMConfig",
    "Message",
    "Response",
    "ToolCall",
    "ToolSpec",
    "Usage",
    "make_llm",
]


def make_llm(config: LLMConfig) -> LLM:
    match config.provider:
        case "anthropic":
            from canvas_eval.llm.anthropic import AnthropicLLM

            return AnthropicLLM(config.model, config.params)
        case "openai_compat":
            from canvas_eval.llm.openai_compat import OpenAICompatLLM

            return OpenAICompatLLM(config.model, config.base_url, config.params)
    raise ValueError(f"Unknown LLM provider: {config.provider}")
