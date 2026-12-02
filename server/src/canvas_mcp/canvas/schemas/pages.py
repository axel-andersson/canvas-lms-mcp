"""Wiki pages. Docs: pages.html."""

from datetime import datetime

from canvas_mcp.canvas.schemas.base import Lockable, UserDisplay


class PageObject(Lockable):
    page_id: int
    url: str  # slug, used in paths
    title: str
    body: str | None = None  # HTML; in lists only with include[]=body
    created_at: datetime | None = None
    updated_at: datetime | None = None
    published: bool | None = None
    front_page: bool = False
    html_url: str | None = None
    last_edited_by: UserDisplay | None = None
    editor: str | None = None  # rce | block_editor (block editor pages may have no useful body)
