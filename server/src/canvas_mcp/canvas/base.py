"""CourseAPI: everything the server needs from a course, independent of where it comes from.

Fetching only: methods return models with content as fetched (HTML kept). Formatting for
reading or embedding is a separate step on top of these models.

Lists may be unavailable to students (e.g. a hidden Files tab): they raise NotAvailable.
Single items found through modules or links can still be fetched.
"""

from typing import Protocol

from canvas_mcp.canvas.models import (
    Announcement,
    Assignment,
    Course,
    File,
    Kind,
    Module,
    Page,
    Ref,
)

Item = Page | Assignment | Announcement | File | Module


class NotAvailable(Exception):
    """The course hides this from the current user (e.g. a list whose tab is hidden)."""


class NotFound(Exception):
    """The item does not exist or the user cannot see it."""


class CourseAPI(Protocol):
    def get_course(self) -> Course: ...

    def list_modules(self) -> list[Module]: ...
    def get_module(self, module_id: str) -> Module: ...

    def list_pages(self) -> list[Page]: ...  # without bodies
    def get_page(self, page_id: str) -> Page: ...
    def get_front_page(self) -> Page | None: ...

    def list_assignments(self) -> list[Assignment]: ...
    def get_assignment(self, assignment_id: str) -> Assignment: ...

    def list_announcements(self) -> list[Announcement]: ...
    def get_announcement(self, announcement_id: str) -> Announcement: ...

    def list_files(self) -> list[File]: ...
    def get_file(self, file_id: str) -> File: ...
    def read_file(self, file_id: str) -> bytes: ...


def get_item(course: CourseAPI, ref: Ref) -> Item:
    """Fetch whatever a ref points to. Web refs are not course items (see content.open_item)."""
    if ref.kind is Kind.WEB:
        raise ValueError(f"{ref} is not a course item")
    getters = {
        Kind.PAGE: course.get_page,
        Kind.ASSIGNMENT: course.get_assignment,
        Kind.ANNOUNCEMENT: course.get_announcement,
        Kind.FILE: course.get_file,
        Kind.MODULE: course.get_module,
    }
    return getters[ref.kind](ref.id)
