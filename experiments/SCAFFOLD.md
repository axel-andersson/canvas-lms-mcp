# experiments/ (canvas-eval)

Runs the agent on question datasets once per component config, judges the answers, reports metrics.
**Never imports `canvas_mcp`** (it depends on it only for the executable). The server is started as `canvas-mcp serve --browse --no-graph ...` over stdio.

| Path | Job |
|---|---|
| `src/canvas_eval/llm/` | `LLM` interface + providers (`anthropic`, `openai_compat` for vLLM). Returns our own `Response` with token usage. |
| `src/canvas_eval/agent/` | `Agent` interface, tool-use loop, MCP client, `Trace` (turns, tool calls, tokens). |
| `src/canvas_eval/components.py` | `Components`: the server's four switches (browse, literal, semantic, graph) + optional display `label`. All off = no server. |
| `src/canvas_eval/dataset.py` | `Question` schema + JSONL loading. |
| `src/canvas_eval/judge/` | `Judge` interface: LLM judge, exact match. |
| `src/canvas_eval/prompts/` | Agent system prompt and judge prompt, as Markdown. |
| `src/canvas_eval/metrics/` | `Metric` interface: accuracy, tokens, turns, retrieval hit rate. |
| `src/canvas_eval/run.py` | dataset × component config → `results/<run_id>/traces.jsonl` |
| `configs/` | Component configs (`components/*.yaml`), agent (`agent.yaml`, `agent-vllm.yaml`) and judge settings. |
| `datasets/` | Questions with golden answers. See `datasets/SCAFFOLD.md`. |
| `results/<run_id>/` | Traces, judgments, copy of config. Gitignored. |

Flow: `canvas-eval run` → `canvas-eval judge <run_id>` → `canvas-eval report <run_id>`.
Judging reads stored traces, so it can be re-run without re-running the agent.

No course snapshot is possible, so traces record tool-call timestamps. Run all component configs
for a dataset close together, and re-index right before.

## Component configs

Each file in `configs/components/` switches the server's components on or off; `label` is
only for tables and plots. Traces and judgments record `Components.key`
(e.g. `browse+literal+semantic`), so results say exactly what was tested.

| Label | browse | literal | semantic | graph |
|---|---|---|---|---|
| `baseline` | | | | |
| `browse` | ✓ | | | |
| `browse-bm25` | ✓ | ✓ | | |
| `browse-dense` | ✓ | | ✓ | |
| `browse-hybrid` | ✓ | ✓ | ✓ | |
| `browse-hybrid-graph` | ✓ | ✓ | ✓ | ✓ |
| `hybrid` | | ✓ | ✓ | |
| `hybrid-graph` | | ✓ | ✓ | ✓ |

Further ablations (e.g. `semantic` without `browse`) are just another file.

