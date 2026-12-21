"""PartChunker: chunks follow the parts `open` shows (parse/sections.py).

Neighbouring small parts are merged and a part over the limit is split (split.py), so a
chunk's `parts` can be passed to `open(ref, pages=...)` to read it in place. Every chunk
starts with the item's header (title and info line), so a passage keeps its context.
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from itertools import pairwise

from canvas_mcp.index.chunk.split import split_text_with_spans
from canvas_mcp.index.models import Chunk
from canvas_mcp.index.text import IndexedPart, index_item
from canvas_mcp.parse import Parsed

COURSE_REF = "course"  # how open names the course item, whose ref is None
GENERIC_LABEL = "Text"  # split_parts' label for an item without headings
MAX_LABELS = 3


@dataclass(frozen=True)
class _Group:
    """The parts one chunk covers, and its body: their text, or a piece of one large part."""

    parts: list[IndexedPart]
    body: str
    link_targets: tuple[str, ...] = ()


class PartChunker:
    def __init__(
        self, budget_chars: int, max_tokens: int, count_tokens: Callable[[str], int]
    ) -> None:
        self._budget_chars = budget_chars  # browse's budget, so parts are numbered as open does
        self._max_tokens = max_tokens
        self._count_tokens = count_tokens

    def chunk(self, parsed: Parsed, course_id: str) -> list[Chunk]:
        item = index_item(parsed, self._budget_chars)
        groups = self._group(item.parts, self._room(item.header))

        if not groups:
            groups = [_Group(parts=[], body="")]  # an item without body still gets its header

        ref = str(parsed.ref) if parsed.ref else COURSE_REF
        url = parsed.metadata.get("url")
        if not isinstance(url, str):
            url = None

        return [
            Chunk(
                chunk_id=f"{course_id}:{ref}:{number}",
                course_id=course_id,
                ref=parsed.ref,
                title=parsed.title,
                url=url,
                parts=_parts_spec(group.parts, item.part_count),
                label=_label(group.parts, item.unit),
                text=_join([item.header, group.body]),
                link_targets=group.link_targets,
            )
            for number, group in enumerate(groups)
        ]

    def _room(self, header: str) -> int:
        """Tokens left for the body after the header. A header over 3/4 of the limit (a very
        long title) still leaves a quarter, so those chunks run over the limit."""
        left = self._max_tokens - self._count_tokens(header)
        return max(left, self._max_tokens // 4)

    def _group(self, parts: list[IndexedPart], room: int) -> list[_Group]:
        """Merge neighbouring parts while they fit in `room`. A part too large on its own is
        split, and each piece becomes a group of its own."""
        groups = []
        current: list[IndexedPart] = []

        for part in parts:
            if not part.text:
                continue

            if self._count_tokens(part.text) > room:
                groups.append(_whole_group(current))
                for span in split_text_with_spans(part.text, room, self._count_tokens):
                    targets = tuple(
                        target
                        for position, target in part.links
                        if span.start <= position < span.end
                    )
                    groups.append(_Group([part], span.text, targets))
                current = []
                continue

            if self._count_tokens(_body([*current, part])) <= room:
                current.append(part)
                continue

            groups.append(_whole_group(current))
            current = [part]

        groups.append(_whole_group(current))
        return [group for group in groups if group.parts]


def _whole_group(parts: list[IndexedPart]) -> _Group:
    return _Group(
        parts,
        _body(parts),
        tuple(target for part in parts for _, target in part.links),
    )


def _parts_spec(parts: list[IndexedPart], part_count: int) -> str | None:
    """Part numbers as the spec open accepts: "3", "3-5" or "1-3,5". None when open shows
    the item as a single part."""
    if not parts or part_count <= 1:
        return None

    numbers = sorted({part.number for part in parts})
    ranges = []
    start = numbers[0]

    for previous, number in pairwise(numbers):
        if number != previous + 1:
            ranges.append(_range(start, previous))
            start = number

    ranges.append(_range(start, numbers[-1]))
    return ",".join(ranges)


def _range(first: int, last: int) -> str:
    return str(first) if first == last else f"{first}-{last}"


def _label(parts: list[IndexedPart], unit: str) -> str | None:
    if unit == "section":
        return _section_label(parts)
    return _paged_label(parts, unit)


def _paged_label(parts: list[IndexedPart], unit: str) -> str | None:
    """Pages 3-5 for several pages or slides, else the part's own label (Slide 2: Attention)."""
    numbers = sorted({part.number for part in parts})
    if len(numbers) > 1:
        return f"{unit.title()}s {numbers[0]}-{numbers[-1]}"

    labels = [part.label for part in parts if part.label]
    return labels[0] if labels else None


def _section_label(parts: list[IndexedPart]) -> str | None:
    """Section names without repeats, such as Grading · Rubric; past MAX_LABELS ends in …"""
    names: list[str] = []

    for part in parts:
        if not part.label:
            continue

        name = part.label.removesuffix(" (cont.)")
        if name != GENERIC_LABEL and name not in names:
            names.append(name)

    if not names:
        return None

    label = " · ".join(names[:MAX_LABELS])
    if len(names) > MAX_LABELS:
        label += " …"
    return label


def _join(blocks: Iterable[str]) -> str:
    """Join the non-empty blocks with a blank line."""
    return "\n\n".join(block for block in blocks if block)


def _body(parts: list[IndexedPart]) -> str:
    return _join(part.text for part in parts)
