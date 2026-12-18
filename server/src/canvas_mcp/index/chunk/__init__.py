"""Chunkers: split an item into chunks along its parts (search-plan.md, step 2).

chunker = make_chunker(settings, embedder.count_tokens)
chunks = chunker.chunk(parsed, course_id)
"""

from collections.abc import Callable
from typing import Protocol

from canvas_mcp.config import Settings
from canvas_mcp.index.chunk.parts import PartChunker
from canvas_mcp.index.models import Chunk
from canvas_mcp.parse import Parsed

__all__ = ["Chunker", "make_chunker"]


class Chunker(Protocol):
    def chunk(self, parsed: Parsed, course_id: str) -> list[Chunk]: ...


def make_chunker(settings: Settings, count_tokens: Callable[[str], int]) -> Chunker:
    match settings.chunker:
        case "parts":
            return PartChunker(settings.browse_max_chars, settings.chunk_tokens, count_tokens)
    raise ValueError(f"Unknown chunker: {settings.chunker}")
