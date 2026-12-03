"""Access to course data. Everything else depends on the CourseAPI protocol only."""

from canvas_mcp.canvas.auth import make_auth
from canvas_mcp.canvas.base import CourseAPI, Item, NotAvailable, NotFound, get_item
from canvas_mcp.canvas.course import CanvasCourse
from canvas_mcp.canvas.http import CanvasHTTP
from canvas_mcp.config import Settings

__all__ = ["CourseAPI", "Item", "NotAvailable", "NotFound", "get_item", "make_course_api"]


def make_course_api(settings: Settings) -> CourseAPI:
    http = CanvasHTTP(settings.base_url, make_auth(settings))
    return CanvasCourse(http, settings.course_id, web_url=settings.base_url)
