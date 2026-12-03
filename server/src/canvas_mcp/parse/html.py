"""Canvas HTML -> Markdown, collecting links.

The soup is rewritten first (links to refs, images to file refs, math to text), then
markdownify does the formatting. Canvas URLs never reach the output with a verifier.
"""

import re

from bs4 import BeautifulSoup, NavigableString
from markdownify import MarkdownConverter

from canvas_mcp.parse.links import resolve
from canvas_mcp.parse.models import Link, ParseContext

_CONVERTER = MarkdownConverter(heading_style="ATX", bullets="-", escape_underscores=False)
_BLANK_LINES = re.compile(r"\n{3,}")


def _math(soup: BeautifulSoup) -> None:
    """MathJax output keeps a MathML copy; render each formula once as $text$."""
    for math in soup.find_all("math"):
        text = " ".join(math.get_text(" ", strip=True).split())
        holder = math.find_parent(class_="MathJax_SVG") or math
        holder.replace_with(NavigableString(f"${text}$"))
    for img in soup.find_all("img", class_="equation_image"):  # Canvas equation editor
        latex = img.get("data-equation-content") or img.get("alt") or ""
        img.replace_with(NavigableString(f"${latex}$"))


def _images(soup: BeautifulSoup, ctx: ParseContext, links: list[Link]) -> None:
    """Images become a link to their file (never the src, which carries a verifier)."""
    for img in soup.find_all("img"):
        alt = (img.get("alt") or "image").strip()
        link = resolve(img.get("src"), alt, ctx, img.get("data-api-endpoint"))
        if link.ref:
            links.append(link)
            img.replace_with(NavigableString(f"[image: {alt}]({link.ref})"))
        else:
            img.replace_with(NavigableString(f"[image: {alt}]"))


def _anchors(soup: BeautifulSoup, ctx: ParseContext, links: list[Link]) -> None:
    for a in soup.find_all("a"):
        text = " ".join(a.get_text(" ", strip=True).split())
        link = resolve(a.get("href"), text, ctx, a.get("data-api-endpoint"))
        if (title := (a.get("title") or "").strip()) and title != text:
            link = link.model_copy(update={"title": title})
        if not link.target:
            a.unwrap()
            continue
        links.append(link)
        new = soup.new_tag("a", href=link.target)  # drops title, class, data-*
        new.extend(list(a.contents))
        a.replace_with(new)


def html_to_markdown(html: str | None, ctx: ParseContext) -> tuple[str, list[Link]]:
    """Returns Markdown and the links in order of appearance (duplicates kept)."""
    if not html:
        return "", []
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style"]):
        tag.decompose()
    links: list[Link] = []
    _math(soup)
    _images(soup, ctx, links)
    _anchors(soup, ctx, links)
    text = _CONVERTER.convert_soup(soup).replace("\xa0", " ")
    return _BLANK_LINES.sub("\n\n", text).strip(), links
