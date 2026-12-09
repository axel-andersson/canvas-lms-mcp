import pytest
from canvas_eval.agent import ToolUseAgent
from canvas_eval.llm import ContextLimitExceeded, ToolCall
from eval_fakes import ScriptedLLM, answer, call, make_server, tool_use

pytestmark = pytest.mark.anyio


def agent(llm, server=make_server, max_turns=5):
    return ToolUseAgent(llm, system="sys", max_turns=max_turns, components="x", server=server)


async def test_baseline_answers_without_tools():
    llm = ScriptedLLM(answer("42"))
    trace = await agent(llm, server=None).run("q1", "What?")

    assert (trace.stopped_by, trace.answer, len(trace.turns)) == ("answer", "42", 1)
    assert llm.calls[0][2] == []  # no tools offered
    assert [m.role for m in trace.messages] == ["user", "assistant"]
    assert (trace.provider, trace.model, trace.components) == ("fake", "scripted", "x")


async def test_tool_call_then_answer():
    llm = ScriptedLLM(tool_use(call("echo", text="hi")), answer("done"))
    trace = await agent(llm).run("q1", "What?")

    assert trace.stopped_by == "answer" and trace.answer == "done"
    assert {t.name for t in llm.calls[0][2]} == {"echo", "fail", "count"}
    event = trace.turns[0].tool_events[0]
    assert (event.name, event.arguments, event.result, event.is_error) == (
        "echo",
        {"text": "hi"},
        "echo: hi",
        False,
    )
    tool_msg = trace.messages[2]
    assert (tool_msg.role, tool_msg.tool_call_id, tool_msg.content) == ("tool", "c1", "echo: hi")
    assert [m.role for m in llm.calls[1][1]] == ["user", "assistant", "tool"]
    assert sum(t.usage.input_tokens for t in trace.turns) == 20


async def test_max_turns_gives_empty_answer():
    llm = ScriptedLLM(tool_use(call("echo", text="again")))
    trace = await agent(llm, max_turns=3).run("q1", "What?")

    assert (trace.stopped_by, trace.answer, len(trace.turns)) == ("max_turns", "", 3)


async def test_tool_errors_go_back_to_the_model():
    bad_json = ToolCall(id="c3", name="echo", arguments={}, invalid_arguments="{not json")
    llm = ScriptedLLM(
        tool_use(call("nope", id="c1"), call("fail", id="c2"), bad_json), answer("ok")
    )
    trace = await agent(llm).run("q1", "What?")

    assert trace.stopped_by == "answer"
    events = trace.turns[0].tool_events
    assert all(e.is_error for e in events)
    assert "Unknown tool" in events[0].result
    assert "boom" in events[1].result
    assert "not valid JSON" in events[2].result
    assert [m.is_error for m in trace.messages[2:5]] == [True, True, True]


async def test_context_limit():
    llm = ScriptedLLM(tool_use(call("echo", text="hi")), ContextLimitExceeded("too long"))
    trace = await agent(llm).run("q1", "What?")

    assert (trace.stopped_by, trace.answer, trace.error) == ("context_limit", "", "too long")
    assert len(trace.turns) == 1


async def test_other_errors_are_recorded():
    llm = ScriptedLLM(RuntimeError("server down"))
    trace = await agent(llm).run("q1", "What?")

    assert trace.stopped_by == "error" and "server down" in trace.error


async def test_fresh_server_per_question():
    llm = ScriptedLLM(tool_use(call("count")), answer("ok"), tool_use(call("count")), answer("ok"))
    a = agent(llm)
    first, second = await a.run("q1", "?"), await a.run("q2", "?")

    assert first.turns[0].tool_events[0].result == "1"
    assert second.turns[0].tool_events[0].result == "1"
