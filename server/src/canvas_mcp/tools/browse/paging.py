"""Show a long Parsed item in parts: an outline plus the first part, or chosen parts.

Parts are pages, slides or sections (parse/sections.py). Each call returns at most
`budget` characters of body text, plus the item's Links section.
"""

from canvas_mcp.parse import Parsed
from canvas_mcp.parse.render import links_section
from canvas_mcp.parse.sections import Part, split_parts


def parse_spec(spec: str) -> list[int]:
    """ "3", "3-5", "1,4,7-9" -> sorted numbers. Raises ValueError."""
    numbers: set[int] = set()
    for piece in spec.replace(" ", "").split(","):
        if not piece:
            continue
        lo, _, hi = piece.partition("-")
        a, b = int(lo), int(hi or lo)
        if a > b or b - a > 10_000:
            raise ValueError(piece)
        numbers.update(range(a, b + 1))
    if not numbers:
        raise ValueError(spec)
    return sorted(numbers)


def _take(parts: list[Part], budget: int) -> tuple[list[Part], Part | None]:
    """Whole parts while they fit (always at least one, cut if needed), and the next one."""
    shown, used = [], 0
    for i, part in enumerate(parts):
        if shown and used + len(part.text) > budget:
            return shown, part
        if len(part.text) > budget:  # one oversized page: cut it
            part = Part(part.number, part.label, part.text[:budget] + "\n\n_[cut: page too long]_")
        shown.append(part)
        used += len(part.text)
    return shown, None


def _range(parts: list[Part]) -> str:
    return f"{parts[0].number}-{parts[-1].number}" if len(parts) > 1 else str(parts[0].number)


def _hint(text: str, want: int = 40, cap: int = 80) -> str:
    """The first words of a page, skipping its heading and bare page numbers."""
    words = ""
    for line in text.splitlines()[1:]:
        line = line.strip().lstrip("-•* ").strip()
        if not line or line.isdigit():
            continue
        words = f"{words} {line}".strip()
        if len(words) >= want:
            break
    return words if len(words) <= cap else words[: cap - 1].rstrip() + "…"


def _outline(parts: list[Part], unit: str) -> str:
    lines = []
    for p in parts:
        label = p.label
        if unit != "slide":  # pages and sections: add a hint of what is there
            hint = _hint(p.text) if unit == "page" else ""
            label = f"{label}: {hint}" if hint else label
        if unit == "section":
            label = f"{p.number}. {label}"
        lines.append(f"- {label} ({len(p.text):,} chars)")
    return "## Outline\n\n" + "\n".join(lines)


def _next_spec(shown: list[Part], nxt: Part, parts: list[Part]) -> str:
    """A range after `shown` of about the same size, e.g. "9-16"."""
    after = [p.number for p in parts if p.number >= nxt.number][: len(shown)]
    return f"{after[0]}-{after[-1]}" if len(after) > 1 else str(after[0])


def _join(*blocks: str) -> str:
    return "\n\n".join(b.strip() for b in blocks if b and b.strip())


def render(parsed: Parsed, ref: str, pages: str | None, budget: int) -> str:
    """The agent's view of one item, at most about `budget` characters of body text."""
    links = links_section(parsed.links)
    if pages is None and len(parsed.text) <= budget:
        return _join(parsed.text, links)
    head, parts, unit = split_parts(parsed.text, budget)
    if not parts:
        return _join(parsed.text[:budget], "_[cut: item too long]_", links)
    if pages is None:
        shown, nxt = _take(parts, budget)
        more = f'open("{ref}", pages="{_next_spec(shown, nxt, parts)}")' if nxt else ""
        note = (
            f"_Long item: {len(parts)} {unit}s, {len(parsed.text):,} chars. Below are the "
            f"outline and {unit}s {_range(shown)}"
            + (f". Read more with {more}._" if more else "._")
        )
        return _join(head, note, _outline(parts, unit), *(p.text for p in shown), links)
    try:
        wanted = set(parse_spec(pages))
    except ValueError:
        return f'Invalid pages "{pages}": use a number, a range or a list, e.g. "3", "3-5", "1,4".'
    chosen = [p for p in parts if p.number in wanted]
    if not chosen:
        return f"No {unit}s {pages} in {ref}: it has {unit}s {_range(parts)}."
    shown, nxt = _take(chosen, budget)
    note = f"_Showing {unit}s {_range(shown)} of {_range(parts)}._"
    if nxt:
        rest = [p for p in parts if p.number in wanted and p.number >= nxt.number]
        note += f' _Stopped at the size limit; continue with pages="{_range(rest)}"._'
    return _join(head, note, *(p.text for p in shown), links)
