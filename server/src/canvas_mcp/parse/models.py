"""Output of parsing: formatted text plus structured metadata and links."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from canvas_mcp.canvas.models import Ref

Scalar = str | int | float | bool | datetime | None


class ParseContext(BaseModel):
    """What parsers need to know about the course: no network access."""

    model_config = ConfigDict(frozen=True)

    base_url: str  # Canvas web root, e.g. https://canvas.example.edu
    course_id: str
    time_zone: str | None = None  # dates are shown in course-local time


class Link(BaseModel):
    """A link found in content. `ref` when we can open it, otherwise `url`."""

    model_config = ConfigDict(frozen=True)

    text: str
    ref: Ref | None = None
    url: str | None = None  # external, or a Canvas link we don't serve (no verifier)
    title: str | None = None  # the link's title attribute: Canvas puts the file name here
    note: str | None = None  # e.g. "discussion, not available"

    @property
    def target(self) -> str:
        return str(self.ref) if self.ref else (self.url or "")


class Parsed(BaseModel):
    """One item, formatted. `text` is Markdown with inline links pointing at refs or URLs."""

    ref: Ref | None  # None for the course itself
    title: str
    text: str
    metadata: dict[str, Scalar]  # for filtering and chunk metadata; not embedded
    links: list[Link] = []
