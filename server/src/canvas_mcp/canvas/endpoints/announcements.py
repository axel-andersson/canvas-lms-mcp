"""Announcements. Docs: announcements.html, discussion_topics.html."""

from typing import Any

from canvas_mcp.canvas.endpoints.base import GetEndpoint, ListEndpoint, PathParam
from canvas_mcp.canvas.schemas import AnnouncementObject

# Canvas only returns the last 14 days unless start_date is given.
_ALL_TIME = "1970-01-01"


class ListAnnouncements(ListEndpoint[AnnouncementObject]):
    path = "/announcements"
    schema = AnnouncementObject

    def default_params(self, path_params: dict[str, PathParam]) -> dict[str, Any]:
        try:
            course_id = path_params["course_id"]
        except KeyError:
            raise TypeError("ListAnnouncements needs path parameter 'course_id'") from None
        return {"context_codes[]": f"course_{course_id}", "start_date": _ALL_TIME}


class GetAnnouncement(GetEndpoint[AnnouncementObject]):
    """Announcements are discussion topics, so a single one is read from that endpoint."""

    path = "/courses/{course_id}/discussion_topics/{announcement_id}"
    schema = AnnouncementObject
