# Design: search

Status: implemented. Design started on 2026-12-15.

## Problem

Browse reads one item per call; `search` finds passages across the course in one. The report
compares them alone and together ([target-result-shape.md](../target-result-shape.md)).

## Goals

1. One `search(query)` tool. Server flags choose literal (BM25), semantic (dense) or both; the
   agent sees the same name, schema and description in every setup.
2. Hits are usable without browse (the `hybrid` setup): they carry the full chunk text and enough
   to cite it.
3. Content in any language.
4. Several courses in one index, with `course_id` on every chunk and edge.
5. The agent can inspect incoming or outgoing links for a hit and choose which objects to open.

## Non-goals

- **Filters** in the tool schema (kind, date, module). The optional `course` parameter narrows
  the scope ([multi-course.md](multi-course.md#the-course-parameter)).
- **LLM-written chunk context.** It costs a call per chunk and adds a variable to the experiment.

## Pipeline

```
walk() -> chunker -> chunks -> embedder -> vectors
                       |
                       +-> link_targets -> graph edges

replace_course() writes chunks, vectors and graph edges to search.db.
```

`canvas-mcp index` consumes the same `walk()` as `canvas-mcp dump`, not the dump files, which
are a rendered view. The walk already downloads and parses files and fetches external pages one
hop away.

## Chunks

An item is first split into parts by `split_parts`, with browse's budget (`browse_max_chars`), so
part numbers match what `open` shows: pages and slides for files, numbered sections otherwise.
Chunks stay within one item. The chunker merges small parts and splits large ones to fit the
configured `chunk_tokens` budget, measured with the embedder's tokenizer. Each chunk records
the parts it covers.

```python
class Chunk(BaseModel):
    chunk_id: str            # "{course_id}:{ref}:{n}"
    course_id: str
    ref: Ref | None          # None for the course syllabus
    title: str
    url: str | None          # for the user, see source-links.md
    parts: str | None        # "3-5": the spec open(ref, pages=...) accepts
    label: str | None        # "Slides 3-5", "Grading"
    text: str
    link_targets: tuple[str, ...] = Field(default=(), exclude=True)
```

A web page linked from two courses is stored once per course, under each `course_id`.

The searchable text includes the item's title, kind, dates and body. Link labels stay in the
text, and link destinations go into `link_targets` during the build. The chunker records each
link's position in the cleaned text so the destination follows the passage that contains it.
The build turns inline links that the course walk can follow into graph edges. The course
syllabus is searchable. The chunker omits modules and the generated "Files on this page" listing.

## Store

One SQLite file per data directory, `search.db`.

| Table | Holds |
|---|---|
| `meta` | The index manifest and per-course indexing times |
| `items` | `course_id`, `ref` and `content_hash` of the item's indexed text |
| `chunks` | Searchable text and source metadata for each chunk |
| `chunks_fts` | FTS5 over chunk text, for BM25 |
| `chunks_vec` | Chunk embeddings searched by cosine distance with sqlite-vec |
| `graph_edges` | `course_id`, `source_chunk_id`, `target_ref` and optional `anchor_text` |

`link_targets` is build-time metadata. The graph table stores each directed edge from a
source chunk to a target object, such as a Canvas page or PDF. The primary key is
`(course_id, source_chunk_id, target_ref)`. An index on `(course_id, target_ref)` supports
incoming lookups. `SQLiteGraphStore` handles these lookups and writes the edges in the
same transaction as the course's chunks and vectors. The manifest checks the settings used
to build the search index, including the embedder and chunker.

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
`<passage>`. Optional fields (`pages`, `label`, `<url>`) are left out when absent. Use the
hit's `chunk_id` with the separate `graph_links` tool to look up its links.

```
<results query="gradient descent step size" count="2">
<hit rank="1" ref="file:4986898" course="41332" chunk_id="41332:file:4986898:0" pages="3-5" label="Slides 3-5">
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
- Search hits and graph link results register returned `web:` refs with the session for `open`.

## Graph tool

With the graph component enabled, the agent can call `graph_links(chunk_id, direction)`
on a search hit. `outgoing` lists objects linked from that exact chunk. `incoming` lists
passages that link to the object containing the hit. For example, an outgoing lookup on
`42:page:lab:0` can return `file:678`, and an incoming lookup on a hit in `file:678` can
return the passage on `page:lab` that links to it. The tool returns a JSON list of `ref` and
optional `pages` values. With browse enabled, the agent chooses which results to pass to `open`.

## `canvas-mcp index`

`canvas-mcp index --course ID` walks one course, recomputes its embeddings and replaces its
items, chunks, vectors and edges. `--rebuild` recreates the index tables for all courses in
the same database file. It also resolves a manifest mismatch. The walk logs and skips items
that fail to open.

## Evaluation

Hit rate@k measures the share of questions where a `source_refs` item appears among the top
`k` chunks. See the [search plan](search-plan.md) for the deferred standalone hit-rate script.
For agent runs with browse, compare `browse-hybrid` and `browse-hybrid-graph` on the same
questions to measure the effect of making link lookups available.

## Open questions

- Embedder size: `multilingual-e5-small` or `-base` (both 512 tokens).
- Defaults for `k` and `n`, and the token cost of `k` full chunks per call.
- Do dates belong in the indexed text? They help "deadline" queries in BM25 but are noise for
  vectors.
