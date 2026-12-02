# Design: source links for the user

Status: draft, not implemented. Date: 2026-12-02.

## Problem

The agent answers questions such as "What is the deadline for next week's assignment?". A good answer
points the student to the original material:

> It's on Sunday at 23:59. You can find more details here: https://canvas.chalmers.se/courses/41332/assignments/456

Today the agent sees refs (`assignment:456`). It can open them through the server, but it cannot
show them to a person. A human-facing URL exists for most items, but it sits in
`Parsed.metadata["url"]`, which is not guaranteed to reach the agent. Links inside a body carry only
the ref, so the agent can't give a link to something it has not opened.

## Goals

1. Every item, search hit and link the server returns carries enough detail to cite it: a
   human-facing URL, a title and, for files, a page or slide.
2. The agent can always tell the two kinds of address apart. **Refs are for navigating with the
   server's tools. URLs are only for showing to the user.**
3. No URL ever grants access without the user's own login, so no verifiers.

## Non-goals

- **Citation policy.** Whether and how the agent cites is the client's choice: its system prompt,
  its UI, its judge. The server provides the details on every result and never requires their use.
- **Fetching URLs.** The server never fetches a human-facing URL on the agent's behalf, and the
  agent should not either. See [Agent guidance](#agent-guidance).
- **Deep links into PDFs.** `#page=N` is left for later (see [Open questions](#open-questions)).

## Two kinds of address

| | Ref | URL |
|---|---|---|
| Example | `assignment:456` | `https://canvas…/courses/41332/assignments/456` |
| For | the agent, to call `open`/browse tools | the user, to click |
| Auth | the server's token | the user's own Canvas login, in their browser |
| The agent may fetch it | yes, through the server | **no**: the fetch would likely fail on auth, and it bypasses the server |

## URL rules

One pure function, with no network, next to `resolve` in `parse/links.py`:

```python
def web_url(ref: Ref, ctx: ParseContext) -> str | None:
    """The page a person opens in their browser for this ref. Never a download/verifier URL."""
```

| Kind | URL | Notes |
|---|---|---|
| `page:<slug>` | `{base}/courses/{course}/pages/{slug}` | slug URL-quoted; for `page_id:<n>` refs prefer Canvas `html_url` |
| `assignment:<id>` | `{base}/courses/{course}/assignments/{id}` | |
| `announcement:<id>` | `{base}/courses/{course}/discussion_topics/{id}` | Canvas announcements are discussion topics |
| `file:<id>` | `{base}/courses/{course}/files/{id}` | the file's preview page, never `/download?verifier=…` |
| `module:<id>` | `{base}/courses/{course}/modules#module_{id}` | |
| course (`ref=None`) | `{base}/courses/{course}` | |
| `web:<url>` | the URL itself, or `final_url` after redirects | public pages, which the user can open without login |

**Precedence:** when the fetched model has a Canvas `html_url` (pages, assignments, announcements),
use that, because Canvas is the authority. Use `web_url(ref)` for everything else, and for links found
inside bodies, where no model has been fetched.

**Links that are unserved but visible** (quizzes, discussions, other courses, syllabus) already keep
a cleaned `url` on `Link`. They stay as they are, so the user can still be pointed to them.

## Data model changes

### `parse/models.py`

```python
class Link(BaseModel):
    text: str
    ref: Ref | None = None   # open with the server's tools
    url: str | None = None   # CHANGED: now always the human URL when known, ref or not
    title: str | None = None
    note: str | None = None

    @property
    def external(self) -> bool:   # replaces "url and not ref" checks in render.py
        return self.ref is None

class Parsed(BaseModel):
    ref: Ref | None
    title: str
    url: str | None          # NEW: first-class, filled for every kind
    text: str
    metadata: dict[str, Scalar]   # "url" removed from here, since it now lives on Parsed
    links: list[Link] = []
    sections: list[Section] = []  # from the file-ingestion discussion: page/slide and heading path
```

`Link.url` changes meaning, from "a URL because there is no ref" to "the human URL". `Link.target`
keeps preferring the ref, so the agent still navigates by ref. Check every reader of `Link.url`:
`render.links_section` decides "(external)" from it today.

### Index (`index/models.py`, when built)

```python
class Chunk(BaseModel):
    chunk_id: str
    ref: Ref
    url: str | None   # from Parsed.url
    title: str
    heading: str | None
    page: int | None  # file page/slide: "page 14" is what the user is told to look at
    text: str
    metadata: dict[str, Scalar]
```

A search hit returns `ref`, `url`, `title`, `page` and the snippet, so a hit can be cited without
an `open`.

## How the agent sees it

**Item header.** Add the URL to the italic info line every parser already emits:

```
# Lab 3: Kernel methods

_Assignment · assignment:456 · due 2026-12-07 23:59 · 10 points_
_Link for the user: https://canvas…/courses/41332/assignments/456_
```

**Links section.** Show both addresses, labelled:

```
## Links

- assignment:456 · "Lab 3" · for the user: https://canvas…/assignments/456
- file:123 · "lecture7.pdf" · for the user: https://canvas…/files/123
- https://scikit-learn.org/… (external)
```

**Structured tool output** (JSON): `ref` and `url` as separate fields. The tool's description says
which one is for what.

**Embedding.** `for_embedding` drops the "Link for the user" line and all URLs, since they are noise
in vectors. BM25 indexes title and heading, not URLs.

## Agent guidance

Say it in three places, because clients may surface only some of them:

1. **Server `instructions`** (MCP initialize result), once:
   > Every result has a `ref` and, where one exists, a `url`. Use refs with this server's tools to
   > read course content. URLs are links for the user: you may show them in answers, but do not
   > fetch or browse them. They need the user's own Canvas login and will usually fail for you.
   > Everything they lead to is available here by ref.
2. **Tool descriptions** for `open`, `search` and the list tools: one sentence repeating that `url` is
   for the user and not for fetching.
3. **Output labels:** "Link for the user:" and "for the user:" in rendered text, as above. Don't use a
   bare `url:` key, which invites fetching.

The server does not enforce this. A client with its own web-fetch tool can still try a Canvas URL,
and it will hit a login page. The guidance keeps agents from wasting steps on that.

`web:` items are the exception that proves the rule: the agent opens them by ref (`web:https://…`),
which is served from the crawl. It never fetches the URL directly.

## Safety

- URLs come only from Canvas `html_url`, `web_url(ref)` or `resolve` (which strips the query from
  Canvas-host URLs). Download URLs from `CanvasCourse.read_file` never reach `Parsed`.
- Test: walk the fake course, render every item with `for_agent`, and assert that `verifier` and
  `/download` appear nowhere.

## Changes, in integration order

1. `parse/links.py`: `web_url(ref, ctx)`. `resolve` fills `Link.url` for refs it produces.
2. `parse/models.py`: `Parsed.url`, `Link.external`. Update `render.links_section`.
3. `parse/documents.py`, `parse/files`, `parse/web.py`: set `Parsed.url` (with `html_url`
   precedence), add the "Link for the user" line, and drop `url` from metadata.
4. `export.py`: write `url` in the dump's front matter from `Parsed.url`.
5. MCP server `instructions` and tool descriptions, when the browse and search tools are built.
6. `Chunk.url`/`page` and search hit fields, when the index is built.
7. Tests: `web_url` for each kind (including shard ids and page-slug quoting), `html_url` precedence,
   rendered labels, `for_embedding` without URLs, and the no-verifier walk.

## Open questions

- **PDF page deep links.** `…/files/123/download#page=14` opens at the page in most browsers, but it
  is a download URL, logged-in only, and Canvas's preview ignores `#page`. For now: the file page
  plus "page 14" as text.
- **`discussion_topics` links that are really announcements** (see handover 0001). If they become
  `announcement:` refs, `web_url` already maps them back to the same Canvas URL.
- **`page_id:<n>` refs** without a fetched `html_url`: is there a stable web URL by id, or do we
  leave `url` empty?
- **Module item URLs** (`/courses/X/modules/items/<id>`) keep the module context in Canvas's UI.
  Worth preferring when an item was reached through a module?
