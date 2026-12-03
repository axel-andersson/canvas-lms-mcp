"""Files and folders. Docs: files.html.

`url` contains a `verifier` that lets anyone download the file without auth:
never log it or pass it to the LLM.
"""

from datetime import datetime

from pydantic import Field

from canvas_mcp.canvas.schemas.base import Lockable


class FileObject(Lockable):
    id: int
    folder_id: int | None = None
    display_name: str
    filename: str | None = None
    content_type: str | None = Field(None, alias="content-type")
    size: int | None = None
    mime_class: str | None = None
    url: str | None = Field(None, repr=False)  # download URL with verifier; "" when locked
    created_at: datetime | None = None
    updated_at: datetime | None = None
    modified_at: datetime | None = None
    unlock_at: datetime | None = None
    lock_at: datetime | None = None
    hidden: bool | None = None
    media_entry_id: str | None = None  # set for audio/video; captions via media_objects API


class FolderObject(Lockable):
    id: int
    name: str
    full_name: str | None = None
    parent_folder_id: int | None = None
    files_count: int | None = None
    folders_count: int | None = None
    hidden_for_user: bool | None = None
    for_submissions: bool | None = None  # student submission folders: skip
