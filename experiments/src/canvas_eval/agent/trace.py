"""What one agent run records: everything needed for judging and metrics."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel

from canvas_eval.llm.base import Usage


class ToolEvent(BaseModel):
    name: str
    arguments: dict[str, Any]
    result: str
    is_error: bool = False
    started_at: datetime
    duration_s: float


class Turn(BaseModel):
    usage: Usage
    tool_events: list[ToolEvent] = []


class Trace(BaseModel):
    question_id: str
    components: str  # Components.key, e.g. "browse+literal+semantic"
    answer: str
    turns: list[Turn]
    stopped_by: str  # "answer" | "max_turns" | "error"
    started_at: datetime
