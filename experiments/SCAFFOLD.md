# experiments/ (canvas-eval)

Runs the agent on question datasets under each condition, judges the answers, reports metrics.
**Never imports `canvas_mcp`.** The server is started as `canvas-mcp serve --tools ...` over stdio.

| Path | Job |
|---|---|
| `src/canvas_eval/llm/` | `LLM` interface + providers. Returns our own `Response` with token usage. |
| `src/canvas_eval/agent/` | `Agent` interface, tool-use loop, MCP client, `Trace` (turns, tool calls, tokens). |
| `src/canvas_eval/conditions.py` | Condition = name + server launch args (`None` = baseline, no server). |
| `src/canvas_eval/dataset.py` | `Question` schema + JSONL loading. |
| `src/canvas_eval/judge/` | `Judge` interface: LLM judge, exact match. |
| `src/canvas_eval/prompts/` | Agent system prompt and judge prompt, as Markdown. |
| `src/canvas_eval/metrics/` | `Metric` interface: accuracy, tokens, turns, retrieval hit rate. |
| `src/canvas_eval/run.py` | dataset × condition → `results/<run_id>/traces.jsonl` |
| `configs/` | Conditions and judge settings (YAML). |
| `datasets/` | Questions with golden answers. See `datasets/SCAFFOLD.md`. |
| `results/<run_id>/` | Traces, judgments, copy of config. Gitignored. |

Flow: `canvas-eval run` → `canvas-eval judge <run_id>` → `canvas-eval report <run_id>`.
Judging reads stored traces, so it can be re-run without re-running the agent.

No course snapshot is possible, so traces record tool-call timestamps. Run all conditions
for a dataset close together, and re-index right before.
