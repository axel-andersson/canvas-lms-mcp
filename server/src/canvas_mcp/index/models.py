"""Data passed between indexing and search."""

from pydantic import BaseModel, Field

from canvas_mcp.canvas.models import Ref


class Chunk(BaseModel):
    """A passage of one item. Chunks never span items."""

    chunk_id: str  # "{course_id}:{ref}:{n}"
    course_id: str
    ref: Ref | None  # None for the course item (syllabus), opened as "course"
    title: str
    url: str | None  # for the user, see docs/design/source-links.md
    parts: str | None  # "3-5": the spec open(ref, pages=...) accepts; None if one part
    label: str | None  # "Slides 3-5", "Grading"
    text: str
    # Build-time metadata. Edges are stored separately from the searchable chunk.
    link_targets: tuple[str, ...] = Field(default=(), exclude=True)


class Hit(BaseModel):
    chunk: Chunk
    score: float


class Edge(BaseModel):
    source: str  # source chunk id
    target: str  # target item ref
    anchor_text: str | None = None
