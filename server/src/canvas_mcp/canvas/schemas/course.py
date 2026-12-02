"""Course and navigation tabs. Docs: courses.html, tabs.html."""

from datetime import datetime

from canvas_mcp.canvas.schemas.base import CanvasObject


class TermObject(CanvasObject):
    name: str | None = None
    start_at: datetime | None = None
    end_at: datetime | None = None


class CourseObject(CanvasObject):
    id: int
    name: str
    course_code: str | None = None
    workflow_state: str | None = None
    start_at: datetime | None = None
    end_at: datetime | None = None
    time_zone: str | None = None
    default_view: str | None = None  # feed | wiki | modules | syllabus | assignments
    syllabus_body: str | None = None  # HTML, only with include[]=syllabus_body
    public_description: str | None = None
    term: TermObject | None = None


class TabObject(CanvasObject):
    """Only tabs visible to the caller are returned; a missing tab means its list endpoint is disabled."""

    id: str  # home, pages, files, modules, assignments, announcements, ...
    label: str
    type: str | None = None  # internal | external
    html_url: str | None = None
    position: int | None = None
    hidden: bool = False
    visibility: str | None = None
