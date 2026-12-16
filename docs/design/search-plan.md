# Plan: search

Implements [search.md](search.md). One PR per step, each mergeable on its own with tests passing.
Date: 2026-12-16.

## Order

The tool contract comes first, so experiments can target it while the rest is built. Literal
search then works end to end before any model is added, and the hit-rate script follows right
after it, so each later retrieval mode is measured as soon as it lands.

| # | PR | Result |
|---|---|---|
| 1 | Tool contract and skeleton | `search` has its final schema; old stubs gone |
| 2 | Indexed text and chunking | Items → chunks whose `parts` `open` accepts |
| 3 | Store and `canvas-mcp index` (literal) | BM25 search works end to end |
| 4 | Hit-rate script | Literal measured; chunk size can be tuned |
| 5 | Embedding (semantic) | Dense search works; the chunker counts real tokens |
| 6 | Fusion (both) | RRF over both rankings |
| 7 | Cleanup and docs | Docs match the code; open questions answered |

## Rules for every PR

- Change files under `index/` and `tools/search/`. Outside them, only the edits listed below.
- Leave `walk.py`, `parse/`, `tools/__init__.py`, `tools/session.py`, `tests/fakes.py` and
  `index/graph/` alone. Graph plugs in through the hooks from step 1.
- New fakes go in `tests/index_fakes.py`.

## 1. Tool contract and skeleton

- `tools/search/__init__.py`: final schema `search(query: str)`, without `k`. The description
  states `k` and that another query gets other results.
- `tools/search/hits.py`: hit format, including one fixed line per hit
  (`ref: file:12 · parts: 3-5`) that scripts can parse.
- `tools/search/searcher.py`: `Searcher` stub. Without an index, it returns a message saying to
  run `canvas-mcp index`.
- Hooks that return `[]`: `index/observers.py` (`make_observers`) and
  `tools/search/decorators.py` (`make_decorators`).
- `index/models.py`: `Chunk` and `Hit` as in the design. Keep `Edge`; drop the rest.
- `index/cli.py`: `add_parser(sub)` and `run(args, settings)`. `__main__.py`: a 2-line hook.
- `config.py`: `chunker = "parts"`, and one appended block with `embed_model`, `chunk_tokens`,
  `search_k` and `search_n`. `vector_store` stays, unused.
- Delete `index/{pipeline,links}.py`, `index/sources/`, `index/store/{base,memory}.py`,
  `index/chunk/fixed.py` and `index/SCAFFOLD.md`, and add `index/README.md`.
- Tests: the tool's name, schema and description are the same in every combination of the
  `literal`/`semantic`/`graph` flags; the hit format is fixed.

## 2. Indexed text and chunking

- `index/text.py`: `indexable(parsed)` leaves out `module:` items. `index_text(parsed)` is
  `for_embedding` with the ref and URL removed from the info line and "Files on this page"
  dropped. Post-processed here, so `parse/` doesn't change.
- `index/chunk/parts.py`: `PartChunker` over `split_parts(text, browse_max_chars)`. It merges
  small parts and splits large ones, and sets `parts` and `label`.
- `index/chunk/split.py`: splits one part over `chunk_tokens` at paragraph, then line, then
  sentence, then word.
- The chunker takes `count_tokens: Callable[[str], int]`. Use a word-count approximation until
  step 5.
- Tests: a page, an assignment, a PDF and a web page. Contract test: every chunk's `parts` passes
  `paging.parse_spec`, and `open(ref, pages=parts)` contains the chunk's first line.

## 3. Store and `canvas-mcp index` (literal)

- `index/store/schema.py`: `items`, `chunks`, `meta(key, value)`, and `chunks_fts` (FTS5,
  `unicode61 remove_diacritics 0`).
- `index/store/store.py`: `ChunkStore` with `replace_course`, `get` and
  `literal(query, n, course_id)`.
- `index/store/fts.py`: `to_match(query)`. It quotes each word and joins them with OR, so the
  agent's punctuation can't break the query.
- `index/manifest.py`: reads and writes `meta`. Records the chunker, `chunk_tokens` and
  `browse_max_chars`; a mismatch is refused with a hint to run `--rebuild`.
- `index/build.py`: `walk()` → `indexable` → chunk → store, then calls the observers. It logs and
  skips visits with errors, and passes the walk `limit` explicitly.
- `Searcher`: the literal ranking, cut to `k`. It records returned `web:` refs with
  `session.remember_ref`.
- Tests: index a fake course, then search. Å/ä/ö stay distinct; the query `"får"` doesn't
  match `far`. Indexing a course twice leaves no duplicate chunks.

## 4. Hit-rate script

- New files only: `experiments/src/canvas_eval/retrieval/hit_rate.py` and
  `experiments/configs/retrieval/`. It launches the server through `Components.launch()`, calls
  `search` directly, sets `k` with `CANVAS_SEARCH_K`, and reads refs from the fixed hit line.
- Output: hit rate@k per setup, with the misses listed for inspection.
- After this PR: tune `chunk_tokens`, and decide whether dates stay in the indexed text.

## 5. Embedding (semantic)

- `index/embed/local.py`: an e5 embedder. Uses sentence-transformers, imported only when used.
  Adds the `query: `/`passage: ` prefixes, normalises vectors, and picks the device (mps, then
  cuda, then cpu). `count_tokens` uses the model's tokenizer.
- `chunks_vec` (sqlite-vec) and `ChunkStore.nearest(vector, n, course_id)`. The manifest
  records the embedder id and dimension.
- `server/pyproject.toml`: `sentence-transformers` and `sqlite-vec` in the `[index]` extra. Merge
  `feat/agent-loop` first, then regenerate `uv.lock` with `uv lock`.
- Tests use the fake embedder from `tests/index_fakes.py`. One test that loads the real model is
  marked slow.
- Decide `-small` or `-base` from the hit-rate script.

## 6. Fusion (both)

- `tools/search/fusion.py`: `rrf(rankings, c=60)`, a pure function.
- `Searcher`: with both flags on, takes the top `search_n` of each ranking, fuses them and cuts to
  `k`.
- Tests: the RRF ordering on fixed rankings, and a chunk found by only one ranking.
- Settle the `k` and `n` defaults from the hit-rate script.

## 7. Cleanup and docs

- `index/README.md`, `WALK.md` ("What is followed", "Not done yet"), and `search.md` (status, the
  manifest stored in `meta`, answers to the open questions, the note that a page longer than
  browse's budget is cut by `open` and can only be fully read in search hits).
- Optional: re-embed only items whose `content_hash` changed.

## Graph (separate branch, after step 1)

Branch from main once step 1 has merged. Graph adds `graph_*` tables in `search.db`, created by
its own code; an observer from `make_observers` records edges; a decorator from
`make_decorators` adds context to each hit. No file from steps 1–6 needs to change.
