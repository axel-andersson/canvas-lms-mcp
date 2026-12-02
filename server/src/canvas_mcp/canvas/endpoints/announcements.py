"""Announcements. Docs: announcements.html, discussion_topics.html."""

from typing import Any

from canvas_mcp.canvas.endpoints.base import GetEndpoint, ListEndpoint, PathParam
from canvas_mcp.canvas.schemas import AnnouncementObject

# Canvas defaults to the last 14 days, and end_date to 28 days after start_date,
# so both must be set to get every announcement.
_START = "1970-01-01"
_END = "2100-01-01"


class ListAnnouncements(ListEndpoint[AnnouncementObject]):
    path = "/announcements"
    schema = AnnouncementObject

    def default_params(self, path_params: dict[str, PathParam]) -> dict[str, Any]:
        try:
            course_id = path_params["course_id"]
        except KeyError:
            raise TypeError("ListAnnouncements needs path parameter 'course_id'") from None
        return {"context_codes[]": f"course_{course_id}", "start_date": _START, "end_date": _END}


class GetAnnouncement(GetEndpoint[AnnouncementObject]):
    """Announcements are discussion topics, so a single one is read from that endpoint."""

    path = "/courses/{course_id}/discussion_topics/{announcement_id}"
    schema = AnnouncementObject
