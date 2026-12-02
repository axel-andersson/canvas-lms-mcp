"""Extractor registry: picks an extractor by origin and MIME type."""

from canvas_mcp.index.extract.base import Extractor
from canvas_mcp.index.extract.html import HtmlExtractor
from canvas_mcp.index.extract.pdf import PdfExtractor
from canvas_mcp.index.extract.pptx import PptxExtractor
from canvas_mcp.index.extract.web import WebExtractor
from canvas_mcp.index.models import Origin, RawItem

__all__ = ["Extractor", "get_extractor"]

_CANVAS: list[Extractor] = [HtmlExtractor(), PdfExtractor(), PptxExtractor()]
_WEB: list[Extractor] = [WebExtractor(), PdfExtractor()]


def get_extractor(item: RawItem) -> Extractor | None:
    """None means unsupported: the pipeline logs and skips the item."""
    candidates = _WEB if item.origin == Origin.EXTERNAL_WEB else _CANVAS
    mime = item.mime.split(";")[0].strip()
    return next((e for e in candidates if mime in e.mimes), None)
