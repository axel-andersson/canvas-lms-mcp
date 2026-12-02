"""Access to course data. Everything else depends on the CourseAPI protocol only."""

from canvas_mcp.canvas.base import CourseAPI
from canvas_mcp.canvas.course import CanvasCourse
from canvas_mcp.canvas.http import CanvasHTTP
from canvas_mcp.config import Settings

__all__ = ["CourseAPI", "make_course_api"]


def make_course_api(settings: Settings) -> CourseAPI:
    return CanvasCourse(CanvasHTTP(settings.base_url, settings.token), settings.course_id)
