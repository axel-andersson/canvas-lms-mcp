"""Accuracy, token use and turn count."""

from canvas_eval.agent.trace import Trace
from canvas_eval.judge.base import Judgment


class Accuracy:
    name = "accuracy"

    def compute(self, traces: list[Trace], judgments: list[Judgment]) -> float:
        return sum(j.score for j in judgments) / len(judgments) if judgments else 0.0


class MeanTokens:
    name = "mean_tokens"

    def compute(self, traces: list[Trace], judgments: list[Judgment]) -> float:
        totals = [
            sum(t.usage.input_tokens + t.usage.output_tokens for t in tr.turns) for tr in traces
        ]
        return sum(totals) / len(totals) if totals else 0.0


class MeanTurns:
    name = "mean_turns"

    def compute(self, traces: list[Trace], judgments: list[Judgment]) -> float:
        return sum(len(tr.turns) for tr in traces) / len(traces) if traces else 0.0
