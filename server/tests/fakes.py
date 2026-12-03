"""In-memory fakes of server interfaces, for tests without Canvas or API keys."""

from canvas_mcp.canvas.base import NotAvailable, NotFound
from canvas_mcp.canvas.models import Announcement, Assignment, Course, File, Module, Page


class FakeCourse:
    """CourseAPI over in-memory items. `hidden` names lists that raise NotAvailable."""

    def __init__(
        self,
        pages: list[Page] | None = None,
        modules: list[Module] | None = None,
        assignments: list[Assignment] | None = None,
        announcements: list[Announcement] | None = None,
        files: dict[str, tuple[File, bytes]] | None = None,
        hidden: set[str] | None = None,
    ) -> None:
        self.pages = {p.ref.id: p for p in pages or []}
        self.modules = {m.ref.id: m for m in modules or []}
        self.assignments = {a.ref.id: a for a in assignments or []}
        self.announcements = {a.ref.id: a for a in announcements or []}
        self.files = files or {}
        self.hidden = hidden or set()

    def _list(self, name: str, items: dict) -> list:
        if name in self.hidden:
            raise NotAvailable(f"{name} list is hidden")
        return list(items.values())

    @staticmethod
    def _get(items: dict, key: str):
        if key not in items:
            raise NotFound(key)
        return items[key]

    def get_course(self) -> Course:
        return Course(id="1", name="Fake course")

    def list_modules(self) -> list[Module]:
        return self._list("modules", self.modules)

    def get_module(self, module_id: str) -> Module:
        return self._get(self.modules, module_id)

    def list_pages(self) -> list[Page]:
        return [p.model_copy(update={"body_html": None}) for p in self._list("pages", self.pages)]

    def get_page(self, page_id: str) -> Page:
        return self._get(self.pages, page_id)

    def get_front_page(self) -> Page | None:
        return next((p for p in self.pages.values() if p.front_page), None)

    def list_assignments(self) -> list[Assignment]:
        return self._list("assignments", self.assignments)

    def get_assignment(self, assignment_id: str) -> Assignment:
        return self._get(self.assignments, assignment_id)

    def list_announcements(self) -> list[Announcement]:
        return self._list("announcements", self.announcements)

    def get_announcement(self, announcement_id: str) -> Announcement:
        return self._get(self.announcements, announcement_id)

    def list_files(self) -> list[File]:
        return [f for f, _ in self._list("files", self.files)]

    def get_file(self, file_id: str) -> File:
        return self._get(self.files, file_id)[0]

    def read_file(self, file_id: str) -> bytes:
        return self._get(self.files, file_id)[1]
