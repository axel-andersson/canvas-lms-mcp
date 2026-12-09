# Repository structure

Two packages, connected **only** through the MCP protocol:

| Package | Path | Role |
|---|---|---|
| `canvas-mcp` | `server/` | The product: Canvas API access, indexing, MCP tools. |
| `canvas-eval` | `experiments/` | The research: agent loop, datasets, judge, reports. |
| (vLLM) | `inference/` | Serves local models over an OpenAI-compatible API. Own lockfile, not a workspace member. |

## Rules
1. **The server never imports experiments, and experiments never import the server.** Experiments launch
   `canvas-mcp serve` as a subprocess and use an MCP client. Enforced by `uv run lint-imports`.
2. **No experiment logic in the server.** Server options (e.g. `--no-graph`) must make sense for any user.
3. **Replaceable parts sit behind small interfaces.** Pattern: `base.py` (Protocol) + one file
   per implementation + a `make_*()` factory in `__init__.py`, driven by config. Code depends on
   the Protocol only. Interface methods return our own models, never vendor SDK objects.
4. **Every interface has a fake** for tests (no Canvas or API keys needed).
5. **Files are ~300 lines max**, split by what the code does.
