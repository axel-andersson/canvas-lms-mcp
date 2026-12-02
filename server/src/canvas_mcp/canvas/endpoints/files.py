"""Files and folders. Docs: files.html.

Listing files or opening folders fails when the Files tab is hidden. Fetching a single
file by id always works for content the student can see, so discover ids from module
items and links in HTML instead of relying on the lists.
"""

from canvas_mcp.canvas.endpoints.base import GetEndpoint, ListEndpoint
from canvas_mcp.canvas.schemas import FileObject, FolderObject


class GetFile(GetEndpoint[FileObject]):
    """404s if the file belongs to another context: then try GetFileAnyContext."""

    path = "/courses/{course_id}/files/{file_id}"
    schema = FileObject


class GetFileAnyContext(GetEndpoint[FileObject]):
    path = "/files/{file_id}"
    schema = FileObject


class ListFiles(ListEndpoint[FileObject]):
    path = "/courses/{course_id}/files"
    schema = FileObject


class ListFolders(ListEndpoint[FolderObject]):
    """Flat list of all visible folders. May work even when the Files tab is hidden."""

    path = "/courses/{course_id}/folders"
    schema = FolderObject


class GetFolder(GetEndpoint[FolderObject]):
    path = "/folders/{folder_id}"
    schema = FolderObject
