# Handover 0002 — browse-toolset — 2026-12-03

## Project Context

`canvas-lms-mcp` is an NLP course project (Chalmers, MPCAS), set up as a uv workspace:

- **`server/` (`canvas-mcp`)**: the product. An MCP server that lets an LLM agent navigate one Canvas course as a student. Python 3.12, httpx, pydantic, `mcp`, pymupdf, python-pptx, trafilatura.
- **`experiments/` (`canvas-eval`)**: the agent loop, datasets and judge. It never imports the server; import-linter enforces this. It launches `canvas-mcp serve --tools ...` as a subprocess and talks to it over MCP.

**Conditions** are files in `experiments/configs/conditions/`, and each one is just a choice of server flags:

| Condition | Server flags |
|---|---|
| `baseline` | no server |
| `api` | `--tools browse` |
| `rag` | `browse,search` |
| `graphrag` | `browse,search,graph` |
| `rag-only` | search only (planned) |

Because `browse` is in every condition except `baseline`, it is the foundation of all of them.

**Conventions the user cares about:**

- **File size:** about 300 lines per file at most, split by responsibility.
- **Clean server:** `server/` has no eval or agent concerns. There is no course snapshot; everything uses the live Canvas API.
- **Ask before deciding:** confirm design decisions with the user before building. They like being asked and give short answers. `AskUserQuestion` with a recommended option works well.
- **Fetching and parsing are separate.** Fetchers (`canvas/`, `web/`) return models with content as fetched. `parse/` turns those into a `Parsed`: Markdown text, metadata, and links.
- **Scope:** grades, submissions and rosters are out. Authors of announcements and pages are fine.
- **Verifiers:** Canvas file URLs contain a `verifier` that grants access without auth. Never log them, output them, or show them to the LLM.
- **Lint and tests**, run from the repo root:
  - `uv run ruff format server && uv run ruff check server`
  - `uv run --package canvas-mcp pytest -q -o faulthandler_timeout=10 server/tests`
  - `uv run lint-imports` (the server/experiments independence contract)
- **Sync with `uv sync --all-packages`.** `uv sync --package canvas-mcp` uninstalls ruff and pytest.
- **Run the CLI from `server/`**, where `.env` lives (`CANVAS_BASE_URL`, `CANVAS_TOKEN`, `CANVAS_COURSE_ID`). The test courses are 41332 (ML for NLP) and 41536 (Cryptography); switch with `CANVAS_COURSE_ID=... uv run canvas-mcp dump`.

## Session Summary

Over the last two sessions the whole content pipeline was built. **The next task is the browse toolset**: MCP tools that expose this pipeline to the agent, so the `api` condition runs end to end.

The pipeline:
1. **Canvas access:** typed endpoints, plus a `CourseAPI` that identifies items by `Ref` (`page:slug`, `file:123`).
2. **Parsing:** every item becomes Markdown with metadata and links.
3. **File ingestion** (this session): PDF, PPTX and plain-text files.
4. **External pages** (this session): `web:<url>` refs, fetched politely, with files on those pages followed one level.
5. **Course walk:** walks everything reachable from the course.

All of it is committed and merged (PR #2, commit `9083b1f`). The work area is the new branch `feat/browse-toolset`.

## What Was Completed

- **`canvas/`:** Canvas REST access.
  - `CanvasCourse` implements the `CourseAPI` protocol.
  - `get_item(course, ref)` returns any course item.
  - `read_file(id)` downloads file bytes, keeping the verifier internal.
  - `NotAvailable` / `NotFound` errors.
  - Course lists that Canvas hides from students raise `NotAvailable`. Single items can still be fetched.
- **`parse/`:** `parse(item, ctx)`, one parser per model, dispatched on type.
  - `for_agent(parsed)` returns Markdown plus a `## Links` section.
  - `for_embedding(parsed)` reduces links to their anchor text.
- **`parse/files/`:** per-type extractors (`pdf.py`, `pptx.py`, `text.py`).
  - `extractor_for(name, content_type)` picks the extractor.
  - `skip_reason(file, max_bytes)` decides what not to download.
  - `parse_file(file, data, ctx)` and `with_contents(base, extract, data, ctx)` add the extracted text.
  - Output is split into `## Page N` / `## Slide N: title` sections; metadata gets `pages` / `slides` counts.
  - PDFs: lone bullets are joined to their text, running headers and footers in the page margins are dropped, and dehyphenation is off.
- **`web/`:** `WebFetcher(max_bytes, cache_dir, denied)`.
  - It is a separate, anonymous httpx client, so the Canvas token is never sent to outside hosts.
  - It applies the denylist (`web/policy.py`: YouTube, Colab and Drive, maps, TimeEdit, …), honours robots.txt, and waits 1 s between requests to the same host.
  - It enforces the size limit while streaming, treats a redirect to a login page as not available, and keeps a disk cache in `.canvas-mcp/web-cache/`.
- **`parse/web.py`:** `parse_web(resource, ctx)`.
  - HTML text comes from trafilatura.
  - File links trafilatura drops are listed in `## Files on this page`, with generic anchors labelled from context, e.g. "Words and Tokens (pptx)".
  - PDF and PPTX files on the web use the same extractors as course files.
- **`content.open_item(course, ref, ctx, max_file_bytes, web=None)`:** opens any ref as a `Parsed`.
  - Course files are downloaded only when `skip_reason` allows it; otherwise a note says why.
  - `web:` refs go to the `WebFetcher`.
  - **This is the function browse `open()` should call.**
- **`walk.py`:** visits course items first, then external ones.
  - External: every URL a course item links to (one hop).
  - From an external HTML page: only PDF/PPTX links on the same host, at most `MAX_FILES_PER_PAGE = 100`.
  - Nothing is followed from external files.
- **CLI:**
  - `canvas-mcp dump [--limit N] [--no-web]` writes `server/.canvas-mcp/dump/<course>/formatted/`.
  - `canvas-mcp check [--dump]` writes raw JSON.
- **Settings:**
  - `CANVAS_MAX_FILE_MB` (default 20).
  - `CANVAS_WEB_ENABLED` (default true).
  - `CANVAS_WEB_DENIED_DOMAINS` (empty means the built-in list).
- **Verified on the real NLP course:**
  - 118 external items were read: 63 from SLP3 (`web.stanford.edu/~jurafsky/slp3/` plus its chapter and slide files), 15 Chalmers lecture PDFs, and papers and articles.
  - 12 were refused, each with its reason: 403/login, robots.txt, unreachable, or too large.
- **Tests:** 57 passing (`test_files.py`, `test_web.py` and others). All of them use `httpx.MockTransport` or `tests/fakes.py:FakeCourse`; nothing hits the network.

## Current State

Clean and committed. The branch is `feat/browse-toolset` with no changes yet. Nothing is half-finished.

- **`server/src/canvas_mcp/tools/browse.py`** is the old scaffold.
  - It has `list_modules` and `get_page`, both returning raw `model_dump()` dicts.
  - It calls `CourseAPI` directly, so it bypasses `parse/`, `content.open_item` and the web fetcher.
  - It is to be replaced.
- **`tools/search.py` and `tools/graph.py`** are stubs. Leave them alone.
- **`app.py`** builds `MCPServer("canvas")` and passes `course=` and `settings=` to every toolset's `register(mcp, **deps)`. It doesn't create a `WebFetcher` yet. `__main__.py`'s `dump` command shows how to build one.

## DO NOW

Nothing is broken. Start the browse toolset, and **confirm its design with the user before building**. Proposed design to put to them:

1. **`open(ref, pages=None)`**
   - Calls `content.open_item` and returns `for_agent(parsed)`.
   - Accepts a ref (`page:…`, `file:…`, `web:https://…`) or a plain URL. A plain URL is converted to `web:` with `web.normalize`; a Canvas URL can go through `parse/links.resolve`.
   - `pages="3-5"` returns only those `## Page N` / `## Slide N` sections. PDFs can be 30–70 pages; SLP3 chapters and Lecture8.pdf are examples.
   - Decide with the user whether a large item without `pages` gets the whole text, or an outline (headings and page count) plus the first part. **Ask.**
2. **List tools** for each entry point the walk uses: modules (with items), pages, assignments (with due dates), announcements, files.
   - Each returns a compact Markdown list with refs the agent can pass to `open`.
   - A list Canvas hides returns a clear "not available — use modules or links" message, not an error.
   - One tool with a `kind` parameter or five tools? **Ask.** Fewer tools are easier for the agent to choose between.
3. **Possibly a `course_overview()` tool**: course info, syllabus and front page, plus which lists are available. This mirrors the walk's entry points and gives the agent a starting point.
4. **Wiring:** `app.py` creates the `WebFetcher` (same settings as `dump`, cache in `data_dir/web-cache`) and passes it, with a `ParseContext`, to the toolsets.
   - `ParseContext` needs `course_id` and `time_zone` from `course.get_course()`. Fetch the course once, lazily.

## Next Steps

1. **Build and test browse.** Test with `FakeCourse` and a mock web transport, as in `test_web.py`. Then check by hand: run `canvas-mcp serve --tools browse` and call the tools, for example with the MCP inspector or the experiments agent. Keep `tools/browse.py` under about 300 lines; put formatting helpers in a separate module if needed.
2. **Clean up the dump folder** (small; offered to the user, not yet approved). `canvas-mcp dump` never clears `formatted/`, so files from older runs stay. Right now about 216 GitHub pages from a stopped run (before the follow rule was fixed) sit in `dump/41332/formatted/web/`. Proposal: empty `formatted/` before writing. Ask before deleting.
3. **Run the `api` condition end to end** through `experiments/` once browse works. That is the first real result.
4. **Then the index** (`canvas-mcp index`):
   - Walk the course once and chunk `for_embedding(parsed)` along its `## Page`/`## Slide` sections, keeping ref and metadata on each chunk.
   - Then embed, and build `search`.
   - `index/sources/`, `index/links.py` and `index/models.py` (`RawItem`/`Document`) predate the walk/parse design and should be replaced by consuming `Parsed` from `walk()`.
5. **Graph (agreed in discussion, not built):**
   - Nodes are items. Each edge records where the link sits in its source: chunk id and section, anchor text, and the surrounding sentence or table row. That is possible because links stay inline in the text as `[text](ref)`.
   - `index/models.py:Edge` is just `(source, target, anchor_text)`; extend it when the index is built.
   - Keep URL fragments (`#page=5`) as a target section. `web.normalize` drops them now.
   - The user said **"not now"**: build it with the index, not before.
6. **A direct-fetch tool (any URL) is deliberately not planned.** It would make the conditions incomparable. If the user wants it, it becomes a separate opt-in toolset (`--tools web`). Returning images to multimodal models from `open` (about 60 diagram PNGs in the Cryptography course) is a possible later flag.

## Known Issues / Blockers

- **Leftover dump files:** see Next Steps 2.
- **Inconsistent external fetching:**
  - Wikipedia was refused as "disallowed by robots.txt" during the run, though it allows our user agent now. Its robots.txt request probably got a 401/403 at the time, which by convention means "disallow all". Rerunning should fix it.
  - `nlp.stanford.edu` (`glove.pdf`) and `dirichlet.net` were unreachable.
- **PDF link labels can be wrong.** The label is the text under the link's box on the page. In "Practical LLM lecture.pdf" an arxiv link got the label of a neighbouring GitHub URL.
- **LaTeX lecture notes PDFs** come out fragmented: table-of-contents lines split, dot leaders kept, maths in pieces. A fix: rebuild lines from text positions on the same baseline (PyMuPDF `get_text("dict")`). Deferred.
- **Not supported:** `.ipynb` notebooks (3 in the Cryptography course) and `pa5.def` are skipped as "unsupported type". Notebooks would be easy to add via their JSON cells. Deferred.
- **Discussion links:** links to `discussion_topics/:id` show as "discussion, not available". Some may be announcements that could be opened as `announcement:<id>`. Unresolved.
- **pymupdf warnings:** pytest shows harmless SWIG `DeprecationWarning`s from pymupdf.

## Key Project Files

### Must Read
- `server/SCAFFOLD.md` — map of the server packages.
- `server/src/canvas_mcp/WALK.md` — how a course is discovered: entry points, hidden lists, links. Browse's list tools should mirror these entry points.
- `server/src/canvas_mcp/content.py` — `open_item`, which `open()` wraps.
- `server/src/canvas_mcp/tools/browse.py`, `tools/__init__.py`, `app.py` — the scaffold to replace and how toolsets are registered.
- `server/src/canvas_mcp/parse/render.py` and `parse/models.py` — `for_agent`, `Parsed`, `Link`, `ParseContext`.
- `server/src/canvas_mcp/canvas/base.py` — the `CourseAPI` protocol, `get_item`, `NotAvailable` / `NotFound`.

### Read If Relevant
- `server/src/canvas_mcp/walk.py` — entry-point seeding and follow rules, plus a `ParseContext` example.
- `server/src/canvas_mcp/__main__.py` — the `dump` command shows how to build a `WebFetcher` from settings.
- `server/src/canvas_mcp/web/` and `parse/web.py` — web fetching and parsing, and `normalize` for turning URLs into refs.
- `server/src/canvas_mcp/parse/files/__init__.py` — file extraction; section labels for `pages=`.
- `server/src/canvas_mcp/parse/links.py` — `resolve(href, text, ctx)`, which turns Canvas URLs into refs. Useful if `open` accepts Canvas URLs.
- `server/src/canvas_mcp/canvas/models.py` — `Ref`, `Kind` (now includes `web`), and the domain models.
- `server/tests/fakes.py`, `tests/test_web.py`, `tests/test_walk.py` — test patterns.
- `experiments/configs/conditions/*.yaml`, `experiments/src/canvas_eval/conditions.py` — how conditions launch the server.
- `server/.canvas-mcp/dump/41332/formatted/` — real parsed output to judge tool output against (local, gitignored).

## Files Touched This Session
- `server/src/canvas_mcp/parse/files/` (new) — `models.py`, `pdf.py`, `pptx.py`, `text.py` and the `__init__.py` registry. The old `index/extract/` was deleted.
- `server/src/canvas_mcp/web/` (new) — `fetch.py`, `policy.py`, `cache.py`.
- `server/src/canvas_mcp/parse/web.py` (new) — HTML and file parsing for web resources.
- `server/src/canvas_mcp/content.py` (new) — `open_item`.
- `server/src/canvas_mcp/walk.py` — file contents, external follow rules, two queues.
- `server/src/canvas_mcp/export.py` — dump paths for `web:` refs (hash suffix).
- `server/src/canvas_mcp/canvas/models.py`, `canvas/base.py` — `Kind.WEB`; `get_item` rejects web refs.
- `server/src/canvas_mcp/parse/documents.py` — `_size` renamed to `human_size`.
- `server/src/canvas_mcp/config.py`, `__main__.py`, `.env.example` — file-size and web settings, `dump --no-web`.
- `server/pyproject.toml`, `uv.lock` — pymupdf, python-pptx and trafilatura are now core dependencies.
- `server/SCAFFOLD.md`, `WALK.md`, `index/SCAFFOLD.md` — docs updated.
- `server/tests/test_files.py`, `test_web.py` (new); `test_auth.py` updated for the web settings.
