"""Split text over a token limit at the largest boundary that works: paragraph, then line,
then sentence, then word. Pieces are packed greedily, so each chunk is as large as fits, and
the separators inside a chunk are the original ones."""

import re
from collections.abc import Callable

_SENTENCE_END = re.compile(r"(?<=[.!?]) ")
_SEPARATORS = ("\n\n", "\n", _SENTENCE_END, " ")


def split_text(text: str, max_tokens: int, count_tokens: Callable[[str], int]) -> list[str]:
    """Pieces of `text`, each within `max_tokens`, in order. Blank pieces are dropped."""
    pieces = _split(text, max_tokens, count_tokens, level=0)
    return [piece.strip() for piece in pieces if piece.strip()]


def _split(text: str, max_tokens: int, count: Callable[[str], int], level: int) -> list[str]:
    if count(text) <= max_tokens:
        return [text]
    if level == len(_SEPARATORS):
        return _cut(text, max_tokens, count)
    separator = _SEPARATORS[level]
    joiner = " " if isinstance(separator, re.Pattern) else separator
    pieces = separator.split(text) if isinstance(separator, re.Pattern) else text.split(separator)
    if len(pieces) == 1:
        return _split(text, max_tokens, count, level + 1)
    return _pack(pieces, joiner, max_tokens, count, level)


def _pack(
    pieces: list[str], joiner: str, max_tokens: int, count: Callable[[str], int], level: int
) -> list[str]:
    """Join neighbouring pieces while they fit; a piece too large alone is split further."""
    out, current = [], ""
    for piece in pieces:
        if count(piece) > max_tokens:
            if current:
                out.append(current)
            out.extend(_split(piece, max_tokens, count, level + 1))
            current = ""
            continue
        candidate = f"{current}{joiner}{piece}" if current else piece
        if current and count(candidate) > max_tokens:
            out.append(current)
            candidate = piece
        current = candidate
    if current:
        out.append(current)
    return out


def _cut(text: str, max_tokens: int, count: Callable[[str], int]) -> list[str]:
    """Halve by characters: for one "word" over the limit, such as a long URL."""
    if count(text) <= max_tokens or len(text) < 2:
        return [text]
    middle = len(text) // 2
    return _cut(text[:middle], max_tokens, count) + _cut(text[middle:], max_tokens, count)
