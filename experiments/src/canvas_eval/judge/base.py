from typing import Protocol

from pydantic import BaseModel

from canvas_eval.dataset import Question


class Judgment(BaseModel):
    question_id: str
    components: str  # Components.key
    score: float  # 0..1
    verdict: str  # e.g. "correct" | "partial" | "incorrect"
    rationale: str = ""


class Judge(Protocol):
    def score(self, question: Question, answer: str, components: str) -> Judgment: ...
