from canvas_eval.judge.base import Judge, Judgment
from canvas_eval.judge.exact import ExactJudge
from canvas_eval.judge.llm_judge import LLMJudge
from canvas_eval.llm import LLM

__all__ = ["Judge", "Judgment", "make_judge"]


def make_judge(name: str, llm: LLM | None = None) -> Judge:
    match name:
        case "exact":
            return ExactJudge()
        case "llm" if llm is not None:
            return LLMJudge(llm)
    raise ValueError(f"Cannot build judge {name!r} (LLM judges need an llm)")
