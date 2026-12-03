"""Plain tool-use loop: call the LLM, run the tools it asks for, repeat until it answers."""

from mcp import ClientSession

from canvas_eval.agent.trace import Trace
from canvas_eval.llm import LLM


class ToolUseAgent:
    def __init__(
        self, llm: LLM, session: ClientSession | None, system: str, max_turns: int, components: str
    ) -> None:
        self.llm = llm
        self.session = session  # None = baseline, no tools
        self.system = system
        self.max_turns = max_turns
        self.components = components

    async def run(self, question_id: str, question: str) -> Trace:
        # TODO: list tools from session -> ToolSpec; loop llm.complete / session.call_tool,
        #       record Usage + ToolEvents per Turn; stop on final answer or max_turns
        raise NotImplementedError
