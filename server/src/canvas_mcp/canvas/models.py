"""Course data models returned by CourseAPI. Independent of Canvas JSON shapes.

These are fetched data, not formatted text: HTML bodies are kept as fetched so the same
object can feed structured tasks (dates, points) and parsing for reading or embedding.
Every item is identified by a Ref, written `kind:id` (e.g. `page:week-2`, `file:4821`),
which is also what the browse tools accept and what parsed links point to.
"""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class Kind(StrEnum):
    PAGE = "page"  # id is the page slug, or page_id:<n>
    FILE = "file"
    ASSIGNMENT = "assignment"
    ANNOUNCEMENT = "announcement"
    MODULE = "module"
    WEB = "web"  # outside Canvas: id is the absolute URL (web:https://...)


class Ref(BaseModel):
    model_config = ConfigDict(frozen=True)

    kind: Kind
    id: str

    def __str__(self) -> str:
        return f"{self.kind}:{self.id}"

    @classmethod
    def parse(cls, text: str) -> "Ref":
        """`page:week-2` -> Ref(kind=page, id="week-2"). Raises ValueError if malformed."""
        kind, sep, id_ = text.strip().partition(":")
        if not sep or not id_ or kind not in Kind.__members__.values():
            raise ValueError(f"Not a ref: {text!r} (expected kind:id, kind one of {list(Kind)})")
        return cls(kind=Kind(kind), id=id_)


class Model(BaseModel):
    model_config = ConfigDict(frozen=True)


class Locked(Model):
    """Set when the student can see an item but not open it yet."""

    locked: bool = False
    lock_explanation: str | None = None


class Course(Model):
    id: str
    name: str
    code: str | None = None
    syllabus_html: str | None = None
    default_view: str | None = None  # what the course home shows: modules, wiki, syllabus, ...
    time_zone: str | None = None  # IANA name, e.g. Europe/Stockholm
    start_at: datetime | None = None
    end_at: datetime | None = None
    sections: list[str] = []  # visible navigation tabs (ids), e.g. modules, pages, files


class ModuleItem(Locked):
    title: str
    type: str  # Canvas type: Page, File, Assignment, Quiz, Discussion, SubHeader, ExternalUrl, ...
    target: Ref | None = None  # None when we don't serve this type (quizzes, discussions, tools)
    external_url: str | None = None
    indent: int = 0
    due_at: datetime | None = None


class Module(Model):
    ref: Ref
    name: str
    position: int | None = None
    unlock_at: datetime | None = None
    state: str | None = None  # locked | unlocked | started | completed
    items: list[ModuleItem] = []


class Page(Locked):
    ref: Ref
    title: str
    body_html: str | None = None  # None in listings
    url: str | None = None  # link for humans
    author: str | None = None  # last editor
    updated_at: datetime | None = None
    front_page: bool = False


class RubricRating(Model):
    description: str | None = None
    long_description: str | None = None
    points: float | None = None


class RubricCriterion(Model):
    description: str | None = None
    long_description: str | None = None
    points: float | None = None
    ratings: list[RubricRating] = []


class Assignment(Locked):
    ref: Ref
    title: str
    description_html: str | None = None
    due_at: datetime | None = None
    unlock_at: datetime | None = None
    lock_at: datetime | None = None
    points: float | None = None
    submission_types: list[str] = []
    group_id: str | None = None
    url: str | None = None
    updated_at: datetime | None = None
    rubric: list[RubricCriterion] = []


class Attachment(Model):
    ref: Ref  # file ref, openable like any file
    name: str
    content_type: str | None = None


class Announcement(Locked):
    ref: Ref
    title: str
    message_html: str | None = None
    author: str | None = None
    posted_at: datetime | None = None
    url: str | None = None
    attachments: list[Attachment] = []


class File(Locked):
    """File metadata. The download URL is never exposed: use CourseAPI.read_file."""

    ref: Ref
    name: str
    content_type: str | None = None
    size: int | None = None
    folder_id: str | None = None
    updated_at: datetime | None = None
    url: str | None = None  # Canvas page for humans, no verifier
    media: bool = False  # audio/video
