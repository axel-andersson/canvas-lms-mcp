# index/

Builds the search index that `tools/search/` reads. Design: [search.md](../../../../docs/design/search.md);
order of work: [search-plan.md](../../../../docs/design/search-plan.md).

```
walk() ──Visit──▶ chunker ──Chunk──▶ embedder ──▶ store (items, chunks, full-text index, vectors)
```

`canvas-mcp index` consumes the same `walk()` as `canvas-mcp dump`. Chunks follow the parts
`open` shows (`parse/sections.py`), so a hit's `pages` can be passed to `open(ref, pages=...)`.

| File | Job | Step |
|---|---|---|
| `models.py` | `Chunk`, `Hit`; `Edge` for graph | 1 |
| `cli.py` | `canvas-mcp index` arguments and entry point | 1 (stub), 3 |
| `manifest.py` | records what built the index; a mismatch is refused with `--rebuild` as the fix | 3 (moves into `meta`) |
| `text.py` | which items are indexed, and their indexed text | 2 |
| `chunk/` | parts → chunks within `chunk_tokens` | 2 |
| `store/` | one SQLite file, `search.db`: items, chunks, FTS5, vectors | 3, 5 |
| `build.py` | walk → chunk → store | 3 |
| `embed/` | multilingual e5, local | 5 |
| `graph/` | link graph, stretch goal on its own branch | — |

Each step adds its interfaces (`Chunker`, the store) when it first uses them.
