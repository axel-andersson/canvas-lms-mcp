# server/ (canvas-mcp)

A standalone MCP server. It must make sense to someone who has never seen `experiments/`.

| Path | Job |
|---|---|
| `canvas/` | Course data access. `CourseAPI` protocol; `CanvasCourse` (live API) built on `CanvasHTTP`. |
| `canvas/auth/` | Pluggable auth as `httpx.Auth`, chosen by `CANVAS_AUTH`: `token` (personal access token); `oauth` (developer key, stub). |
| `tools/` | MCP toolsets (`browse`, `search`, `graph`), each with `register(mcp, **deps)`. |
| `index/` | `canvas-mcp index`: builds the vector index and link graph. See `index/SCAFFOLD.md`. |
| `app.py` | Builds the MCPServer server from the chosen toolsets. |
| `config.py` | All settings (env vars, prefix `CANVAS_`), including which implementations to use. |

Tests use fakes of `CourseAPI` etc. in `tests/fakes.py`, so they need no Canvas or keys.
