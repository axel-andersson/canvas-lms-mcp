"""Data passed between indexing steps."""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel


class Origin(StrEnum):
    CANVAS_PAGE = "canvas_page"
    CANVAS_ASSIGNMENT = "canvas_assignment"
    CANVAS_FILE = "canvas_file"
    EXTERNAL_WEB = "external_web"


class RawItem(BaseModel):
    """Unparsed content as fetched by a Source."""

    item_id: str  # stable id, e.g. "page:week-5" or "web:https://..."
    origin: Origin
    url: str
    mime: str
    content: bytes
    title: str | None = None
    fetched_at: datetime
    updated_at: datetime | None = None
    depth: int = 0  # link hops from Canvas (0 = in Canvas)


class Link(BaseModel):
    href: str
    text: str | None = None


class Section(BaseModel):
    heading: str | None = None
    text: str
    page: int | None = None  # PDF/slide page number, for citing


class Document(BaseModel):
    """Extracted, format-independent content."""

    item_id: str
    origin: Origin
    url: str
    title: str
    sections: list[Section]
    links: list[Link] = []
    fetched_at: datetime
    content_hash: str  # for skipping unchanged items on re-index


class Chunk(BaseModel):
    chunk_id: str
    item_id: str
    text: str
    heading: str | None = None
    page: int | None = None


class SearchHit(BaseModel):
    chunk: Chunk
    score: float


class Edge(BaseModel):
    source: str  # item_id
    target: str  # item_id
    anchor_text: str | None = None
