from typing import Protocol

from canvas_mcp.index.models import Chunk, Document


class Chunker(Protocol):
    def chunk(self, doc: Document) -> list[Chunk]: ...
