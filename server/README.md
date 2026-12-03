# canvas-mcp

An MCP server that lets AI agents browse and search a Canvas LMS course.

## Configuration
Copy `.env.example` to `.env` and fill it in. You need a Canvas access token
(Canvas → Account → Settings → New access token).

## Usage
```bash
canvas-mcp index                               # build search index + link graph (needed for search/graph)
canvas-mcp serve                               # stdio MCP server, every component on
canvas-mcp serve --no-literal --no-semantic --no-graph   # browse only, no index needed
```

## Components

The server is built from four components, each switched on or off with `--name` /
`--no-name` or `CANVAS_<NAME>=true|false`. All are on by default.

| Component | What it does | Tools | Needs index |
|---|---|---|---|
| `browse` | One item at a time, fresh from Canvas on every call, with its forward links. | `course_overview`, `list_items`, `open` | no |
| `literal` | Search pre-indexed chunks by exact words (BM25). | `search` | yes |
| `semantic` | Search pre-indexed chunks by meaning (embeddings). | `search` | yes |
| `graph` | Add link-graph context to each search hit: what links to it, the anchor text and sentences pointing at it, neighbouring items. | (changes `search` results) | yes |

- `search` exists when `literal` or `semantic` is on. With both on, the two rankings are
  fused (hybrid). `graph` needs at least one of them.
- `search` has the same name, schema and description whatever the switches; only its
  results change. Turning a component off therefore never changes what the agent is told.
- `canvas-mcp index` always builds everything (chunks, literal index, embeddings, graph),
  so every combination searches exactly the same chunks.
- Search chunks follow the same pages, slides and sections that `open(ref, pages=...)`
  reads (`parse/sections.py`), so a hit on "Page 12" can be read with `pages="12"`.

**External pages** open only when something the agent was shown links to them (a course
item, or for an external page, the PDF/PPTX files it links to on the same host). Search
hits count as shown. This keeps the agent inside what the course makes reachable.
