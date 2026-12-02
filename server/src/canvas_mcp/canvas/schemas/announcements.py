"""Announcements (discussion topics flagged as announcements). Docs: announcements.html, discussion_topics.html.

Only the author's display name is kept; other people data is out of scope.
"""

from datetime import datetime

from pydantic import Field

from canvas_mcp.canvas.schemas.base import CanvasObject, Lockable, UserDisplay


class AttachmentObject(CanvasObject):
    id: int | None = None
    display_name: str | None = None
    filename: str | None = None
    content_type: str | None = Field(None, alias="content-type")
    url: str | None = Field(None, repr=False)  # download URL with verifier: keep internal


class AnnouncementObject(Lockable):
    id: int
    title: str
    message: str | None = None  # HTML
    html_url: str | None = None
    posted_at: datetime | None = None
    delayed_post_at: datetime | None = None
    lock_at: datetime | None = None
    context_code: str | None = None  # course_<id>
    author: UserDisplay | None = None
    attachments: list[AttachmentObject] = Field(default_factory=list)
