# server/ (canvas-mcp)

A standalone MCP server. It must make sense to someone who has never seen `experiments/`.

| Path | Job |
|---|---|
| `canvas/` | Course data access. `CourseAPI` protocol; `CanvasCourse` (live API) built on `CanvasHTTP`. |
| `tools/` | MCP toolsets (`browse`, `search`, `graph`), each with `register(mcp, **deps)`. |
| `index/` | `canvas-mcp index`: builds the vector index and link graph. See `index/SCAFFOLD.md`. |
| `app.py` | Builds the MCPServer server from the chosen toolsets. |
| `config.py` | All settings (env vars, prefix `CANVAS_`), including which implementations to use. |

Tests use fakes of `CourseAPI` etc. in `tests/fakes.py`, so they need no Canvas or keys.
