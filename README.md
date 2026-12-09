# canvas-lms-mcp

An MCP server for Canvas LMS courses, and experiments measuring how much it helps an AI agent.

- [`server/`](server/): the MCP server (`canvas-mcp`). A standalone product. To use it from Claude Code, see
  [server/README.md](server/README.md#2-use-it-from-claude-code).
- [`experiments/`](experiments/): agent, datasets, LLM-as-a-judge evaluation (`canvas-eval`).
- [`inference/`](inference/): vLLM for local open-weight models. Not a workspace member, so
  its pinned dependencies stay out of the server's.
- [`report/`](report/): the project report.

```bash
uv sync --all-packages
uv run lint-imports      # checks that server and experiments stay independent
```

| Target | Command |
|---|---|
| MCP server | `uv run canvas-mcp serve --browse` (from `server/`, see [server/README.md](server/README.md)) |
| Agent runs | `uv run canvas-eval run --datasets … --components …` (see [experiments/README.md](experiments/README.md)) |
| Judge, report | `uv run canvas-eval judge <run_id>` / `report <run_id>` (not implemented yet) |
| Local model | `uv run --project inference vllm serve <model> …` (CUDA GPU) |

See [SCAFFOLD.md](SCAFFOLD.md) for the structure and its rules.
