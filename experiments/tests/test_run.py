import json

import pytest
from canvas_eval.agent import ToolUseAgent
from canvas_eval.dataset import Question
from canvas_eval.run import read_traces, run_questions, system_prompt
from eval_fakes import ScriptedLLM, answer

pytestmark = pytest.mark.anyio


def questions(n):
    return [
        Question(id=f"q{i}", category="logistics", question=f"Q{i}?", golden_answer="")
        for i in range(n)
    ]


def agent(llm, components="none"):
    return ToolUseAgent(llm, system="sys", max_turns=3, components=components, server=None)


async def test_writes_one_trace_per_question(tmp_path):
    out = tmp_path / "traces.jsonl"
    await run_questions(questions(3), agent(ScriptedLLM(answer("a"))), out, concurrency=2)

    lines = out.read_text().splitlines()
    assert sorted(json.loads(line)["question_id"] for line in lines) == ["q0", "q1", "q2"]


async def test_resume_skips_answered_and_retries_errors(tmp_path):
    out = tmp_path / "traces.jsonl"
    await run_questions(questions(2), agent(ScriptedLLM(RuntimeError("down"))), out)
    await run_questions(questions(1), agent(ScriptedLLM(answer("a"))), out)

    llm = ScriptedLLM(answer("b"))
    await run_questions(questions(2), agent(llm), out)

    assert len(llm.calls) == 1  # only q1, whose last trace was an error
    latest = read_traces(out)
    assert {t.question_id: t.answer for t in latest} == {"q0": "a", "q1": "b"}


async def test_resume_is_per_component_config(tmp_path):
    out = tmp_path / "traces.jsonl"
    await run_questions(questions(1), agent(ScriptedLLM(answer("a")), "none"), out)
    llm = ScriptedLLM(answer("b"))
    await run_questions(questions(1), agent(llm, "browse"), out)

    assert len(llm.calls) == 1
    assert len(read_traces(out)) == 2


def test_system_prompt_mentions_tools_only_when_there_are_some():
    with_tools, without = system_prompt(tools=True), system_prompt(tools=False)
    assert "tools" in with_tools and "tools" not in without
    assert "{" not in with_tools + without


def test_resumed_run_refuses_a_changed_config(tmp_path):
    from canvas_eval.run import _keep_config

    config, copy = tmp_path / "agent.yaml", tmp_path / "copy.yaml"
    config.write_text("a")
    _keep_config(config, copy)
    _keep_config(config, copy)  # same config: fine
    config.write_text("b")
    with pytest.raises(SystemExit, match="new run id"):
        _keep_config(config, copy)
