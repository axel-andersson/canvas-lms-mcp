"""Canvas page/assignment HTML. Keeps headings and links."""

from canvas_mcp.index.models import Document, RawItem


class HtmlExtractor:
    mimes = ("text/html",)

    def extract(self, item: RawItem) -> Document:
        raise NotImplementedError
