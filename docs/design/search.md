# Design: search

Status: draft, not implemented. Date: 2026-12-15.

## Problem

Browse reads one item per call; `search` finds passages across the course in one. The report
compares them alone and together ([target-result-shape.md](../target-result-shape.md)).

## Goals

1. One `search(query)` tool. Server flags choose literal (BM25), semantic (dense) or both; the
   agent sees the same name, schema and description in every setup.
2. Hits are usable without browse (the `hybrid` setup): they carry the full chunk text and enough
   to cite it.
3. Content in any language.
4. Several courses in one index (`course_id` on every chunk).

## Non-goals

- **Filters** in the tool schema (kind, date, module). The optional `course` parameter narrows
  the scope ([multi-course.md](multi-course.md#the-course-parameter)).
- **LLM-written chunk context.** It costs a call per chunk and adds a variable to the experiment.
- **Graph context.** A stretch goal with its own design. This design keeps graph information out
  of the index ([Chunks](#chunks)).

## Pipeline

```
walk() ──Visit──▶ chunker ──Chunk──▶ embedder ──▶ store (items, chunks, full-text index, vectors)
```

`canvas-mcp index` consumes the same `walk()` as `canvas-mcp dump`, not the dump files, which
are a rendered view. The walk already downloads and parses files and fetches external pages one
hop away.

## Chunks

An item is first split into parts by `split_parts`, with browse's budget (`browse_max_chars`), so
part numbers match what `open` shows: pages and slides for files, numbered sections otherwise.
Chunks are then built within one item, merging small parts and splitting large ones to fit the
embedder (512 tokens). Each chunk records the parts it covers.

```python
class Chunk(BaseModel):
    chunk_id: str            # "{course_id}:{ref}:{n}"
    course_id: str
    ref: Ref
    title: str
    url: str | None          # for the user, see source-links.md
    parts: str | None        # "3-5": the spec open(ref, pages=...) accepts
    label: str | None        # "Slides 3-5", "Grading"
    text: str
```

A web page linked from two courses is stored once per course, under each `course_id`.

The indexed text holds only what belongs to the item itself: title, kind, dates, part label and
body. It is `for_embedding` with the ref and URL removed from the info line. Module membership,
course structure and anything learned from links are graph information and stay out, so graph
context can be measured on its own. Concretely, `module:` items and the "Files on this page"
listing of web pages are not indexed; the course item (syllabus) is.

## Store

One SQLite file per data directory:

| Table | Holds |
|---|---|
| `items` | `course_id`, `ref`, `content_hash` of the item's indexed text |
| `chunks` | the `Chunk` fields |
| `chunks_fts` | FTS5 over chunk text, for BM25 |
| `chunks_vec` | sqlite-vec vectors, searched by brute force |

SQLite gives upsert and delete by item, filtering by course, and one file to ship. We fuse the
two rankings ourselves rather than use a library's hybrid search, so the method can be stated
exactly in the report. The existing manifest records the embedder and chunker; the server refuses
an index built with different settings.

## Retrieval

- **Literal:** FTS5 `bm25()` with the `unicode61` tokenizer, `remove_diacritics 0` (å, ä, ö stay
  distinct: "får" is not "far"), no stemming, since stemming is per language.
- **Semantic:** a local `multilingual-e5` model, so the server needs no extra API key. Queries get
  the `"query: "` prefix, chunks `"passage: "`. It also matches across languages, e.g. an English
  question to Swedish slides.
- **Both:** reciprocal rank fusion (constant 60) over the top `n` of each ranking; the tool
  returns the first `k`. `k` is a server setting, not a tool parameter, so every setup and model
  gets the same retrieval budget.

## Tool output

`search(query: str, course: str | None = None)`. One text block of XML-tagged hits, following
Anthropic's multi-document pattern: server fields in attributes, the chunk text verbatim inside
`<passage>`. Optional fields (`pages`, `label`, `<url>`) are left out when absent; graph context
would be a `<context>` element inside `<hit>`.

```
<results query="gradient descent step size" count="2">
<hit rank="1" ref="file:4986898" course="41332" pages="3-5" label="Slides 3-5">
<title>Lecture 4: Optimization</title>
<url>https://canvas…/courses/41332/files/4986898</url>
<passage>
## Gradient descent
…
</passage>
</hit>
…
</results>
```

- Scripts read hits with a regex over `<hit …>` lines; an XML parser would fail on the raw
  Markdown in passages. `<` is escaped where a passage contains `<hit`, `</hit>`, `<passage` or
  `</passage>`.
- The tool returns text only (`structured_output=False`): Claude Code shows the model
  `structuredContent` instead of the text when both are present.
- The description states `k`, that another query gets other results, and that `<url>` is a link
  for the user, not to fetch ([source-links.md](source-links.md#agent-guidance)). It does not
  mention `open`, which is absent in search-only setups.
- Returned `web:` refs are added to the Session, so `open` accepts them in `browse-hybrid`.

## `canvas-mcp index`

Walks one course and replaces its items and chunks. v1 always re-embeds; later, only items whose
`content_hash` changed. `--rebuild` discards the whole file, which is also the fix for a manifest
mismatch. Items that fail to open are logged and skipped, as in the dump.

## Evaluation

Hit rate@k: the share of questions where a `source_refs` item is among the refs of the top `k`
chunks, for literal, semantic and both, without an agent. Built first, to check retrieval before
spending agent runs and to tune chunk size, `n` and `k`. Lives in `experiments/` and calls the
server over MCP.

## Cleanup

Replace everything in `index/` except `manifest.py` and `embed/`; leave `graph/` stubbed for the
stretch goal. Update `config.chunker`, `index/SCAFFOLD.md`, and WALK.md's "What is followed" and
"Not done yet" sections, which predate file downloads and web fetching.

## Open questions

- Embedder size: `multilingual-e5-small` or `-base` (both 512 tokens).
- Defaults for `k` and `n`, and the token cost of `k` full chunks per call.
- Do dates belong in the indexed text? They help "deadline" queries in BM25 but are noise for
  vectors.
