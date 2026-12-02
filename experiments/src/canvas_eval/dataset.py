"""Question schema and loading."""

from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel


class Category(StrEnum):
    LOGISTICS = "logistics"
    CONTENTS = "contents"
    QUIZ = "quiz"
    HIGH_LEVEL = "high_level"


class Question(BaseModel):
    id: str
    category: Category
    question: str
    golden_answer: str
    source_refs: list[str] = []
    judge: str = "llm"
    generated_by: str = "human"
    verified: bool = False
    notes: str = ""


def load_questions(path: Path) -> list[Question]:
    lines = path.read_text().splitlines()
    return [Question.model_validate_json(line) for line in lines if line.strip()]
