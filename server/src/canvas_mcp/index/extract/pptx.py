"""Lecture slides. One Section per slide."""

from canvas_mcp.index.models import Document, RawItem


class PptxExtractor:
    mimes = ("application/vnd.openxmlformats-officedocument.presentationml.presentation",)

    def extract(self, item: RawItem) -> Document:
        raise NotImplementedError
