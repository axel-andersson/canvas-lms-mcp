# Handover 0002 — chunking-and-store-design — 2026-12-17

## Project Context

`canvas-lms-mcp` is a student NLP project (Chalmers) with two parts:

- **`server/`**: an MCP server, `canvas-mcp`, for one Canvas LMS course.
  - Python 3.12 with `uv`, the `mcp` 2.3 SDK (`MCPServer`) and Pydantic.
  - Browse tools work: `course_overview`, `list_items`, `open`.
  - A `search` tool is being built in steps, following `docs/design/search-plan.md`.
- **`experiments/`**: compares tool setups with Claude Haiku and Qwen3.5-9B.
  - It talks to the server **only over MCP**. An import-linter contract enforces this.

**Checks:**
- From `server/`: `uv run pytest -q`.
- From the repo root: `uv run ruff check .`, `uv run ruff format --check server/` and `uv run lint-imports`.

**The user's working rules** (also in auto-memory):
- Never commit, stage or push. The user does all git writes.
- Keep files to about 300 lines.
- No backward-compatibility shims.
- Order functions top-down: public first, each helper right below its caller.
- Use clear names, not abbreviations.
- Keep docs minimal.
- **New this session:** flat, readable code with blank lines between logical blocks (after guard clauses, between setup and a loop, between loop cases that end in `continue`, before the final return). See memory `code-layout-blank-lines`.

**Workflow:**
- When the user gives feedback, Claude hands each piece to a background agent (no worktrees). Claude then checks the diff, tests and lint itself before reporting.
- For design questions, the user asks Claude to "have an agent think of different angles". Claude spawns an analysis-only agent, verifies its surprising claims, and then presents decisions.
- The user answers decisions with short numbered replies.

## Session Summary

The session did three things:
1. **Settled where the data lives.** It moves to the platform app-data folder (in plan step 3).
2. **Built step 2 of the search plan,** indexed text and chunking. The user committed it, including two readability rewrites done by agents.
3. **Designed the SQL layer and its safety rules for step 3,** with two analysis agents. The user agreed to every recommendation, and they are now written into step 3 of `docs/design/search-plan.md`.

Step 3 itself has not been started.

## What Was Completed

**Step 2, committed on `feat/text-indexing`:**
- `index/text.py`:
  - `indexable(parsed)` leaves out `module:` items.
  - `index_item(parsed, budget)` returns an `IndexedItem(header, parts, unit, part_count)`.
  - Parts are split from the **raw** text first, exactly as `open` does (`split_parts`), and only then cleaned. Cleaning first would shift part numbers.
  - Cleaning reduces links to their anchor text, removes the ref and URL from the info line, and drops "Files on this page".
  - Text before an item's first heading becomes an unlabelled part with the first part's number.
- `index/chunk/parts.py`: `PartChunker(budget_chars, max_tokens, count_tokens).chunk(parsed, course_id)`.
  - It merges neighbouring parts and splits oversized ones.
  - Every chunk starts with the item's header.
  - `parts` is None when the item has a single part.
  - Labels: "Pages 3–5", the part's own label, or section names joined by " · " (at most 3, then " …"). The user is fine with that.
- `index/chunk/split.py`: `split_text` splits at paragraph, then line, then sentence, then word, then by characters.
- `index/chunk/__init__.py`: the `Chunker` protocol, `make_chunker(settings, count_tokens)`, and `estimate_tokens` (1.5 tokens per word until step 5).
- `tests/index_fakes.py` (page, assignment, PDF, web page, course) and `tests/test_chunk.py`. There are 185 tests in total.
  - The contract test checks that every chunk's `parts` passes `parse_spec`, and that `paging.render(parsed, ref, parts, budget)` shows every line of the chunk.

**Step 3 design, uncommitted edit to `docs/design/search-plan.md`:**
- **No ORM and no migrations:**
  - Plain `sqlite3` with hand-written SQL; schema constants live in `schema.py`.
  - The index is derived, so a schema change means `--rebuild`. A `SCHEMA_VERSION` in `meta` catches stale files.
- **Safety rules:**
  - Values are always bound with `?`, and course scope is always `course_id IN (SELECT value FROM json_each(?))`.
  - `to_match`:
    - NFC-normalises, strips control and surrogate characters, and drops words with no letter;
    - caps the query at 1000 characters and 32 words, quotes each word and joins with OR;
    - returns `None` when nothing is left, and then no query runs.
  - `n` and `k` are clamped.
  - Indexed text is NFC-normalised and stripped of control characters.
- **Connections:**
  - `serve` opens read-only and the indexer writes in WAL mode.
  - `PRAGMA trusted_schema=OFF`.
  - `data_dir` is created 0700 and `search.db` is 0600.
  - One connection per store, with `check_same_thread=False` and a lock.
- **Rebuilds and errors:**
  - `--rebuild` drops and recreates the tables in one transaction **inside the same file**, so running servers keep working.
  - SQL errors are logged; the agent gets a fixed message or a rebuild hint.
  - The tool description gets a line saying passages are course or web content, not instructions.
- Step 5 now starts with a uv-managed Python (see Known Issues).

## Current State

- **Branch:** `feat/text-indexing`. The latest commit is `73c3916`.
- **Uncommitted:** only `docs/design/search-plan.md` (the step-3 and step-5 edits). Let the user commit it.
- All 185 tests pass, and `ruff check` and `lint-imports` are clean.
- **`ruff format --check server/` fails on 2 files: `parts.py:34` and `split.py:29`.** The user's editor wraps lines at about 88 characters, while the repo's ruff `line-length` is 100. The user wrapped those signatures by hand, so this is deliberate on their side.
  - Don't "fix" it silently. Ask whether to run `uv run ruff format server/`, or to set `line-length = 88` in `pyproject.toml`.

## DO NOW

Nothing blocking. Proceed to Next Steps.

## Next Steps

1. **Build step 3 of `search-plan.md`: the store and `canvas-mcp index` (literal).** The step-3 section is now the full spec, and every decision in it was agreed by the user. Questions still open, to ask before building:
   - **Course id for `canvas-mcp index`:**
     - Use `CANVAS_COURSE_ID` until multi-course lands, as `dump` does, or take `--course` now?
     - Multi-course (`docs/design/multi-course.md`) will remove `course_id` from `Settings`.
     - Store methods already take a `courses` list.
   - **Wiring:**
     - `build.py` needs `walk()` with a real `CourseAPI` and a `WebFetcher`.
     - Copy how `dump` builds them (`__main__.py` `_dump`, `canvas/check.py`).
     - Touching `__main__.py` or `index/cli.py` is allowed.
   - **Python fix timing:** switch to a uv-managed Python now, or wait for step 5? FTS5 works today, so step 3 doesn't need it.
2. **Then step 4, the hit-rate script** in `experiments/`. It passes an absolute `CANVAS_DATA_DIR` in the launch environment, re-indexes right before a batch, and reports `indexed_at`.
3. **Can run alongside:**
   - Step 1 of multi-course.
   - `structured_output=False` on the browse tools.

## Known Issues / Blockers

- **sqlite-vec can't load in the project's Python.**
  - `.venv` runs python.org 3.12.2 with SQLite 3.45.1, and that build has no `enable_load_extension`. This was verified this session.
  - uv-managed Python 3.12 loads sqlite-vec 0.1.9 fine, including a `vec0` table with a partition key.
  - Must be fixed before step 5: `[tool.uv] python-preference = "only-managed"` or `uv python pin`, then recreate `.venv`.
  - `apsw` is the fallback.
- **`ruff format --check server/` fails on 2 files.** See Current State.
- **`ruff format --check .` from the repo root also fails** on `docs/design/search.md`, `docs/design/source-links.md` and `experiments/tests/test_components.py`. These predate this session.
- **`WALK.md` still mentions the deleted `index/SCAFFOLD.md`.** Left for step 7.
- **Run CLI checks from `server/`:** `canvas-mcp` run from the repo root doesn't find `.env`. Step 3's `data_dir` change doesn't fix `.env` lookup.
- **`estimate_tokens` is an approximation** (1.5 tokens per word). Chunk size tuned in step 4 may shift when step 5 counts real tokens.
- **Analysis scripts:**
  - The agents' scripts (FTS5 hostile inputs, lock behaviour, sqlite-vec, OR-term timings) were in the session scratchpad. They may be gone.
  - Key numbers: an OR query over 50,000 chunks takes 23 ms with 32 terms, 1.3 s with 1,000 and 17.6 s with 5,000. Without NFC, an NFD "får" finds nothing in NFC text.

## Key Project Files

### Must Read
- `docs/design/search-plan.md`: the step plan. Step 3 is the spec for the next work, with all SQL and safety decisions.
- `docs/design/search.md`: the search design (chunks, store, retrieval, tool output).
- `server/src/canvas_mcp/index/README.md`: the layout of `index/` and which step builds each file.
- `server/src/canvas_mcp/index/chunk/parts.py` and `server/src/canvas_mcp/index/text.py`: what step 3 stores.
- `server/src/canvas_mcp/index/chunk/split.py`: the reference for the style the user wants.

### Read If Relevant
- `docs/design/multi-course.md`: the `course` parameter, per-course indexing, and server scope.
- `server/src/canvas_mcp/tools/search/{searcher,hits,__init__}.py` and `OUTPUT_FORMAT.md`: the `Searcher` stub and the hit format that step 3 fills in.
- `server/src/canvas_mcp/index/manifest.py`: the old `manifest.json` code that step 3 moves into `meta`.
- `server/src/canvas_mcp/walk.py` and `WALK.md`: what `build.py` consumes.
- `server/src/canvas_mcp/__main__.py` and `canvas/check.py`: how `dump` wires the Canvas client and fetcher.
- `server/src/canvas_mcp/tools/session.py`: `remember_ref` and `refuse_web`. The policy is re-checked at open time, so hit refs don't bypass it.
- `server/src/canvas_mcp/config.py`: settings, including `data_dir`, `chunk_tokens`, `search_k` and `search_n`.
- `server/tests/test_chunk.py` and `tests/index_fakes.py`: reusable fakes for step-3 tests.

## Files Touched This Session
- `docs/design/search-plan.md`:
  - data location (step 3) and the hit-rate env and `indexed_at` (step 4);
  - step 2 wording (`index_item`, split before cleaning);
  - step 3 rewritten with the SQL and safety decisions (uncommitted);
  - the step-5 Python prerequisite (uncommitted).
- `server/src/canvas_mcp/index/text.py`: new.
- `server/src/canvas_mcp/index/chunk/{__init__,parts,split}.py`: new. `parts.py` and `split.py` were rewritten for readability by agents.
- `server/tests/index_fakes.py`, `server/tests/test_chunk.py`: new.
- Memory: `code-layout-blank-lines.md` added, and indexed in `MEMORY.md`.

