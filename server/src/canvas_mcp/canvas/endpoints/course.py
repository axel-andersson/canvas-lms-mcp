"""Course and navigation tabs. Docs: courses.html, tabs.html."""

from typing import Any, ClassVar

from canvas_mcp.canvas.endpoints.base import GetEndpoint, ListEndpoint
from canvas_mcp.canvas.schemas import CourseObject, TabObject


class GetCourse(GetEndpoint[CourseObject]):
    path = "/courses/{course_id}"
    schema = CourseObject
    defaults: ClassVar[dict[str, Any]] = {
        "include[]": ["syllabus_body", "term", "public_description"]
    }


class ListTabs(ListEndpoint[TabObject]):
    """Which course sections the caller can see. Use it to decide which list endpoints will work."""

    path = "/courses/{course_id}/tabs"
    schema = TabObject
