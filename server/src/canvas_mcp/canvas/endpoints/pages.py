"""Wiki pages. Docs: pages.html.

The list is disabled when the Pages tab is hidden; single pages and the front page still work.
"""

from canvas_mcp.canvas.endpoints.base import GetEndpoint, ListEndpoint
from canvas_mcp.canvas.schemas import PageObject


class ListPages(ListEndpoint[PageObject]):
    path = "/courses/{course_id}/pages"
    schema = PageObject


class GetPage(GetEndpoint[PageObject]):
    """`page_url` is the slug, or `page_id:<id>`."""

    path = "/courses/{course_id}/pages/{page_url}"
    schema = PageObject


class GetFrontPage(GetEndpoint[PageObject]):
    path = "/courses/{course_id}/front_page"
    schema = PageObject
