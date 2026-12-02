# Handover 0001 — file-ingestion — 2026-12-02

## Project Context

`canvas-lms-mcp` is an NLP course project (Chalmers, MPCAS). It is a uv workspace with two packages:

- **`server/` (`canvas-mcp`)**: the product, an MCP server that lets an LLM agent navigate one Canvas LMS course as a student. Python 3.12, httpx, pydantic, pydantic-settings, `mcp`.
- **`experiments/` (`canvas-eval`)**: the agent loop, datasets and judge. It never imports the server. It launches `canvas-mcp serve --tools ...` as a subprocess and talks to it over MCP.

Experiment conditions are server flags: `baseline` (no server), `api` (browse), `rag` (browse + search), `graphrag` (browse + search + graph). A `rag-only` condition (search only) is planned. The RAG index will be built in advance by a crawler, and the agent fetches whole items on demand.

Conventions the user cares about:

- **File size:** about 300 lines maximum per file, split by responsibility.
- **Clean server:** `server/` must stay free of eval and agent concerns. There is no course snapshot; experiments use the live Canvas API.
- **Ask first:** confirm design decisions with the user before building. The user likes being asked, and gives short answers.
- **Fetching and parsing are separate steps.** Fetching returns structured models with HTML as fetched. Parsing turns those models into formatted text, metadata and links, so one fetched object can feed structured tasks and embedding.
- **Scope:** out are grades, submissions and rosters. Announcement authors and page editors are fine.
- **Verifiers:** Canvas file download URLs contain a `verifier` that grants access without auth. Never log them, put them in output, or show them to the LLM.
- **Lint and tests**, from the repo root:
  - `uv run ruff format server && uv run ruff check server`
  - `uv run --package canvas-mcp pytest -q -o faulthandler_timeout=10 server/tests`

  The faulthandler option matters: a pagination bug once hung the suite.
- **Running the CLI:** run `canvas-mcp` from `server/`, because that is where `.env` lives. It holds `CANVAS_BASE_URL`, `CANVAS_TOKEN` (a personal token) and `CANVAS_COURSE_ID`.

## Session Summary

This session built the whole Canvas access stack:
- pluggable auth
- typed endpoints with pydantic schemas
- a `CourseAPI` that returns domain models identified by `Ref` (`page:slug`, `file:123`, ...)
- a `parse/` package that formats each model type as Markdown with metadata and links
- a course walker
- two inspection commands: `canvas-mcp check [--dump]` (raw JSON) and `canvas-mcp dump` (formatted Markdown)

Everything was verified against two real courses. The goal for the next session is **file ingestion**: extracting text from PDF and PPTX files so file items have content, not just metadata.

## What Was Completed

- **`canvas/auth/`:** `httpx.Auth` strategies. `PersonalTokenAuth` works; `oauth.py` is a documented stub.
- **`canvas/endpoints/` and `canvas/schemas/`:** typed `GetEndpoint[T]` / `ListEndpoint[T]` with `fetch()` (raw JSON) and `parse()` (validated), covering courses, tabs, modules, pages, files, folders, assignments and announcements.
- **`canvas/http.py`:**
  - `CanvasUnavailable` for lists blocked by hidden tabs (a 403, or a 404 saying "disabled for this course").
  - Fixed an infinite pagination loop: httpx 0.28 wipes the URL's query when passed `params={}`.
- **`canvas/models.py`, `canvas/base.py`, `canvas/mapping.py`, `canvas/course.py`:**
  - Domain models and the `CourseAPI` protocol, plus `get_item(course, ref)`.
  - `NotAvailable` / `NotFound` errors.
  - `CanvasCourse.read_file(id) -> bytes` already works. It downloads through the redirect, and httpx drops the auth header on the cross-host hop.
- **`parse/`:**
  - `parse(item, ctx)` via `singledispatch`, with one parser per model.
  - `html_to_markdown` (BeautifulSoup rewrite, then markdownify) handles Canvas links into refs, images into file refs, and MathJax into `$...$`.
  - `for_agent()` adds a `## Links` section. `for_embedding()` reduces links to their anchor text.
- **`walk.py` and `export.py`:** walks the course from all entry points, following refs. `canvas-mcp dump` writes `server/.canvas-mcp/dump/<course_id>/formatted/` (gitignored).
- **Tests:** 44 tests, all passing, all using mocked Canvas through `httpx.MockTransport` or `tests/fakes.py:FakeCourse`.
- All of this is committed. The latest commit is `18df64a feat: formatted dump`.

## Current State

Clean and working, with nothing half-finished. Files are fetched and parsed as **metadata only**: `parse(File)` in `server/src/canvas_mcp/parse/documents.py` outputs a header (name, type, size, date) and no body.

The old extractor scaffold still exists under `server/src/canvas_mcp/index/extract/`: `pdf.py`, `pptx.py`, `html.py`, `web.py`, plus a registry in `__init__.py`.
- Every `extract()` there is `NotImplementedError`.
- They use the old `index/models.py` types (`RawItem` → `Document` with `Section`s), which predate the new `parse/` design.
- `index/links.py` (`LinkResolver`) is also an unimplemented stub, superseded for Canvas links by `parse/links.py`. The crawler may still need it for external-domain decisions.

Dependencies:
- `pymupdf`, `python-pptx` and `trafilatura` are in the **optional** `index` extra in `server/pyproject.toml` and are **not installed**.
- `beautifulsoup4` and `markdownify` were added as core dependencies this session.

File types in the ML course (41332, 29 files): 15 PDF, 7 Python scripts, 4 PPTX, 2 PNG, 2 shell scripts, 1 octet-stream. The Cryptography course (41536) has videos (`intro-video.mp4`, 31 MB) reachable through modules.

## DO NOW

1. **Ask the user the open decision before writing code:** should `pymupdf` and `python-pptx` become core dependencies, or stay optional?
   - Core is recommended: then the browse tools (the `api` condition) and the index (the `rag` conditions) read file contents the same way, which avoids a confound between conditions.
   - Optional means: when the libraries are missing, file items fall back to metadata plus a note.

## Next Steps

1. **Design the file parser to fit the existing split.**
   - Fetching stays in `CourseAPI.read_file(id) -> bytes`. Parsing is pure, with no network.
   - Suggested shape: `parse/files.py` with `extract(data: bytes, content_type: str) -> FileContent | None`, where FileContent holds Markdown text and sections with page or slide numbers.
   - `parse(File)` stays metadata-only, because parsing has no network. A separate function joins a `File` with its bytes, e.g. `parse_file(file, data, ctx) -> Parsed`, or a `FileWithContent` model.
   - The walker and dump (and later the browse tools) call `read_file` and then `parse_file`.
   - Agree the exact shape with the user. They care that parsers are per type and that metadata is separate from text.
2. **PDF (highest value, 15 files).** Use PyMuPDF.
   - Produce one section per page, with page numbers in the text (e.g. `## Page 3`) so citations and chunking can use them.
   - Keep links inside PDFs if cheap.
   - Lecture slides exported as PDF are common, so expect short pages.
3. **PPTX (4 files).** Use python-pptx: one section per slide, including slide titles, body text and speaker notes.
4. **Plain-text types:** `text/x-python-script`, `application/x-sh`, `text/*`. Decode as UTF-8 and wrap in a fenced code block. This is cheap and useful, since course code files are in the ML course.
5. **Skip, with metadata only:** images, video and audio (`File.media`), and unknown binaries. Video captions are possible later through the Canvas `media_objects/:id/media_tracks` API; that's a separate task.
6. **Guard against large files.** Set a size limit before download, so the 31 MB video and other large files aren't fetched. Check `File.size` first.
7. **Update the walker and dump** (`walk.py`, `export.py`) to fetch and extract file contents. Rerun `canvas-mcp dump` on both courses (switch `CANVAS_COURSE_ID` between 41332 and 41536) and read the output with the user.
8. **Decide the fate of `index/extract/` and `index/models.py`.**
   - Ideally the indexer consumes `Parsed` from `parse/` instead of its own `RawItem`/`Document` path, so the old extractor stubs can be deleted or moved.
   - Confirm with the user before deleting the scaffold.
9. **Tests.** Add small PDF and PPTX fixtures, generated in the test with PyMuPDF and python-pptx; don't commit binaries unless the user agrees. Test that `read_file` is not called for oversized or media files.

Later work, not part of this task:
- the browse toolset `open(ref)` plus list tools (`tools/browse.py` is still the old scaffold)
- the crawler and index build reusing `walk.py`
- the `rag-only` condition config

## Known Issues / Blockers

- The pymupdf / python-pptx dependency decision is open; see DO NOW.
- **Discussion links:** links to `discussion_topics/:id` are rendered as "discussion, not available". Announcements are discussion topics in Canvas, so some of these links (12 in the ML course) may be announcements we could open as `announcement:<id>`. Unresolved.
- **Weak link labels:** a link's label in the Links section is its anchor text, plus the title attribute when Canvas sets one (Canvas does for files). Generic labels like "here" remain, because parsing does no network lookups.
- **Video:** downloading the 31 MB video worked in `check`, but there is no size guard yet.
- **Old raw dumps:** raw dumps written before commit `18df64a` have broken JSON from a verifier-redaction bug. Rerun `canvas-mcp check --dump` to regenerate them.

## Key Project Files

### Must Read
- `server/SCAFFOLD.md` — map of the server packages and what each is for.
- `server/src/canvas_mcp/canvas/schemas/README.md` — schema and endpoint approach, and where the authoritative Canvas docs live.
- `server/src/canvas_mcp/parse/documents.py` — per-type parsers. The file parser goes next to these and should follow the same style (header line, metadata dict, links).
- `server/src/canvas_mcp/parse/models.py` — `Parsed`, `Link`, `ParseContext`.
- `server/src/canvas_mcp/canvas/course.py` — `read_file()`, and how the verifier URL is kept internal.
- `server/src/canvas_mcp/walk.py` and `server/src/canvas_mcp/export.py` — what will call file extraction.

### Read If Relevant
- `server/src/canvas_mcp/index/extract/` — old extractor stubs (pdf, pptx, html, web) and the MIME registry.
- `server/src/canvas_mcp/index/models.py` — old `RawItem`/`Document`/`Section`/`Chunk` types.
- `server/src/canvas_mcp/canvas/models.py` — `File` model (`size`, `content_type`, `media`, `locked`).
- `server/tests/fakes.py` — `FakeCourse`; its `files` dict holds `(File, bytes)` pairs.
- `server/tests/test_walk.py`, `server/tests/test_parse.py` — test patterns to copy.
- `server/pyproject.toml` — dependencies and the optional `index` extra.
- `server/.canvas-mcp/dump/41332/formatted/` — current formatted dump (local, gitignored).

## Files Touched This Session
- `server/src/canvas_mcp/canvas/auth/` (new) — token auth, OAuth stub, `make_auth`.
- `server/src/canvas_mcp/canvas/endpoints/` (new) — typed endpoints.
- `server/src/canvas_mcp/canvas/schemas/` (new) — Canvas JSON schemas and README.
- `server/src/canvas_mcp/canvas/http.py` — auth injection, `CanvasUnavailable`, pagination fix, injectable transport.
- `server/src/canvas_mcp/canvas/models.py`, `base.py`, `mapping.py` (new), `course.py`, `__init__.py` — domain models, `CourseAPI`, `CanvasCourse`.
- `server/src/canvas_mcp/canvas/check.py`, `dump.py` (new) — `canvas-mcp check [--dump]`.
- `server/src/canvas_mcp/parse/` (new) — models, links, html, documents, render.
- `server/src/canvas_mcp/walk.py`, `export.py` (new) — course walk and `canvas-mcp dump`.
- `server/src/canvas_mcp/config.py` — `auth` setting, comma-separated list settings, `env_ignore_empty`.
- `server/src/canvas_mcp/__main__.py` — `check` and `dump` commands.
- `server/pyproject.toml`, `uv.lock` — added beautifulsoup4 and markdownify.
- `server/.env.example`, `server/SCAFFOLD.md` — documentation.
- `server/tests/` — `test_auth`, `test_endpoints`, `test_check`, `test_course`, `test_parse`, `test_walk`, and `fakes.py`.
