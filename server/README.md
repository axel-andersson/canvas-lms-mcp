# canvas-mcp

An MCP server that lets AI agents browse and search a Canvas LMS course.

## Configuration
Copy `.env.example` to `.env` and fill it in. You need a Canvas access token
(Canvas → Account → Settings → New access token).

## Usage
```bash
canvas-mcp index                               # build search index + link graph (needed for search/graph)
canvas-mcp serve                               # stdio MCP server, all toolsets
canvas-mcp serve --tools browse                # only the API browsing tools
```

## Toolsets
| Toolset | Tools | Needs index |
|---|---|---|
| `browse` | modules, pages, assignments, files | no |
| `search` | semantic search over course content | yes |
| `graph` | related content via the course's link graph | yes |
