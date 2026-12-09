"""What one agent run records: everything needed for judging and metrics."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel

from canvas_eval.llm.base import Message, Usage

StoppedBy = Literal["answer", "max_turns", "context_limit", "error"]


class ToolEvent(BaseModel):
    name: str
    arguments: dict[str, Any]
    result: str
    is_error: bool = False
    started_at: datetime
    duration_s: float


class Turn(BaseModel):
    """One model call, and the tool calls it asked for."""

    usage: Usage
    tool_events: list[ToolEvent] = []


class Trace(BaseModel):
    question_id: str
    components: str  # Components.key, e.g. "browse+literal+semantic"
    provider: str
    model: str
    answer: str  # empty unless stopped_by == "answer"
    stopped_by: StoppedBy
    error: str | None = None
    turns: list[Turn]
    messages: list[Message]  # full transcript, starting with the question
    started_at: datetime
    duration_s: float
