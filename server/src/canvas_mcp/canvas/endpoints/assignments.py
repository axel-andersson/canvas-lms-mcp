"""Assignments and groups. Never request submission or score includes. Docs: assignments.html."""

from typing import Any, ClassVar

from canvas_mcp.canvas.endpoints.base import GetEndpoint, ListEndpoint
from canvas_mcp.canvas.schemas import AssignmentGroupObject, AssignmentObject


class ListAssignments(ListEndpoint[AssignmentObject]):
    path = "/courses/{course_id}/assignments"
    schema = AssignmentObject


class GetAssignment(GetEndpoint[AssignmentObject]):
    path = "/courses/{course_id}/assignments/{assignment_id}"
    schema = AssignmentObject


class ListAssignmentGroups(ListEndpoint[AssignmentGroupObject]):
    path = "/courses/{course_id}/assignment_groups"
    schema = AssignmentGroupObject
    defaults: ClassVar[dict[str, Any]] = {"include[]": ["assignments"]}
