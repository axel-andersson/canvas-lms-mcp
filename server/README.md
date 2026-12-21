# canvas-mcp

An MCP server that lets an AI agent read one Canvas LMS course as a student: its syllabus,
pages, assignments, announcements, files (PDF, PPTX, text) and the external pages the
course links to.

> The setup examples below start in browse-only mode. Search and `graph_links` require
> a course index and their server components to be enabled.

## 1. Setup

Requires [uv](https://docs.astral.sh/uv/) and Python 3.12.

```bash
cd canvas-lms-mcp
uv sync --all-packages
cp server/.env.example server/.env
```

Fill in `server/.env`:

| Variable | Value |
|---|---|
| `CANVAS_BASE_URL` | Your Canvas, e.g. `https://canvas.chalmers.se` |
| `CANVAS_TOKEN` | A personal access token: Canvas → Account → Settings → **New access token** |
| `CANVAS_COURSE_ID` | The number in the course URL: `…/courses/41332` → `41332` |

The token acts as you. Keep `.env` out of git; it is already in `.gitignore`.

Check that the server can reach the course:

```bash
cd server
uv run canvas-mcp check          # calls each Canvas endpoint and reports what works
```

## 2. Use it from Claude Code

Add the server once, with the absolute path to `server/`. `--directory` makes uv run the
server there, so it finds `server/.env`:

```bash
claude mcp add canvas --scope user -- \
  uv run --directory /path/to/canvas-lms-mcp/server \
  canvas-mcp serve --no-literal --no-semantic --no-graph
```

- `--scope user` makes it available in every project. Use `--scope local` (the default)
  for the current project only, or `--scope project` to write a shared `.mcp.json`.
- Start a **new** Claude Code session afterwards: servers are loaded at start-up.
- Check it: `claude mcp list` in a terminal, or `/mcp` inside a session. The server
  should be connected, with three tools.

**Another course**: pass the course id as an environment variable. It overrides `.env`:

```bash
claude mcp add canvas-crypto --scope user -e CANVAS_COURSE_ID=41536 -- \
  uv run --directory /path/to/canvas-lms-mcp/server \
  canvas-mcp serve --no-literal --no-semantic --no-graph
```

**By hand, as a `.mcp.json`** in a project's root (what `--scope project` writes):

```json
{
  "mcpServers": {
    "canvas": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/canvas-lms-mcp/server",
               "canvas-mcp", "serve", "--no-literal", "--no-semantic", "--no-graph"]
    }
  }
}
```

Remove it again with `claude mcp remove canvas --scope user`.

## 3. The tools

| Tool | What it returns |
|---|---|
| `course_overview()` | Course info, syllabus and front page, and which course lists exist (with counts). Start here. |
| `list_items(kind)` | One list: `modules`, `pages`, `assignments` (by due date), `announcements` (newest first) or `files`. Each line has a ref. |
| `open(ref, pages=None)` | One item as Markdown, ending with a **Links** section of refs to open next. |

**Refs** name items: `page:week-2`, `assignment:123`, `announcement:45`, `file:678`,
`module:9`, `web:https://…`, and `course` for the syllabus. `open` also takes Canvas URLs
and external URLs found in the course.

**Long items** (most lecture PDFs) come back as an outline (page or slide numbers with the
first words of each) plus the first pages. Read more with `pages`: `"5-8"`, `"12"`,
`"1,4"`. Each call returns at most about 12,000 characters (`CANVAS_BROWSE_MAX_CHARS`).

**External pages** open only after the agent was shown a link to them, for example by
opening the course page that links to them. A URL it guesses is refused with a message
saying so. Some sites are never fetched (video sites, Google Drive/Colab, timetables),
and robots.txt is honoured.

Everything is fetched live from Canvas on each call. Nothing is cached except external
pages (`server/.canvas-mcp/web-cache/`).

### Things to try

- "Use the canvas tools: when is the next assignment due, and what does it ask for?"
- "What did the latest announcements say about the in-class tests?"
- "Summarise the lecture slides on transformers. Which textbook chapter goes with them?"
- "How is the final grade computed in this course?"

Canvas hides some lists from students in some courses (for example Pages or Files). The
tools then say "not available" and the agent has to find those items through modules,
the syllabus or links in other items.

## 4. Components

The server is built from four components, each switched on or off with `--name` /
`--no-name` or `CANVAS_<NAME>=true|false`. All are on by default.

| Component | What it does | Tools | Needs index |
|---|---|---|---|
| `browse` | One item at a time, fresh from Canvas on every call, with its forward links. | `course_overview`, `list_items`, `open` | no |
| `literal` | Search pre-indexed chunks by exact words (BM25). | `search` | yes |
| `semantic` | Search pre-indexed chunks by meaning (embeddings). | `search` | yes |
| `graph` | Look up incoming or outgoing links for a search hit. | `graph_links` | yes |

- `search` exists when `literal` or `semantic` is on. With both on, the two rankings are
  fused (hybrid). `graph` needs at least one of them.
- `search` has the same name, schema and description whatever the switches.
- `graph_links(chunk_id, direction)` takes the `chunk_id` from a search hit. With
  `direction="outgoing"` it lists the objects linked from that chunk. With
  `direction="incoming"` it lists passages linking to the hit's source object.
  The agent can pass a returned `ref` and any `pages` to `open` when `browse` is enabled.
- `canvas-mcp index` always builds everything (chunks, literal index, embeddings, graph),
  so every combination searches exactly the same chunks.
- Search chunks follow the same pages, slides and sections that `open(ref, pages=...)`
  reads (`parse/sections.py`), so a hit on "Page 12" can be read with `pages="12"`.

**External pages** open only when something the agent was shown links to them (a course
item, or for an external page, the PDF/PPTX files it links to on the same host). Search
hits and graph link results count as shown. This keeps the agent inside what the course makes reachable.

## 5. Other commands

Run from `server/`:

```bash
uv run canvas-mcp dump [--limit N] [--no-web]   # walk the whole course, write Markdown to .canvas-mcp/dump/<course>/formatted/
uv run canvas-mcp check [--dump]                # test each endpoint; --dump writes raw JSON
uv run canvas-mcp index --course ID             # build the course index
```

`dump` shows exactly what the agent would read for every item; it is the quickest way to
check the parsing of a course.

## Troubleshooting

- **The server fails to connect in Claude Code.** Run the command from `claude mcp add` in
  a terminal. It should wait silently for input (stop it with Ctrl-C). An error there is
  the real one; a common cause is a wrong `--directory`, so `.env` is not found.
- **401 / authentication errors**: the token is wrong or expired. Make a new one.
- **"not available" for a list**: Canvas hides it from students in this course; see above.
- **`search` or `graph_links` says the index has not been built**: run
  `canvas-mcp index --course ID` for the configured course.
