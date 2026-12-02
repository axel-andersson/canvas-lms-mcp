"""CanvasCourse: CourseAPI backed by the live Canvas REST API."""

from canvas_mcp.canvas.http import CanvasHTTP
from canvas_mcp.canvas.models import Assignment, File, Module, Page


class CanvasCourse:
    def __init__(self, http: CanvasHTTP, course_id: str) -> None:
        self._http = http
        self._prefix = f"/courses/{course_id}"

    def list_modules(self) -> list[Module]:
        raise NotImplementedError

    def list_pages(self) -> list[Page]:
        raise NotImplementedError

    def get_page(self, page_id: str) -> Page:
        raise NotImplementedError

    def list_assignments(self) -> list[Assignment]:
        raise NotImplementedError

    def get_assignment(self, assignment_id: str) -> Assignment:
        raise NotImplementedError

    def list_files(self) -> list[File]:
        raise NotImplementedError

    def download_file(self, file_id: str) -> bytes:
        raise NotImplementedError
