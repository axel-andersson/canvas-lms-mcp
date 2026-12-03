"""Pydantic models of Canvas JSON objects (the wire format). See README.md."""

from canvas_mcp.canvas.schemas.announcements import AnnouncementObject, AttachmentObject
from canvas_mcp.canvas.schemas.assignments import (
    AssignmentGroupObject,
    AssignmentObject,
    RubricCriterion,
)
from canvas_mcp.canvas.schemas.base import CanvasObject, Lockable, UserDisplay
from canvas_mcp.canvas.schemas.course import CourseObject, TabObject, TermObject
from canvas_mcp.canvas.schemas.files import FileObject, FolderObject
from canvas_mcp.canvas.schemas.modules import ContentDetails, ModuleItemObject, ModuleObject
from canvas_mcp.canvas.schemas.pages import PageObject

__all__ = [
    "AnnouncementObject",
    "AssignmentGroupObject",
    "AssignmentObject",
    "AttachmentObject",
    "CanvasObject",
    "ContentDetails",
    "CourseObject",
    "FileObject",
    "FolderObject",
    "Lockable",
    "ModuleItemObject",
    "ModuleObject",
    "PageObject",
    "RubricCriterion",
    "TabObject",
    "TermObject",
    "UserDisplay",
]
