"""PDF via PyMuPDF: one section per page with text, links from link annotations.

Lecture slides exported as PDF put bullets on their own line and repeat a footer (date,
page number) on every page, so lone bullets are joined to their text, and lines in the
top or bottom margin that are the page number or repeat on at least half the pages are
dropped. Hyphens are left alone: dehyphenation also joins real compounds broken at a
line end ("out-of-domain" -> "out-ofdomain").
"""

from collections import Counter

import pymupdf

from canvas_mcp.parse.files.models import FileContent, Section

# A lone symbol on its own line; "\uf0a7" etc. are Wingdings bullets from PowerPoint
_BULLETS = {
    "•",
    "·",
    "\uf0a7",
    "\uf0b7",
    "\uf0d8",
    "●",
    "○",
    "◦",
    "▪",
    "■",
    "□",
    "‣",
    "–",
    "-",
    "*",
    "➢",
    "✓",
    "§",
}
_MIN_PAGES_FOR_REPEATS = 4
_MARGIN = 0.1  # top/bottom share of the page where headers and footers sit


def _lines(page: pymupdf.Page) -> list[tuple[str, bool]]:
    """(line, in top or bottom margin), in reading order."""
    height = page.rect.height
    out = []
    for x0, y0, x1, y1, text, *_ in page.get_text("blocks", sort=False):
        margin = y1 <= height * _MARGIN or y0 >= height * (1 - _MARGIN)
        out += [(line.strip(), margin) for line in text.splitlines() if line.strip()]
    return out


def _join_bullets(lines: list[str]) -> list[str]:
    out: list[str] = []
    pending = False
    for line in lines:
        if line in _BULLETS:
            pending = True
            continue
        out.append(f"- {line}" if pending else line)
        pending = False
    return out


def _repeated(pages: list[list[tuple[str, bool]]]) -> set[str]:
    """Margin lines on at least half the pages: running headers and footers."""
    if len(pages) < _MIN_PAGES_FOR_REPEATS:
        return set()
    counts = Counter(line for lines in pages for line in {x for x, margin in lines if margin})
    return {line for line, n in counts.items() if n * 2 >= len(pages)}


def extract(data: bytes) -> FileContent:
    hrefs: list[tuple[str, str]] = []
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        pages = [_lines(page) for page in doc]
        for page in doc:
            for link in page.get_links():
                if uri := link.get("uri"):
                    anchor = page.get_textbox(link["from"]).strip() or uri
                    hrefs.append((" ".join(anchor.split()), uri))
        count = doc.page_count

    repeated = _repeated(pages)
    sections = []
    for number, lines in enumerate(pages, start=1):
        kept = [x for x, margin in lines if not (margin and (x in repeated or x == str(number)))]
        if text := "\n".join(_join_bullets(kept)):
            sections.append(Section(label=f"Page {number}", text=text))
    return FileContent(sections=sections, unit="pages", count=count, hrefs=hrefs)
