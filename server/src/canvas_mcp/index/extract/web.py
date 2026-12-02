"""External web pages. Strips menus/footers (trafilatura)."""

from canvas_mcp.index.models import Document, RawItem


class WebExtractor:
    mimes = ("text/html",)

    def extract(self, item: RawItem) -> Document:
        raise NotImplementedError
