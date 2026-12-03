"""LLM-as-a-judge: compares the answer to the golden answer. Prompt lives in prompts/judge.md."""

from canvas_eval.dataset import Question
from canvas_eval.judge.base import Judgment
from canvas_eval.llm import LLM


class LLMJudge:
    def __init__(self, llm: LLM) -> None:
        self.llm = llm

    def score(self, question: Question, answer: str, components: str) -> Judgment:
        raise NotImplementedError
