from canvas_mcp.index.chunk.base import Chunker
from canvas_mcp.index.chunk.fixed import FixedChunker

__all__ = ["Chunker", "make_chunker"]


def make_chunker(name: str) -> Chunker:
    match name:
        case "fixed":
            return FixedChunker()
    raise ValueError(f"Unknown chunker: {name}")
