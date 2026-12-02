"""Course data models returned by CourseAPI. Independent of Canvas JSON shapes."""

from datetime import datetime

from pydantic import BaseModel


class Module(BaseModel):
    id: str
    name: str
    position: int
    item_ids: list[str] = []


class Page(BaseModel):
    id: str  # Canvas page url slug
    title: str
    body_html: str | None = None  # None in listings, filled by get_page
    updated_at: datetime | None = None
    url: str


class Assignment(BaseModel):
    id: str
    name: str
    description_html: str | None = None
    due_at: datetime | None = None
    points_possible: float | None = None
    url: str


class File(BaseModel):
    id: str
    display_name: str
    content_type: str
    size: int
    updated_at: datetime | None = None
    url: str  # authenticated download URL
