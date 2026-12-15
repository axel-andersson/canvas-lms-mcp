# canvas-lms-mcp

An MCP server for Canvas LMS courses, and experiments measuring how much it helps an AI agent.

- [`server/`](server/): the MCP server (`canvas-mcp`). A standalone product. To use it from Claude Code, see
  [server/README.md](server/README.md#2-use-it-from-claude-code).
- [`experiments/`](experiments/): agent, datasets, LLM-as-a-judge evaluation (`canvas-eval`).
- [`report/`](report/): the project report.

```bash
uv sync --all-packages
uv run lint-imports      # checks that server and experiments stay independent
```

See [SCAFFOLD.md](SCAFFOLD.md) for the structure and its rules.
