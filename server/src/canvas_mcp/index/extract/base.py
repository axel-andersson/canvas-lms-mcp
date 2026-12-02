from typing import Protocol

from canvas_mcp.index.models import Document, RawItem


class Extractor(Protocol):
    mimes: tuple[str, ...]  # MIME types this extractor handles

    def extract(self, item: RawItem) -> Document: ...
