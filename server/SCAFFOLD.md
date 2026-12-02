# server/ (canvas-mcp)

A standalone MCP server. It must make sense to someone who has never seen `experiments/`.

| Path | Job |
|---|---|
| `canvas/` | Course data access (fetching only). `CourseAPI` protocol returns domain models identified by `Ref` (`page:slug`, `file:123`); `CanvasCourse` composes typed endpoints and maps schemas to models. |
| `canvas/auth/` | Pluggable auth as `httpx.Auth`, chosen by `CANVAS_AUTH`: `token` (personal access token); `oauth` (developer key, stub). |
| `parse/` | Fetched models -> formatted Markdown, metadata and links. One parser per model; no network. `for_agent` / `for_embedding` renderings. |
| `parse/files/` | File bytes -> text: one extractor per type (PDF, PPTX, plain text), `skip_reason` (what not to download), `parse_file`. |
| `content.py` | `open_item(course, ref, ctx, max_file_bytes)`: get + parse, downloading file contents when allowed. Used by the walker and browse tools. |
| `walk.py` | Walks a course from every entry point (course, front page, modules, lists) following refs. See `WALK.md`. |
| `export.py` | `canvas-mcp dump`: writes every reachable item as formatted Markdown for inspection. |
| `tools/` | MCP toolsets (`browse`, `search`, `graph`), each with `register(mcp, **deps)`. |
| `index/` | `canvas-mcp index`: builds the vector index and link graph. See `index/SCAFFOLD.md`. |
| `app.py` | Builds the MCPServer server from the chosen toolsets. |
| `config.py` | All settings (env vars, prefix `CANVAS_`), including which implementations to use. |

Tests use fakes of `CourseAPI` etc. in `tests/fakes.py`, so they need no Canvas or keys.
