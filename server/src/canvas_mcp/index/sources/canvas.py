"""Canvas source: pages, assignments and files (incl. PDFs) via CourseAPI."""

from collections.abc import Iterator

from canvas_mcp.canvas import CourseAPI
from canvas_mcp.index.models import RawItem


class CanvasSource:
    def __init__(self, course: CourseAPI) -> None:
        self._course = course

    def iter_items(self) -> Iterator[RawItem]:
        raise NotImplementedError
