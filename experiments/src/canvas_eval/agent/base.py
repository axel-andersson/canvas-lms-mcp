from typing import Protocol

from canvas_eval.agent.trace import Trace


class Agent(Protocol):
    async def run(self, question_id: str, question: str) -> Trace: ...
