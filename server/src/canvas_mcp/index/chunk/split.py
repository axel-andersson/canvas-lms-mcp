"""Split text over a token limit at the largest boundary that works: paragraph, then line,
then sentence, then word. Pieces are packed greedily, so each chunk is as large as fits, and
the separators inside a chunk are the original ones."""

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class _Separator:
    """A boundary to split at, and the text that puts the pieces back together."""

    split: Callable[[str], list[str]]
    joiner: str


_SENTENCE_END = re.compile(r"(?<=[.!?]) ")

# Largest boundary first.
_SEPARATORS = (
    _Separator(split=lambda text: text.split("\n\n"), joiner="\n\n"),  # paragraph
    _Separator(split=lambda text: text.split("\n"), joiner="\n"),  # line
    _Separator(split=_SENTENCE_END.split, joiner=" "),  # sentence
    _Separator(split=lambda text: text.split(" "), joiner=" "),  # word
)


def split_text(text: str, max_tokens: int, count_tokens: Callable[[str], int]) -> list[str]:
    """Pieces of `text`, each within `max_tokens`, in order. Blank pieces are dropped."""
    pieces = _Splitter(max_tokens, count_tokens).split(text, _SEPARATORS)
    return [piece.strip() for piece in pieces if piece.strip()]


@dataclass(frozen=True)
class TextSpan:
    text: str
    start: int
    end: int


def split_text_with_spans(
    text: str, max_tokens: int, count_tokens: Callable[[str], int]
) -> list[TextSpan]:
    """Find each unchanged text piece in order. End offsets are exclusive."""
    spans = []
    cursor = 0
    for piece in split_text(text, max_tokens, count_tokens):
        start = text.index(piece, cursor)
        cursor = start + len(piece)
        spans.append(TextSpan(piece, start, cursor))
    return spans


class _Splitter:
    """Holds the token limit so the recursive steps below don't have to pass it around.
    The steps may return empty strings; `split_text` drops them."""

    def __init__(self, max_tokens: int, count_tokens: Callable[[str], int]) -> None:
        self.max_tokens = max_tokens
        self.count_tokens = count_tokens

    def split(self, text: str, separators: Sequence[_Separator]) -> list[str]:
        """Split at the first separator found in `text`; pieces still too large go on to the
        smaller separators after it."""
        if self.fits(text):
            return [text]

        if not separators:
            return self.halve(text)

        separator, smaller = separators[0], separators[1:]
        pieces = separator.split(text)

        if len(pieces) == 1:
            return self.split(text, smaller)

        return self.pack(pieces, separator.joiner, smaller)

    def fits(self, text: str) -> bool:
        return self.count_tokens(text) <= self.max_tokens

    def halve(self, text: str) -> list[str]:
        """Halve by characters: for one word over the limit, such as a long URL."""
        if self.fits(text) or len(text) < 2:
            return [text]

        middle = len(text) // 2
        return self.halve(text[:middle]) + self.halve(text[middle:])

    def pack(self, pieces: list[str], joiner: str, smaller: Sequence[_Separator]) -> list[str]:
        """Join neighbouring pieces while they fit. A piece too large on its own is split with
        the smaller separators and kept apart from its neighbours."""
        chunks = []
        current = ""

        for piece in pieces:
            if not self.fits(piece):
                chunks.append(current)
                chunks.extend(self.split(piece, smaller))
                current = ""
                continue

            joined = f"{current}{joiner}{piece}" if current else piece
            if self.fits(joined):
                current = joined
                continue

            chunks.append(current)
            current = piece

        chunks.append(current)
        return chunks
