"""PartChunker: chunks follow the parts `open` shows (parse/sections.py).

Neighbouring small parts are merged and a part over the limit is split (split.py), so a
chunk's `parts` can be passed to `open(ref, pages=...)` to read it in place. Every chunk
starts with the item's header (title and info line), so a passage keeps its context.
"""

from collections.abc import Callable

from canvas_mcp.index.chunk.split import split_text
from canvas_mcp.index.models import Chunk
from canvas_mcp.index.text import IndexedPart, index_item
from canvas_mcp.parse import Parsed

COURSE_REF = "course"  # how open names the course item, whose ref is None
GENERIC_LABEL = "Text"  # split_parts' label for an item without headings
MAX_LABELS = 3

Group = tuple[list[IndexedPart], str]  # the parts a chunk covers, and its body


class PartChunker:
    def __init__(
        self, budget_chars: int, max_tokens: int, count_tokens: Callable[[str], int]
    ) -> None:
        self._budget = budget_chars  # browse's budget, so parts are numbered as open does
        self._max_tokens = max_tokens
        self._count = count_tokens

    def chunk(self, parsed: Parsed, course_id: str) -> list[Chunk]:
        item = index_item(parsed, self._budget)
        # Only a header over 3/4 of the limit (a very long title) lets chunks run over it
        room = max(self._max_tokens - self._count(item.header), self._max_tokens // 4)
        groups = self._group(item.parts, room) or [([], "")]
        ref = str(parsed.ref) if parsed.ref else COURSE_REF
        url = parsed.metadata.get("url")
        return [
            Chunk(
                chunk_id=f"{course_id}:{ref}:{n}",
                course_id=course_id,
                ref=parsed.ref,
                title=parsed.title,
                url=url if isinstance(url, str) else None,
                parts=_spec(parts) if parts and item.part_count > 1 else None,
                label=_label(parts, item.unit),
                text="\n\n".join(block for block in (item.header, body) if block),
            )
            for n, (parts, body) in enumerate(groups)
        ]

    def _group(self, parts: list[IndexedPart], room: int) -> list[Group]:
        groups: list[Group] = []
        current: list[IndexedPart] = []
        for part in parts:
            if not part.text:
                continue
            if self._count(part.text) > room:
                groups += _flush(current)
                current = []
                groups += [([part], piece) for piece in split_text(part.text, room, self._count)]
                continue
            if current and self._count(_body(current + [part])) > room:
                groups += _flush(current)
                current = []
            current.append(part)
        return groups + _flush(current)


def _flush(parts: list[IndexedPart]) -> list[Group]:
    return [(parts, _body(parts))] if parts else []


def _body(parts: list[IndexedPart]) -> str:
    return "\n\n".join(part.text for part in parts)


def _spec(parts: list[IndexedPart]) -> str:
    """Part numbers as the spec open accepts: "3", "3-5" or "1-3,5"."""
    numbers = sorted({part.number for part in parts})
    ranges: list[list[int]] = []
    for number in numbers:
        if ranges and number == ranges[-1][1] + 1:
            ranges[-1][1] = number
        else:
            ranges.append([number, number])
    return ",".join(f"{a}-{b}" if a != b else str(a) for a, b in ranges)


def _label(parts: list[IndexedPart], unit: str) -> str | None:
    """The chunk's label: "Slide 2: Attention", "Pages 3–5", or "Grading · Rubric"."""
    labels = [part.label for part in parts if part.label]
    numbers = sorted({part.number for part in parts})
    if unit != "section" and len(numbers) > 1:
        return f"{unit.title()}s {numbers[0]}–{numbers[-1]}"
    if unit != "section":
        return labels[0] if labels else None
    names = []
    for label in labels:
        name = label.removesuffix(" (cont.)")
        if name != GENERIC_LABEL and name not in names:
            names.append(name)
    if not names:
        return None
    return " · ".join(names[:MAX_LABELS]) + (" …" if len(names) > MAX_LABELS else "")
