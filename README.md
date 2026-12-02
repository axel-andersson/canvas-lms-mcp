# canvas-lms-mcp

An MCP server for Canvas LMS courses, and experiments measuring how much it helps an AI agent.

- [`server/`](server/): the MCP server (`canvas-mcp`). A standalone product.
- [`experiments/`](experiments/): agent, datasets, LLM-as-a-judge evaluation (`canvas-eval`).
- [`report/`](report/): the project report.

```bash
uv sync --all-packages
uv run lint-imports      # checks that server and experiments stay independent
```

See [SCAFFOLD.md](SCAFFOLD.md) for the structure and its rules.
