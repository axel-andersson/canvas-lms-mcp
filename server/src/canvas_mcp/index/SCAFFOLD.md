# index/

> **Out of date.** This is the original scaffold. Content is now found by `walk.py` and
> formatted by `parse/` (see `../WALK.md`). The index should consume `Parsed` items from
> the walk, so `sources/` and `links.py` below are likely to be replaced. `extract/` is
> gone: file contents are extracted by `parse/files/` (PDF, PPTX, text).
> The chunk, embed, store and graph parts still apply.

```
Sources ──RawItem──▶ Extractors ──Document──▶ Chunker ──Chunk──▶ Embedder ──▶ VectorStore
                         │
                         └── Link ──▶ LinkResolver ──▶ GraphStore
                                          └──▶ new URLs for the web source
```

| Folder | Interface | Job |
|---|---|---|
| `sources/` | `Source.iter_items()` | Fetch raw content (Canvas API, external web). |
| `extract/` | `Extractor.extract(RawItem)` | Raw content → `Document` (text, sections, links). Chosen by MIME type. |
| `chunk/` | `Chunker.chunk(Document)` | `Document` → `Chunk`s. |
| `embed/` | `Embedder.embed_documents(texts)`, `embed_query(text)` | Text → vectors. Separate methods because many models encode queries and documents differently. |
| `store/` | `VectorStore` | Store and query chunk vectors. |
| `graph/` | `GraphStore` | Store and traverse links between items. |

- `models.py`: data passed between steps. Every `Document` records its origin and fetch time.
- `manifest.py`: records which embedder (id, dim) and chunker built the index. The pipeline
  writes it; the search/graph tools check it on load and refuse a mismatched index.
- `links.py`: classifies a link as Canvas item / external URL / ignored.
- `pipeline.py`: wiring only. Format-specific logic belongs in an extractor or source.

New format or source = one new class + one line in that folder's `__init__.py`.
