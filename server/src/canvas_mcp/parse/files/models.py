"""What a file extractor returns: plain sections, raw link targets. No Canvas knowledge."""

from pydantic import BaseModel


class Section(BaseModel):
    """One page, slide or the whole file. `label` becomes a `##` heading (e.g. "Page 3")."""

    label: str | None = None
    text: str


class FileContent(BaseModel):
    sections: list[Section] = []
    unit: str | None = None  # "pages" | "slides": counted into metadata
    count: int | None = None  # total pages/slides, including ones without text
    hrefs: list[tuple[str, str]] = []  # (anchor text, href) as found in the file
