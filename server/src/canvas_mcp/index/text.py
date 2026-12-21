"""Which items are indexed, and their indexed text (docs/design/search.md, Chunks).

The indexed text is what belongs to the item itself: title, kind, dates and body, with links
reduced to their anchor text. Refs, URLs, `module:` items and a web page's "Files on this
page" listing stay out: they are graph information.

Parts are split from the text `open` shows, with the same budget, and only then cleaned, so
part numbers match what `open(ref, pages=...)` accepts. Cleaning first would shorten
sections and could move the places where long ones are split.
"""

from dataclasses import dataclass

from canvas_mcp.canvas.models import Kind, Ref
from canvas_mcp.parse import Parsed
from canvas_mcp.parse.render import LinkPositions, for_embedding_with_links
from canvas_mcp.parse.sections import Part, split_parts

DROPPED_SECTIONS = ("Files on this page",)


@dataclass
class IndexedPart:
    number: int  # as open numbers it
    label: str | None  # None for the text before the item's first heading
    text: str
    links: LinkPositions = ()  # offsets in text, after trimming


@dataclass
class IndexedItem:
    header: str  # "# Title" and the info line without ref or URL
    parts: list[IndexedPart]  # dropped sections left out
    unit: str  # "page", "slide" or "section"
    part_count: int  # parts open shows, dropped ones included

    @property
    def text(self) -> str:
        return "\n\n".join([self.header, *(p.text for p in self.parts if p.text)])


def indexable(parsed: Parsed) -> bool:
    return parsed.ref is None or parsed.ref.kind is not Kind.MODULE


def index_item(parsed: Parsed, budget: int) -> IndexedItem:
    head, parts, unit = split_parts(parsed.text, budget)
    head, head_links = for_embedding_with_links(head)
    header, lead = _split_head(head)
    kept = [
        _indexed_part(part)
        for part in parts
        if part.label.removesuffix(" (cont.)") not in DROPPED_SECTIONS
    ]
    if lead:  # open shows the head with every part, so part 1 is where it can be read
        start = len(head.rstrip()) - len(lead)
        links = _slice_links(head_links, start, len(lead))
        kept.insert(0, IndexedPart(parts[0].number if parts else 1, None, lead, links))
    return IndexedItem(header, kept, unit, len(parts))


def _indexed_part(part: Part) -> IndexedPart:
    text, links = for_embedding_with_links(part.text)
    start = len(text) - len(text.lstrip())
    body = text.strip()
    return IndexedPart(part.number, part.label, body, _slice_links(links, start, len(body)))


def _slice_links(links: LinkPositions, start: int, length: int) -> LinkPositions:
    """Keep the links in a text slice and make their offsets relative to the slice."""
    return tuple(
        (position - start, target)
        for position, target in links
        if start <= position < start + length
    )


def _split_head(head: str) -> tuple[str, str]:
    """(header, lead): the title and cleaned info line, and any body text before the first
    heading (a description above an assignment's rubric, a lock note)."""
    blocks = head.strip().split("\n\n")
    header = []
    if blocks and blocks[0].startswith("# "):
        header.append(blocks.pop(0))
    if blocks and _is_info_line(blocks[0]):
        info = _clean_info_line(blocks.pop(0))
        if info:
            header.append(info)
    return "\n\n".join(header), "\n\n".join(blocks).strip()


def _is_info_line(block: str) -> bool:
    return len(block) > 2 and "\n" not in block and block[0] == "_" and block[-1] == "_"


def _clean_info_line(line: str) -> str:
    kept = [piece for piece in line[1:-1].split(" · ") if not _is_ref_or_url(piece)]
    return f"_{' · '.join(kept)}_" if kept else ""


def _is_ref_or_url(piece: str) -> bool:
    if piece.startswith(("http://", "https://")):
        return True
    try:
        Ref.parse(piece)
    except ValueError:
        return False
    return True
