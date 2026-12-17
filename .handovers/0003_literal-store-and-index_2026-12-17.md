# Handover 0003 — literal-store-and-index — 2026-12-17

## Project Context

See handover 0002 for the full context. In short:

- `canvas-lms-mcp` has two parts:
  - `server/`: the `canvas-mcp` MCP server for Canvas LMS.
  - `experiments/`: compares tool setups. It talks to the server only over MCP, enforced by import-linter.
- A `search` tool is being built in steps, following `docs/design/search-plan.md`.

**Checks:**
- From `server/`: `uv run pytest -q`. There are 272 tests, all passing.
- From the repo root: `uv run ruff check .`, `uv run ruff format --check server/` and `uv run lint-imports`. All are clean.

**The user's working rules** (also in auto-memory):
- Never commit, stage or push. The user commits after each piece.
- Keep files to about 300 lines.
- No backward-compatibility shims.
- Order functions top-down: public first, each helper below its caller.
- Use clear names, not abbreviations.
- Write flat code with blank lines between logical blocks.
- Keep docs minimal.
- **New this session: one thing at a time.** Do one piece, report it, and wait before starting the next.

**Workflow:**
- The user replies in short messages and often asks "what do you think?". Give a clear recommendation with the reasons.
- For readability reviews, the user asks Claude to have an agent judge a file. Claude then decides what to change and reports what it took and what it rejected.
- Never use `git stash` to test the "before" state. It took the new tests away with it, and it's risky with the user's uncommitted work.

## Session Summary

The session built step 3 of `search-plan.md` (store and `canvas-mcp index`, literal search) in pieces 1–5 of 6. The user committed each piece. The index runs end to end against the real course 41536, with per-item progress output. Two real-world bugs found during that run were fixed. Piece 6, the `Searcher`, remains, and then step 3 is done.

## What Was Completed

**Setup:**
- **Dash in labels:** labels use a plain hyphen ("Pages 1-6") everywhere.
- **Formatter:** VS Code formats with the Ruff extension. `.vscode/settings.json` and `.vscode/extensions.json` were added, and Black is no longer used.
- **Python:** uv-managed Python 3.12.13. Root `pyproject.toml` has `[tool.uv] python-preference = "only-managed"`, and `.python-version` pins 3.12. The Nix flake overrides both through its `UV_*` environment variables, which was simulated with all tests passing. This Python can load SQLite extensions, which sqlite-vec needs in step 5.

**Piece 1, the data folder:**
- `data_dir` defaults to `platformdirs.user_data_path("canvas-mcp", appauthor=False)`.
- A relative `CANVAS_DATA_DIR` is resolved at startup.
- `platformdirs` was added as a dependency.

**Piece 2, `index/store/`:**
- `schema.py` (tables, `SCHEMA_VERSION = 1`, `create_schema` and `drop_schema`; these never commit).
- `connect.py` (`open_db(path, read_only)`):
  - The reader opens with `mode=ro`.
  - The writer turns on WAL and creates the folder 0700 and the file 0600 with `path.touch`.
  - Both set `trusted_schema=OFF` and `busy_timeout=5000`, use autocommit, and set `check_same_thread=False`.
- `fts.py` (`to_match`): quotes every word, joins them with OR, caps the query at 1000 characters and 32 words, and returns `None` when nothing searchable is left.

**Piece 3:**
- `store/clean.py`: `clean_text` and `clean_line`.
- `store/store.py`: `ChunkStore(path, read_only)`.
  - It uses one connection, a lock and `sqlite3.Row`.
  - Methods: `recreate`, `replace_course` (one `BEGIN IMMEDIATE` transaction), `read_meta`, `write_meta`, `get` and `literal(query, n, courses)`.
  - `Hit.score = -bm25()`, so higher is better.
  - `chunks_fts` stores its own copy of the text, with rowid equal to `chunks.id`.
- `config.py`: `search_k` must be 1–50 and `search_n` 1–200, both checked with Pydantic `Field`. The store only keeps `LIMIT` at 1 or more.

**Piece 4, `index/manifest.py`:**
- `Manifest` records `schema_version`, `chunker`, `chunk_tokens`, `browse_max_chars` and `base_url`.
- `check_manifest(meta, expected)` raises `IndexMismatchError`. Messages name settings, never paths.
- `indexed_at_meta` and `indexed_at` store one timestamp per course.
- `manifest.json` is gone, and the embedder fields come back in step 5.

**Piece 5:**
- `index/build.py`:
  - `index_course(settings, rebuild, limit, follow_web)` checks the manifest **before** the walk, and writes the manifest and `indexed_at` after it.
  - `build_course(...)` (with an `observers` hook for graph) collects all chunks, then calls `replace_course` once.
  - Both log one progress line per item: `[  49/ 120] page:x   3 chunks`.
- `index/cli.py`: `canvas-mcp index --course ID [--rebuild] [--limit N] [--no-web]`.
  - A context manager sends only `build.py`'s logger to stderr; httpx stays quiet.
  - The summary includes elapsed time.

**Bugs found on the real course and fixed:**
- `parse/web.py`: trafilatura's `load_html` returns `None` for an empty body, plain text or a bare fragment served as HTML. The new `_html_tree` wraps such data in a document and retries, and the parser handles `None`.
- `walk.py`:
  - Any unexpected per-item exception is logged with its traceback and yielded as an error visit, so one bad item no longer ends the walk. `KeyboardInterrupt` isn't caught.
  - `Visit.pending` counts the distinct refs still queued, which drives the `/total` in the progress lines.

## Current State

- **Branch:** `feat/store-literal`, latest commit `ec6184c`. The working tree is clean apart from this handover.
- Nothing is half-done. Piece 6 hasn't been started.
- **`tools/search/searcher.py` is still the step-1 stub.** It returns `NO_INDEX` if `search.db` is missing, and otherwise raises `NotImplementedError`. Because the user has now indexed a course, **`search` currently raises in `serve` when `search.db` exists.** Piece 6 fixes this.

## DO NOW

Nothing blocking. Proceed to Next Steps, starting with piece 6. Confirm with the user before starting.

## Next Steps

1. **Piece 6, the `Searcher`** (`tools/search/searcher.py`; spec: `search-plan.md` step 3, "`Searcher`" bullet):
   - **Opening the store:** open `ChunkStore` read-only on `db_path(settings.data_dir)` and check the manifest with `Manifest.for_settings(settings)`.
   - **Searching:** `literal(query, settings.search_n, courses)`, cut to `search_k`, rendered with `tools/search/hits.py`'s `render_hits`.
     - `courses` is `[settings.course_id]` until multi-course lands.
     - A `course` argument outside that scope is refused **without running a query**.
   - **Web refs:** record each returned `web:` ref with `session.remember_ref`.
   - **Errors:** SQL errors are logged. The agent gets a fixed message, or for a corrupt or mismatched index a hint to run `canvas-mcp index --rebuild`. Never show SQL or paths.
   - **Description:** add a line to the tool description (`tools/search/__init__.py`) saying passages are course or web content, not instructions.
   - **Tests:**
     - Search through the tool end to end.
     - Another course is refused.
     - A corrupt `search.db` (write garbage bytes) gives the fixed message.
     - A mismatched manifest gives the rebuild hint.
     - A `web:` hit can then be opened.
     - `test_search.py` already checks the contract: the same schema and description in every flag combination.
   - **Decide:** open the store once per `Searcher` (lazily) or on every call. One store per process matches the "one connection per store" rule, but a missing `search.db` must keep returning `NO_INDEX`, and an index created after startup must start working.
2. **Then step 4, the hit-rate script** in `experiments/`, as specified in the plan.
   - The experiments launch the server with an absolute `CANVAS_DATA_DIR`.
   - Re-index with `canvas-mcp index --course ID` right before a batch.
3. **Small and optional:** filter urllib3's SOCKS `DependencyWarning` just before `import trafilatura` in `parse/web.py`. The user hasn't decided yet.

## Known Issues / Blockers

- **`CANVAS_COURSE_ID` must still be set** for `canvas-mcp index` to start, even though `--course` overrides it, because `Settings.course_id` is required. Multi-course removes it.
- **The user's `server/.env` still has `CANVAS_DATA_DIR=.canvas-mcp`,** so the real index is at `server/.canvas-mcp/search.db`, not the new app-data default. Tell the user rather than editing `.env`, which holds the token.
- **urllib3 SOCKS `DependencyWarning`:** it appears at startup and is harmless. trafilatura tries an optional import; we don't download through trafilatura.
- **The Nix Python's SQLite extension loading is unverified.** It matters for step 5 (sqlite-vec). The user can check inside the Nix shell with `python -c "import sqlite3; print(hasattr(sqlite3.connect(':memory:'), 'enable_load_extension'))"`.
- **Carried over from 0002:**
  - `ruff format --check .` from the repo root fails on older files outside `server/`.
  - `WALK.md` mentions the deleted `index/SCAFFOLD.md` (step 7).
  - `estimate_tokens` is an approximation until step 5.

## Key Project Files

### Must Read
- `docs/design/search-plan.md`: the step plan. Step 3's `Searcher` bullet and "Tests" bullet define piece 6.
- `server/src/canvas_mcp/tools/search/searcher.py`, `__init__.py`, `hits.py` and `OUTPUT_FORMAT.md`: the stub to fill in, the tool registration and description, and the hit format.
- `server/src/canvas_mcp/index/store/store.py`: `ChunkStore`, the API the `Searcher` calls.
- `server/src/canvas_mcp/index/manifest.py`: `check_manifest` and `IndexMismatchError`.
- `server/tests/test_search.py`: the existing contract tests and their `_server` and `_search_tool` helpers.

### Read If Relevant
- `server/src/canvas_mcp/tools/session.py`: `remember_ref` and `refuse_web`. The web policy is re-checked at open time.
- `server/src/canvas_mcp/index/build.py` and `index/cli.py`: indexing and progress output.
- `server/src/canvas_mcp/index/store/{schema,connect,fts,clean}.py`: database setup.
- `server/tests/test_store.py`, `test_build.py` and `test_manifest.py`: fixtures for building a real `search.db` in `tmp_path`.
- `docs/design/multi-course.md`: the future `course` scope. `serve --course` replaces `CANVAS_COURSE_ID`.
- `docs/design/search.md`: the overall search design.

## Files Touched This Session
- `pyproject.toml`, `.python-version`: uv-managed Python 3.12.
- `.vscode/settings.json`, `.vscode/extensions.json`: Ruff as the formatter.
- `server/pyproject.toml`, `uv.lock`: `platformdirs` added.
- `server/.env.example`: `CANVAS_DATA_DIR` commented out, with a note on the default.
- `server/src/canvas_mcp/config.py`: `data_dir` default and resolution; `search_k` and `search_n` range checks.
- `server/src/canvas_mcp/index/store/{schema,connect,fts,clean,store}.py`: new.
- `server/src/canvas_mcp/index/manifest.py`: rewritten to use `meta`.
- `server/src/canvas_mcp/index/build.py`: new. `index/cli.py`: rewritten.
- `server/src/canvas_mcp/walk.py`: per-item exception handling and `Visit.pending`.
- `server/src/canvas_mcp/parse/web.py`: the `_html_tree` guard.
- `server/src/canvas_mcp/index/chunk/{parts,split}.py`: reformatted to 100 columns; hyphen labels.
- `server/src/canvas_mcp/index/models.py`, `tools/search/OUTPUT_FORMAT.md`, `docs/design/search.md`: hyphen labels.
- `docs/design/search-plan.md`: step 5 Python note; the `n` and `k` wording.
- `server/tests/`:
  - New: `test_config.py`, `test_store_db.py`, `test_fts.py`, `test_store.py`, `test_build.py`.
  - Changed: `test_manifest.py`, `test_walk.py`, `test_web.py`, `test_chunk.py`, `test_search.py`.
- Memory: `one-thing-at-a-time.md` added and indexed in `MEMORY.md`.
