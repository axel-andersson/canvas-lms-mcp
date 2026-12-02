# Walking a course

How the server finds everything a student can reach in a course. Implemented in
`walk.py`. Used today by `canvas-mcp dump` (`export.py`); the index build will reuse it.

## Why a walk, not a list

Canvas has no single complete list of a course's content, and students can't use every
list:

- Lists whose course tab is hidden are blocked: `ListPages` returns "disabled for this
  course", and `ListFiles` returns a 403. Single items can still be fetched by id.
- Some courses have no modules at all. Content is reached through the front page, the
  syllabus or the lists instead.

So the walk starts from every entry point and follows links between items. Content that
is reachable only through a link in another item is still found.

## How it works

```
get_course() ──▶ ParseContext (base URL, course id, time zone)
     │
entry points ──▶ queue of Refs ──▶ get_item(ref) ──▶ parse(item) ──▶ Visit
                       ▲                                 │
                       └──────── parsed.links with a ref ┘
```

1. **Course.** The course is fetched and parsed first. Refs linked from its syllabus go
   to the front of the queue.
2. **Entry points**, each tried independently. Each one records `ok`, `none` (it worked
   but was empty) or `not available` (blocked for this user).
   - front page
   - modules (their refs)
   - pages
   - assignments
   - announcements
   - files
3. **Following refs.** Each ref is fetched with `get_item(course, ref)` and parsed with
   `parse(item, ctx)`. Every link that resolves to a ref joins the queue. The walk is
   breadth-first.
4. **Each ref is visited once.** The first route found is recorded as `found_via`: an
   entry point name, `syllabus`, or the ref that linked to it.
5. **Stopping.** The walk ends when the queue is empty or after `limit` items (default
   1000, `canvas-mcp dump --limit`).

The result is a list of entry points and a lazy iterator of `Visit(ref, found_via,
parsed | error)`. Items are fetched as the iterator is consumed.

## What is followed

| Ref kind | Fetched with |
|---|---|
| `page:<slug>` | `get_page` (slug, or `page_id:<n>`) |
| `assignment:<id>` | `get_assignment` |
| `announcement:<id>` | `get_announcement` |
| `file:<id>` | `get_file`: metadata only, nothing is downloaded |
| `module:<id>` | `get_module` |

These links are recorded in `Parsed.links` but **not followed**:

- External URLs.
- Canvas discussions and quizzes. Their links carry a `note`, e.g. "discussion, not
  available".
- Items in other courses. Files are the exception: they open across contexts.
- The syllabus page link (`/assignments/syllabus`). The syllabus is part of the course.

How links resolve to refs is defined in `parse/links.py`.

## Errors

- `NotAvailable` or `NotFound` while fetching an item becomes a `Visit` with `error` set,
  and the walk continues. The dump lists these under "Could not open". Examples are a
  link to a deleted page, or an item the student can't see.
- Errors from `get_course()` and `get_front_page()` are not caught.
- Authentication failures (`CanvasAuthError`) stop the walk.

## Cost

One request per item, plus one per entry point. Lists are paginated with 100 items per
page. Items found through a list are fetched again on their own: list responses can lack
bodies (pages), and fetching every ref the same way keeps the walk simple. A course of a
few hundred items takes a few hundred sequential requests. Canvas rarely throttles
sequential requests (see `file.throttling.html`).

## Not done yet

- **File contents.** Files are opened through `content.open_item`: PDF, PPTX and text
  files under `CANVAS_MAX_FILE_MB` are downloaded and extracted by `parse/files/`.
  Images, audio/video, notebooks (`.ipynb`) and unknown binaries stay metadata only.
- **External web pages.** `web_allowed_domains` and `web_max_depth` in `config.py` are
  meant to let the index follow external links one or more hops. Not implemented.
- **Index build.** `canvas-mcp index` should walk the course and chunk and embed
  `for_embedding(parsed)`, keeping `parsed.ref` and `parsed.metadata` on each chunk.
  The old `index/sources` path in `index/SCAFFOLD.md` predates `parse/` and should be
  replaced by this.
- **Discussion links.** Announcements are discussion topics in Canvas, so some
  "discussion, not available" links may be announcements that could be opened.
