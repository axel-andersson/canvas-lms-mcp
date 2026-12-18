"""Runs every question once per component config and stores traces in results/<run_id>/.

    results/<run_id>/traces.jsonl     one Trace per line, appended as each question finishes
    results/<run_id>/configs/         copies of the agent and component configs used

Re-running with the same run id resumes: questions that already have a trace for that
component config are skipped, except those whose last trace is an error. When a question
has several traces, the last line wins (see `read_traces`).
"""

import asyncio
import os
import shutil
from collections import Counter
from datetime import datetime
from pathlib import Path

import yaml
from pydantic import BaseModel

from canvas_eval.agent import Agent, ToolUseAgent, Trace
from canvas_eval.agent.mcp_client import stdio
from canvas_eval.components import load_components
from canvas_eval.dataset import Question, load_questions
from canvas_eval.llm import LLMConfig, make_llm

PROMPTS = Path(__file__).parent / "prompts"
TOOLS_NOTE = "Use the tools to find the answer in the course material."


class AgentConfig(BaseModel):
    """configs/agent.yaml. `server_dir` is relative to the config file."""

    llm: LLMConfig
    max_turns: int = 20
    server_dir: Path = Path("../../server")  # where the server's .env lives


def load_agent_config(path: Path) -> AgentConfig:
    config = AgentConfig.model_validate(yaml.safe_load(path.read_text()))
    config.server_dir = (path.parent / config.server_dir).resolve()
    return config


def system_prompt(tools: bool) -> str:
    template = (PROMPTS / "agent_system.md").read_text()
    return template.replace("{tools_note}\n", f"{TOOLS_NOTE}\n" if tools else "")


def read_traces(path: Path) -> list[Trace]:
    """The latest trace per (question, component config)."""
    if not path.exists():
        return []
    latest: dict[tuple[str, str], Trace] = {}
    for line in path.read_text().splitlines():
        if line.strip():
            trace = Trace.model_validate_json(line)
            latest[(trace.question_id, trace.components)] = trace
    return list(latest.values())


async def run_questions(
    questions: list[Question], agent: Agent, out: Path, concurrency: int = 4
) -> list[Trace]:
    """Run the questions not yet done for this agent's component config; append each trace."""
    done = {
        t.question_id
        for t in read_traces(out)
        if t.components == agent.components and t.stopped_by != "error"
    }
    todo = [q for q in questions if q.id not in done]
    semaphore = asyncio.Semaphore(concurrency)
    out.parent.mkdir(parents=True, exist_ok=True)

    async def one(q: Question) -> Trace:
        async with semaphore:
            trace = await agent.run(q.id, q.question)
        with out.open("a") as f:
            f.write(trace.model_dump_json() + "\n")
        tokens = sum(t.usage.input_tokens + t.usage.output_tokens for t in trace.turns)
        print(
            f"{q.id:<16} {agent.components:<28} {trace.stopped_by:<13} "
            f"{len(trace.turns):>2} turns {tokens:>7} tokens {trace.duration_s:6.1f}s"
            + (f"  {trace.error}" if trace.error else ""),
            flush=True,
        )
        return trace

    return list(await asyncio.gather(*(one(q) for q in todo)))


def _keep_config(path: Path, copy: Path) -> None:
    """Copy a config into the run; a resumed run must use the same config it started with."""
    if copy.exists() and copy.read_text() != path.read_text():
        raise SystemExit(f"{path} differs from {copy}, used earlier in this run: use a new run id")
    shutil.copy(path, copy)


def _server_env() -> dict[str, str]:
    """Variables the server subprocess needs beyond the few the MCP SDK passes on: CANVAS_*
    settings, and LD_LIBRARY_PATH (the Nix dev shell sets it for prebuilt wheels)."""
    return {
        k: v for k, v in os.environ.items() if k.startswith("CANVAS_") or k == "LD_LIBRARY_PATH"
    }


def default_run_id(model: str) -> str:
    return f"{datetime.now():%Y%m%d-%H%M%S}-{model.rsplit('/', 1)[-1]}"


async def run(
    datasets: list[Path],
    components: list[Path],
    agent_config: Path,
    results: Path,
    run_id: str | None = None,
    limit: int | None = None,
    concurrency: int = 4,
) -> Path:
    config = load_agent_config(agent_config)
    questions = [q for path in datasets for q in load_questions(path)][:limit]
    run_dir = results / (run_id or default_run_id(config.llm.model))
    (run_dir / "configs").mkdir(parents=True, exist_ok=True)
    for path in [agent_config, *components]:
        _keep_config(path, run_dir / "configs" / path.name)

    llm = make_llm(config.llm)
    server_env = _server_env()
    for path in components:
        comps = load_components(path)
        launch = comps.launch(env=server_env)
        agent = ToolUseAgent(
            llm,
            system=system_prompt(tools=launch is not None),
            max_turns=config.max_turns,
            components=comps.key,
            server=stdio(launch, cwd=config.server_dir) if launch else None,
        )
        traces = await run_questions(questions, agent, run_dir / "traces.jsonl", concurrency)
        summary = Counter(t.stopped_by for t in traces)
        print(f"== {comps.name}: {len(traces)} run, {dict(summary)}", flush=True)
    return run_dir
