"""Typed Canvas REST endpoints. See base.py for how to add one, schemas/README.md for the approach."""

from canvas_mcp.canvas.endpoints.announcements import GetAnnouncement, ListAnnouncements
from canvas_mcp.canvas.endpoints.assignments import (
    GetAssignment,
    ListAssignmentGroups,
    ListAssignments,
)
from canvas_mcp.canvas.endpoints.base import CanvasSchemaError, Endpoint, GetEndpoint, ListEndpoint
from canvas_mcp.canvas.endpoints.course import GetCourse, ListTabs
from canvas_mcp.canvas.endpoints.files import (
    GetFile,
    GetFileAnyContext,
    GetFolder,
    ListFiles,
    ListFolders,
)
from canvas_mcp.canvas.endpoints.modules import (
    GetModule,
    GetModuleItem,
    ListModuleItems,
    ListModules,
)
from canvas_mcp.canvas.endpoints.pages import GetFrontPage, GetPage, ListPages

__all__ = [
    "CanvasSchemaError",
    "Endpoint",
    "GetAnnouncement",
    "GetAssignment",
    "GetCourse",
    "GetEndpoint",
    "GetFile",
    "GetFileAnyContext",
    "GetFolder",
    "GetFrontPage",
    "GetModule",
    "GetModuleItem",
    "GetPage",
    "ListAnnouncements",
    "ListAssignmentGroups",
    "ListAssignments",
    "ListEndpoint",
    "ListFiles",
    "ListFolders",
    "ListModuleItems",
    "ListModules",
    "ListPages",
    "ListTabs",
]
