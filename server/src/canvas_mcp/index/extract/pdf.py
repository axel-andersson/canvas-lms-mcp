"""PDFs (PyMuPDF). One Section per page; keeps page numbers and links. Slides: one section per page."""

from canvas_mcp.index.models import Document, RawItem


class PdfExtractor:
    mimes = ("application/pdf",)

    def extract(self, item: RawItem) -> Document:
        raise NotImplementedError
