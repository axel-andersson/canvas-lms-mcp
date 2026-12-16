# Handover 0001 — search-tool-contract — 2026-12-16

## Project Context

`canvas-lms-mcp` is a student NLP project (Chalmers). It has two parts:

- **`server/`**: an MCP server, `canvas-mcp`, for one Canvas LMS course. It is Python 3.12 with `uv`, the `mcp` 2.3 SDK (`MCPServer`) and Pydantic.
  - Browse tools (`course_overview`, `list_items`, `open`) work.
  - A `search` tool is being built in steps.
- **`experiments/`**: compares tool setups. These are browse alone, search alone, and both together (`browse-hybrid`), with search in literal, semantic and graph variants. The models are Claude Haiku and a small open model (Qwen3.5-9B on vLLM).
  - Experiments talk to the server **only over MCP**. An import-linter contract enforces this.

Run tests from `server/` with `uv run pytest -q`. From the repo root, run `uv run ruff check .`, `uv run ruff format --check server/` and `uv run lint-imports`.

The user's working rules (also in auto-memory):
- Never commit, stage or push. The user does all git writes.
- Keep files to about 300 lines.
- No backward-compatibility shims.
- Order functions top-down: public function first, each helper right below its caller.
- Use clear names, not abbreviations.
- Keep docs minimal.
- **Workflow the user asked for:** the user gives feedback, and Claude hands each piece to a background agent (no worktrees, since nothing may be committed). Claude then checks the agent's diff, tests and lint itself before reporting.

## Session Summary

The goal was step 1 of `docs/design/search-plan.md`, "Tool contract and skeleton". It covers what the agent sees (tool name, schema, description, output format) and the skeleton (config, CLI hook, file layout, deleting old stubs).

The plan was first reviewed from several angles, and the decisions below were made with the user. Step 1 was then built. After that, the user's readability feedback was handled by an agent: `hits.py`, `__main__.py`, the output format doc, and top-down function order.

The user committed everything, and it merged to `main` as PR #6 (`d3768c2`). The user is now on a new branch, `feat/text-indexing`, for step 2.

## What Was Completed

**Decisions, now recorded in `docs/design/search-plan.md` and `docs/design/search.md`:**
- **Schema:** `search(query: str, course: str | None = None)`, as in `docs/design/multi-course.md`. The `courses` tool is deferred; for now agents learn course ids only from hits or their prompt.
- **Output format:** an XML-tagged text block, `<results>` / `<hit rank ref course pages label>` / `<title>` / `<url>` / `<passage>`. Optional fields are left out when absent.
  - Research found no standard for search-result formats. Anthropic recommends XML-tagged documents. The user chose full XML over Markdown metadata with a tagged passage.
  - Format spec and parsing regex: `server/src/canvas_mcp/tools/search/OUTPUT_FORMAT.md`.
- **Text only:** the tool uses `structured_output=False`. Claude Code reportedly shows the model `structuredContent` instead of the text when both are present (anthropics/claude-code#9962, reported by a research agent and not verified first-hand). The SDK adds `{"result": text}` structured content to every tool that returns `str`, unless told not to.
- **Same description in every setup:** the description never mentions `open`, because search-only setups have no `open`. It states `k` and says another query gets other results.
- **Hooks dropped from step 1:** `make_observers` / `make_decorators` were removed from the plan. Graph adds its own hooks when it starts, with call sites in `build.py` (step 3) and `Searcher`.
- **No interfaces in advance:** each step writes its interfaces (`Chunker`, the store) when it first uses them.

**Code, now on main:**
- `tools/search/__init__.py`: registers `search` with `description(k)`, and logs a warning when there is no index.
- `tools/search/hits.py`: `render_hits(query, hits)`.
  - If a passage contains `<results`, `<hit`, `<passage` or `<context` (or their closing tags), the `<` is escaped.
- `tools/search/searcher.py`: `Searcher`.
  - With no `search.db`, it returns `NO_INDEX`, which tells the user to run `canvas-mcp index`.
  - With an index it raises `NotImplementedError`; the ranking comes in step 3.
- `index/models.py`: `Chunk` (`ref: Ref | None`, where `None` is the course item, shown as `ref="course"`), `Hit(chunk, score)`, and `Edge`.
- `index/store/__init__.py`: `db_path(data_dir)` → `search.db`.
- `index/cli.py`: `add_parser` and `run`. It is a stub that prints "not built yet" and exits 1. `__main__.py` is split into `_build_parser`, `_serve`, `_check` and `_dump`.
- `config.py`:
  - `chunker="parts"`, `embed_model="intfloat/multilingual-e5-small"`, `chunk_tokens=400`, `search_k=5`, `search_n=50`.
  - `vector_store` is removed.
- **Deleted:** `index/{pipeline,links}.py`, `index/sources/`, `index/store/{base,memory}.py`, `index/chunk/{base,fixed}.py` and `index/SCAFFOLD.md`. `index/README.md` was added.
- `tests/test_search.py`:
  - The contract is identical across all 24 switch combinations that have search, browse included.
  - Fixed example-string tests for the format, plus forged-tag, no-index and every-module-imports tests.

There are 149 tests. The user then cleaned up the code themselves, so re-read files before relying on the details above.

## Current State

- `main` has step 1 (PR #6 merged).
- The current branch is `feat/text-indexing`, with a clean tree and no commits beyond `main` as of writing.
- Nothing is half-finished.

## DO NOW

Nothing blocking — proceed to Next Steps.

## Next Steps

1. **Step 2 of `search-plan.md` (indexed text and chunking) on `feat/text-indexing`.** The user likes this order: review the step from several angles, present a plan, settle decisions with the user, then build.
   - **Scope:**
     - `index/text.py`: `indexable(parsed)` skips `module:` items. `index_text(parsed)` is `for_embedding` with the ref and URL removed from the info line and the "Files on this page" list dropped. This is done as post-processing so that `parse/` doesn't change.
     - `index/chunk/parts.py`: `PartChunker` over `split_parts(text, browse_max_chars)`, merging small parts and splitting large ones, and setting `parts` and `label`.
     - `index/chunk/split.py`: splits at paragraph, then line, then sentence, then word.
     - The chunker takes `count_tokens: Callable[[str], int]`, a word-count approximation until step 5.
     - Tests on a page, an assignment, a PDF and a web page. Contract test: every chunk's `parts` passes `tools/browse/paging.parse_spec`, and `open(ref, pages=parts)` contains the chunk's first line.
   - **Rules:** change only `index/` and `tools/search/`. Leave `walk.py`, `parse/`, `tools/__init__.py`, `tools/session.py`, `tests/fakes.py` and `index/graph/` alone. New fakes go in `tests/index_fakes.py`.
   - **Things to check during the review:**
     - `Chunk.url` has no source yet. `web_url` from `docs/design/source-links.md` isn't built, and `Parsed` has no `url` field.
     - The word-count approximation undercounts real tokens. That matters most for Swedish text, and it means `chunk_tokens` tuned in step 4 may change once step 5 counts real tokens.
     - How `open` cuts a page longer than `browse_max_chars`, versus how chunks cover it.
2. **Can run alongside step 2:**
   - Step 1 of multi-course (account client and a `canvas-mcp courses` command), which touches no step-2 files.
   - Text-only output for the browse tools: add `structured_output=False` to `tools/browse/__init__.py`, plus a test. A separate session was suggested to the user; it may or may not have been started.
3. **Graph comes after step 3:** its hooks now attach to `build.py`.

## Known Issues / Blockers

- **`ruff format --check .` from the repo root fails on 3 files**, all predating this session. Ruff 0.17 also formats Python code blocks inside Markdown files.
  - `docs/design/search.md` (aligned comments in its `Chunk` block).
  - `docs/design/source-links.md`.
  - `experiments/tests/test_components.py`.

  `ruff format --check server/` passes. This hasn't been raised with the user as a task.
- **One line is 103 characters**, over the 100 limit: the `--{component}` help f-string in `__main__.py`. Ruff doesn't enforce E501. It was reported to the user and not acted on; it may be gone after their cleanup.
- **Browse tools still send `structuredContent`** (see Next Steps 2).
- **`server/src/canvas_mcp/WALK.md` still references the deleted `index/SCAFFOLD.md`.** The plan leaves `WALK.md` for step 7.
- **`canvas-mcp index` from the repo root fails on missing settings,** because `.env` lives in `server/`. Run CLI checks from `server/`.

## Key Project Files

### Must Read
- `docs/design/search-plan.md` — the step plan being followed, with rules for every PR.
- `docs/design/search.md` — the search design: chunks, store, retrieval, tool output.
- `server/src/canvas_mcp/tools/search/OUTPUT_FORMAT.md` — the hit format and parsing regex.
- `server/src/canvas_mcp/index/README.md` — the layout of `index/` and which step builds each file.

### Read If Relevant
- `docs/design/multi-course.md` — the `course` parameter and per-course indexing; its steps follow search step 1.
- `docs/design/source-links.md` — refs versus URLs, and the agent guidance about URLs.
- `server/src/canvas_mcp/parse/sections.py` — `split_parts`, the unit chunks follow.
- `server/src/canvas_mcp/parse/render.py` — `for_embedding`.
- `server/src/canvas_mcp/tools/browse/paging.py` — `parse_spec`, and how `open` pages long items.
- `server/src/canvas_mcp/walk.py` and `WALK.md` — the walk that `canvas-mcp index` will consume.
- `server/tests/test_search.py` — the contract tests.

## Files Touched This Session
- `docs/design/search-plan.md` — step 1 rewritten (`course` parameter, XML format, no hooks); Graph section updated.
- `docs/design/search.md` — "Tool output" section (XML format), and the non-goal on filters now allows `course`.
- `server/src/canvas_mcp/tools/search/{__init__,hits,searcher}.py` — the tool contract, format and stub.
- `server/src/canvas_mcp/tools/search/OUTPUT_FORMAT.md` — new.
- `server/src/canvas_mcp/index/{__init__,models,cli}.py`, `index/chunk/__init__.py`, `index/store/__init__.py`, `index/README.md` — the skeleton.
- `server/src/canvas_mcp/index/` — the old stubs listed above, deleted.
- `server/src/canvas_mcp/{config,__main__}.py` — new settings; the index CLI hook; `__main__` split.
- `server/README.md`, `server/SCAFFOLD.md` — the troubleshooting entry and the `index/` line.
- `server/tests/test_search.py` — new.
