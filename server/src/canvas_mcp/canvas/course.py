"""CanvasCourse: CourseAPI backed by the live Canvas REST API.

Composes typed endpoints (canvas/endpoints) and maps their schemas to domain models
(canvas/mapping). Canvas errors become NotAvailable / NotFound.
"""

from collections.abc import Callable

import httpx

from canvas_mcp.canvas import endpoints as ep
from canvas_mcp.canvas import mapping
from canvas_mcp.canvas.base import NotAvailable, NotFound
from canvas_mcp.canvas.http import CanvasHTTP, CanvasUnavailable
from canvas_mcp.canvas.models import (
    Announcement,
    Assignment,
    Course,
    File,
    Module,
    Page,
)
from canvas_mcp.canvas.schemas import FileObject, ModuleObject


class CanvasCourse:
    def __init__(self, http: CanvasHTTP, course_id: str, web_url: str) -> None:
        self._http = http
        self._course_id = course_id
        self._web_url = web_url.rstrip("/")  # for human links, e.g. file pages

    def _call[R](self, endpoint: Callable[..., R], **path: str) -> R:
        try:
            return endpoint(course_id=self._course_id, **path)
        except CanvasUnavailable as e:
            raise NotAvailable(str(e)) from e
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                raise NotFound(e.request.url.path) from e
            raise

    # course

    def get_course(self) -> Course:
        course = self._call(ep.GetCourse(self._http))
        try:
            tabs = self._call(ep.ListTabs(self._http))
        except NotAvailable:
            tabs = []
        return mapping.course(course, tabs)

    # modules

    def _module(self, m: ModuleObject) -> Module:
        items = m.items
        if items is None:  # Canvas omits items for large modules
            items = self._call(ep.ListModuleItems(self._http), module_id=str(m.id))
        return mapping.module(m, items)

    def list_modules(self) -> list[Module]:
        return [self._module(m) for m in self._call(ep.ListModules(self._http))]

    def get_module(self, module_id: str) -> Module:
        return self._module(self._call(ep.GetModule(self._http), module_id=module_id))

    # pages

    def list_pages(self) -> list[Page]:
        return [mapping.page(p) for p in self._call(ep.ListPages(self._http))]

    def get_page(self, page_id: str) -> Page:
        return mapping.page(self._call(ep.GetPage(self._http), page_url=page_id))

    def get_front_page(self) -> Page | None:
        try:
            return mapping.page(self._call(ep.GetFrontPage(self._http)))
        except NotFound:
            return None  # "No front page has been set"

    # assignments

    def list_assignments(self) -> list[Assignment]:
        return [mapping.assignment(a) for a in self._call(ep.ListAssignments(self._http))]

    def get_assignment(self, assignment_id: str) -> Assignment:
        raw = self._call(ep.GetAssignment(self._http), assignment_id=assignment_id)
        return mapping.assignment(raw)

    # announcements

    def list_announcements(self) -> list[Announcement]:
        return [mapping.announcement(a) for a in self._call(ep.ListAnnouncements(self._http))]

    def get_announcement(self, announcement_id: str) -> Announcement:
        raw = self._call(ep.GetAnnouncement(self._http), announcement_id=announcement_id)
        return mapping.announcement(raw)

    # files

    def _file_object(self, file_id: str) -> FileObject:
        try:
            return self._call(ep.GetFile(self._http), file_id=file_id)
        except NotFound:  # linked file from another context (user files, other course)
            return self._call(ep.GetFileAnyContext(self._http), file_id=file_id)

    def _file(self, f: FileObject) -> File:
        return mapping.file(f, f"{self._web_url}/courses/{self._course_id}/files/{f.id}")

    def list_files(self) -> list[File]:
        return [self._file(f) for f in self._call(ep.ListFiles(self._http))]

    def get_file(self, file_id: str) -> File:
        return self._file(self._file_object(file_id))

    def read_file(self, file_id: str) -> bytes:
        f = self._file_object(file_id)
        if f.locked_for_user or not f.url:
            raise NotAvailable(f.lock_explanation or f"file:{file_id} is locked")
        try:
            return self._http.download(f.url)  # url carries a verifier: never log it
        except CanvasUnavailable as e:
            raise NotAvailable(f"file:{file_id} cannot be downloaded") from e
