from typing import Protocol

from canvas_eval.agent.trace import Trace
from canvas_eval.judge.base import Judgment


class Metric(Protocol):
    name: str

    def compute(self, traces: list[Trace], judgments: list[Judgment]) -> float: ...
