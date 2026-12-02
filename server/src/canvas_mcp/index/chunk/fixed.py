"""Fixed-size chunks with overlap, never crossing Section boundaries."""

from canvas_mcp.index.models import Chunk, Document


class FixedChunker:
    def __init__(self, size: int = 800, overlap: int = 100) -> None:
        self.size = size
        self.overlap = overlap

    def chunk(self, doc: Document) -> list[Chunk]:
        raise NotImplementedError
