from typing import Protocol

from canvas_eval.agent.trace import Trace


class Agent(Protocol):
    components: str  # Components.key of the server it uses, recorded in every trace

    async def run(self, question_id: str, question: str) -> Trace: ...
