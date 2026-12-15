"""Split an item's Markdown into numbered parts: the unit browse pages by and search chunks by.

Files are split at their `## Page N` / `## Slide N` headings (parse/files), numbered by
page or slide. Other items are split at `## ` headings into sections numbered 1..n, and a
section longer than `budget` characters is split further at paragraph breaks.
"""

import re
from dataclasses import dataclass

_PAGED = re.compile(r"^## (?:Page|Slide) (\d+)\b.*$", re.MULTILINE)
_HEADING = re.compile(r"^## .*$", re.MULTILINE)


@dataclass
class Part:
    number: int
    label: str  # e.g. "Page 3", "Slide 2: Attention", "Grading system"
    text: str  # including its heading


def _split(text: str, pattern: re.Pattern) -> tuple[str, list[tuple[re.Match, str]]]:
    starts = list(pattern.finditer(text))
    if not starts:
        return text, []
    head = text[: starts[0].start()]
    ends = [m.start() for m in starts[1:]] + [len(text)]
    return head, [(m, text[m.start() : end]) for m, end in zip(starts, ends, strict=True)]


def _chunks(text: str, budget: int) -> list[str]:
    """Split at paragraph breaks into pieces of at most about `budget` characters."""
    out, current = [], ""
    for para in text.split("\n\n"):
        if current and len(current) + len(para) + 2 > budget:
            out.append(current)
            current = ""
        current = f"{current}\n\n{para}" if current else para
    out.append(current)
    return out


def split_parts(text: str, budget: int) -> tuple[str, list[Part], str]:
    """(head, parts, unit): unit is "page"/"slide" for files, "section" otherwise."""
    head, paged = _split(text, _PAGED)
    if paged:
        unit = "slide" if paged[0][0].group(0).startswith("## Slide") else "page"
        parts = [Part(int(m.group(1)), m.group(0)[3:], body) for m, body in paged]
        return head, parts, unit
    head, sections = _split(text, _HEADING)
    if not sections:  # no headings: the body after the title block is one section
        title, sep, body = text.partition("\n\n")
        info, sep2, body = body.partition("\n\n") if body.startswith("_") else ("", "", body)
        head = title + sep + info + sep2
        sections = [(None, body)]
    parts: list[Part] = []
    for m, body in sections:
        label = m.group(0)[3:] if m else "Text"
        for i, chunk in enumerate(_chunks(body, budget)):
            parts.append(Part(len(parts) + 1, label if i == 0 else f"{label} (cont.)", chunk))
    return head, parts, "section"
