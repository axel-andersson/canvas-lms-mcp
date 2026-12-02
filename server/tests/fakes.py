"""In-memory fakes of server interfaces, for tests without Canvas or API keys."""

from canvas_mcp.canvas.models import Assignment, File, Module, Page


class FakeCourse:
    def __init__(self, pages: list[Page] | None = None) -> None:
        self.pages = {p.id: p for p in pages or []}

    def list_modules(self) -> list[Module]:
        return []

    def list_pages(self) -> list[Page]:
        return list(self.pages.values())

    def get_page(self, page_id: str) -> Page:
        return self.pages[page_id]

    def list_assignments(self) -> list[Assignment]:
        return []

    def get_assignment(self, assignment_id: str) -> Assignment:
        raise KeyError(assignment_id)

    def list_files(self) -> list[File]:
        return []

    def download_file(self, file_id: str) -> bytes:
        raise KeyError(file_id)
