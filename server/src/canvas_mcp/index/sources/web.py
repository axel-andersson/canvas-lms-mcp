"""Web source: fetches external URLs linked from the course.

Only allowed domains, limited link depth, respects robots.txt, rate limited,
skips pages that require login.
"""

from collections.abc import Iterator

from canvas_mcp.index.models import RawItem


class WebSource:
    def __init__(self, urls: list[str], allowed_domains: list[str], max_depth: int) -> None:
        self._urls = urls
        self._allowed_domains = allowed_domains
        self._max_depth = max_depth

    def iter_items(self) -> Iterator[RawItem]:
        raise NotImplementedError
