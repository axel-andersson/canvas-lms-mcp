"""Chunkers: split an item into chunks along its parts (search-plan.md, step 2).

chunker = make_chunker(settings, estimate_tokens)
chunks = chunker.chunk(parsed, course_id)
"""

import math
from collections.abc import Callable
from typing import Protocol

from canvas_mcp.config import Settings
from canvas_mcp.index.chunk.parts import PartChunker
from canvas_mcp.index.models import Chunk
from canvas_mcp.parse import Parsed

__all__ = ["Chunker", "estimate_tokens", "make_chunker"]

# Until step 5 counts with the embedder's tokenizer. Multilingual subword tokenizers use
# more than one token per word, more so for Swedish, so a plain word count would let chunks
# run past the embedder's 512 tokens.
TOKENS_PER_WORD = 1.5


class Chunker(Protocol):
    def chunk(self, parsed: Parsed, course_id: str) -> list[Chunk]: ...


def make_chunker(settings: Settings, count_tokens: Callable[[str], int]) -> Chunker:
    match settings.chunker:
        case "parts":
            return PartChunker(settings.browse_max_chars, settings.chunk_tokens, count_tokens)
    raise ValueError(f"Unknown chunker: {settings.chunker}")


def estimate_tokens(text: str) -> int:
    return math.ceil(len(text.split()) * TOKENS_PER_WORD)
