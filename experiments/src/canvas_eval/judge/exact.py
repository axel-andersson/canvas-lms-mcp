"""Normalized exact match, for dates, numbers and other short factual answers."""

from canvas_eval.dataset import Question
from canvas_eval.judge.base import Judgment


class ExactJudge:
    def score(self, question: Question, answer: str, components: str) -> Judgment:
        raise NotImplementedError
