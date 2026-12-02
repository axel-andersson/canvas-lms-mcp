"""Modules and module items: the main way to discover content. Docs: modules.html."""

from datetime import datetime

from pydantic import Field

from canvas_mcp.canvas.schemas.base import CanvasObject


class ContentDetails(CanvasObject):
    due_at: datetime | None = None
    unlock_at: datetime | None = None
    lock_at: datetime | None = None
    locked_for_user: bool = False
    lock_explanation: str | None = None


class ModuleItemObject(CanvasObject):
    id: int
    module_id: int
    position: int | None = None
    title: str
    indent: int = 0
    type: (
        str  # File | Page | Discussion | Assignment | Quiz | SubHeader | ExternalUrl | ExternalTool
    )
    content_id: int | None = None  # File/Assignment/Quiz/Discussion id; absent for Page
    page_url: str | None = None  # Page slug
    url: str | None = None  # API URL of the content
    html_url: str | None = None
    external_url: str | None = None
    content_details: ContentDetails | None = None  # only with include[]=content_details


class ModuleObject(CanvasObject):
    id: int
    name: str
    position: int | None = None
    unlock_at: datetime | None = None
    prerequisite_module_ids: list[int] = Field(default_factory=list)
    require_sequential_progress: bool | None = None
    items_count: int | None = None
    items_url: str | None = None
    items: list[ModuleItemObject] | None = None  # omitted for large modules: fall back to items_url
    state: str | None = None  # locked | unlocked | started | completed (students only)
