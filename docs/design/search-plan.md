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
| 4 | Hit-rate script (deferred) | Literal measured; chunk size can be tuned |
| 5 | Embedding (semantic) | Dense search works; the chunker counts real tokens |
| 6 | Fusion (both) | RRF over both rankings |
| 7 | Cleanup and docs | Docs match the code; open questions answered |

## Rules for every PR

- Change files under `index/` and `tools/search/`. Outside them, only the edits listed below.
- Leave `walk.py`, `parse/`, `tools/__init__.py`, `tools/session.py`, `tests/fakes.py` and
  `index/graph/` alone.
- New fakes go in `tests/index_fakes.py`.

## 1. Tool contract and skeleton

The contract is what the agent sees (name, schema, description, output format); the skeleton is
config, the CLI entry point and the file layout.

- `tools/search/__init__.py`: final schema `search(query: str, course: str | None = None)`, as in
  [multi-course.md](multi-course.md#the-course-parameter), without `k`. The description states `k`
  and that another query gets other results. Text output only (`structured_output=False`).
  The `courses` tool is deferred, so until multi-course lands agents learn course ids only from
  hits and prompts.
- `tools/search/hits.py`: the XML hit format in [search.md](search.md#tool-output).
- `tools/search/searcher.py`: `Searcher` stub. Without an index, it returns a message saying to
  run `canvas-mcp index`; `serve` also logs a warning.
- `index/models.py`: `Chunk` as in the design (`ref` is `None` for the course item) and
  `Hit(chunk, score)`. Keep `Edge`; drop the rest.
- `index/cli.py`: `add_parser(sub)` and `run(args, settings)`. `__main__.py`: a 2-line hook.
- `config.py`: `chunker = "parts"`, and one appended block with `embed_model`, `chunk_tokens`,
  `search_k` and `search_n`. `vector_store` is removed.
- Delete `index/{pipeline,links}.py`, `index/sources/`, `index/store/{base,memory}.py`,
  `index/chunk/{base,fixed}.py` and `index/SCAFFOLD.md`, and add `index/README.md`. Interfaces
  (`Chunker`, store) are written in the step that first uses them.
- Tests: the tool's name, schema and description are the same in every combination of the
  `browse`/`literal`/`semantic`/`graph` flags; the hit format is fixed; every module imports.

## 2. Indexed text and chunking

- `index/text.py`: `indexable(parsed)` leaves out `module:` items. `index_item(parsed, budget)`
  is `for_embedding` with the ref and URL removed from the info line and "Files on this page"
  dropped. Post-processed here, so `parse/` doesn't change. Parts are split from the raw text
  first, as `open` does, so cleaning can't shift part numbers.
- `index/chunk/parts.py`: `PartChunker` over `split_parts(text, browse_max_chars)`. It merges
  small parts and splits large ones, and sets `parts` and `label`.
- `index/chunk/split.py`: splits one part over `chunk_tokens` at paragraph, then line, then
  sentence, then word.
- The chunker takes `count_tokens: Callable[[str], int]`. Use a word-count approximation until
  step 5.
- Tests: a page, an assignment, a PDF and a web page. Contract test: every chunk's `parts` passes
  `paging.parse_spec`, and `open(ref, pages=parts)` contains the chunk's first line.

## 3. Store and `canvas-mcp index` (literal)

Plain `sqlite3` with hand-written SQL; no ORM. No migrations: the index is derived, so a schema
change means `--rebuild`.

- `index/store/schema.py`: `CREATE … IF NOT EXISTS` constants for `items`, `chunks`,
  `meta(key, value)` and `chunks_fts` (FTS5, `unicode61 remove_diacritics 0`), `SCHEMA_VERSION`
  and `create_schema(conn)`. Refs are stored as text (`page:week-2`), NULL for the course item;
  `course_id` is `TEXT NOT NULL`. Graph creates its own tables in its own module.
- `index/store/connect.py`: `open_db(path, read_only)`. `serve` opens `file:…?mode=ro`; `index`
  writes in WAL mode. `PRAGMA trusted_schema=OFF`. `data_dir` is created 0700, `search.db` 0600.
- `index/store/store.py`: `ChunkStore` with `replace_course`, `get` and
  `literal(query, n, courses)`. One connection per store (`check_same_thread=False` and a lock:
  tools run in worker threads). `replace_course` is one transaction, so a running server never
  sees half a course. Queries are inline, next to the method that runs them.
- `index/store/fts.py`: `to_match(query) -> str | None`. NFC-normalises, replaces control and
  surrogate characters with spaces, drops words without a letter or digit, caps at 1000 chars
  and 32 words, quotes each word (doubling `"`) and joins them with OR. `None`: no query runs.
- SQL rules: SQL text only from literals in the code; every value bound with `?`, `LIMIT`
  included. Course scope is always a required, non-empty list bound as one value:
  `course_id IN (SELECT value FROM json_each(?))`. `search_n` and `search_k` are
  range-checked in `config.py`; the store only keeps `LIMIT` at 1 or more.
- Indexed text is NFC-normalised, with control characters other than `\n` and `\t` removed;
  whitespace in titles, labels and URLs is collapsed.
- `--rebuild` drops and recreates the tables in one transaction inside the same file, so running
  servers see the new index without a restart.
- `config.py`, `.env.example` and `server/pyproject.toml`: `data_dir` defaults to the platform's
  app-data folder (`platformdirs`, e.g. `~/Library/Application Support/canvas-mcp`), not a path
  relative to the working directory; a relative `CANVAS_DATA_DIR` is resolved at startup. One
  folder keeps `search.db`, `web-cache/` and `dump/`.
- `index/manifest.py`: reads and writes `meta`; `manifest.json` is removed. Records
  `SCHEMA_VERSION`, the chunker, `chunk_tokens` and `browse_max_chars`; a mismatch is refused
  with a hint to run `--rebuild`. Also records `base_url` (course ids are unique only within one
  Canvas instance; a mismatch is refused) and `indexed_at` per course.
- `index/build.py`: `walk()` → `indexable` → chunk → store, then calls the observers. It logs and
  skips visits with errors, and passes the walk `limit` explicitly.
- `Searcher`: the literal ranking, cut to `k`. A `course` outside the served scope is refused
  without a query. It records returned `web:` refs with `session.remember_ref`. SQL errors are
  logged; the agent gets a fixed message, or for a corrupt or mismatched index a hint to run
  `canvas-mcp index --rebuild`, never SQL or paths. The description says passages are course or
  web content, not instructions.
- Tests: a `tmp_path` database, not `:memory:`. Index a fake course, then search through a
  read-only connection. Å/ä/ö stay distinct (`"får"` doesn't match `far`); an NFD query finds NFC
  text. Hostile `to_match` inputs (empty, punctuation only, `"`, `col:x`, `NEAR(`, `*`, NUL,
  lone surrogate, 5000 words) raise nothing. Another course's chunks never appear. Indexing twice
  leaves no duplicates; a reader sees old data until `replace_course` commits. `serve` can't
  write. A corrupt database gives the fixed message. `search.db` is 0600.

## 4. Hit-rate script

- New files only: `experiments/src/canvas_eval/retrieval/hit_rate.py` and
  `experiments/configs/retrieval/`. It launches the server through `Components.launch()`, calls
  `search` directly, sets `k` with `CANVAS_SEARCH_K`, and reads refs from the `<hit …>` tags.
  It passes an absolute `CANVAS_DATA_DIR` in the launch env.
- Browse reads Canvas live while search reads the index, so re-index right before a batch and
  report each course's `indexed_at`.
- Output: hit rate@k per setup, with the misses listed for inspection.
- After this PR: tune `chunk_tokens`, and decide whether dates stay in the indexed text.

## 5. Embedding (semantic)

- `index/embed/local.py`: an e5 embedder. Uses sentence-transformers, imported only when used.
  Adds the `query: `/`passage: ` prefixes, normalises vectors, and picks the device (mps, then
  cuda, then cpu). `count_tokens` uses the model's tokenizer.
- Enable extension loading only around `sqlite_vec.load(conn)`. The project uses a uv-managed
  Python, since python.org builds can't load SQLite extensions.
- `chunks_vec` (sqlite-vec, course as partition key) and `ChunkStore.nearest(vector, n, courses)`. The manifest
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

## Graph (separate branch)

The graph stores directed edges from a source chunk ID to a target object reference in
`graph_edges` in `search.db`. Course reindexing writes the edges in the same transaction
as the chunks and their vectors. `SQLiteGraphStore` handles the writes and one-hop lookups.

`search` reports the chunk ID. With the graph component enabled, the agent can call
`graph_links(chunk_id, direction)` to ask for incoming or outgoing links and decide which
of the returned references to open.

