"""Parse a fetched web resource: HTML pages via trafilatura, files via parse/files.

    parsed = parse_web(resource, ctx)

trafilatura keeps the main text and drops navigation, but also drops link tables such
as a textbook's chapter list. So links to files are taken from the raw HTML as well, and
any the text lost are listed in a "Files on this page" section. Links into Canvas
resolve to refs as in course pages; links elsewhere stay URLs.
"""

import re
from pathlib import PurePosixPath
from urllib.parse import unquote, urljoin, urlsplit

import trafilatura
from bs4 import BeautifulSoup
from lxml.html import HtmlElement

from canvas_mcp.canvas.models import Kind, Ref
from canvas_mcp.parse.documents import human_size
from canvas_mcp.parse.files import extractor_for, with_contents
from canvas_mcp.parse.links import resolve
from canvas_mcp.parse.models import Link, ParseContext, Parsed
from canvas_mcp.web.fetch import WebResource
from canvas_mcp.web.policy import normalize

_INLINE = re.compile(r"(?<![!\\])\[([^\[\]]*)\]\(([^)\s]+)\)")
_GENERIC = {"pdf", "pptx", "ppt", "slides", "here", "link", "download", "file", "this"}
_HTML = ("text/html", "application/xhtml")


def is_html(res: WebResource) -> bool:
    mime = (res.content_type or "").lower()
    return mime.startswith(_HTML) or (not mime and res.data.lstrip()[:1] == b"<")


def file_name(url: str) -> str:
    """Last path segment, decoded: what a file link is called."""
    return unquote(PurePosixPath(urlsplit(url).path).name) or urlsplit(url).netloc


_DOCUMENTS = (".pdf", ".pptx")


def looks_like_file(url: str) -> bool:
    """A link to a document (PDF, PPTX), judged by its extension. Code and text links on
    web pages are usually HTML views (GitHub's blob pages), so they don't count."""
    return file_name(url).lower().endswith(_DOCUMENTS)


def _link(href: str, text: str, base: str, ctx: ParseContext) -> Link:
    return resolve(normalize(urljoin(base, href.strip())), text, ctx)


def _file_anchors(soup: BeautifulSoup, base: str) -> list[tuple[str, str]]:
    """(label, absolute url) for each file link. Generic anchors ("pdf") borrow the last
    descriptive anchor before them: "Transformers and Pretraining (pdf)"."""
    out, last_label = [], ""
    for a in soup.find_all("a", href=True):
        text = " ".join(a.get_text(" ", strip=True).split())
        url = normalize(urljoin(base, a["href"].strip()))
        is_generic = not text or text.lower().strip("[]() ") in _GENERIC
        if not is_generic:
            last_label = text
        if looks_like_file(url):
            label = f"{last_label} ({text or 'file'})" if is_generic and last_label else text
            out.append((label or file_name(url), url))
    return out


def _header(title: str, *info: str | None) -> str:
    line = " · ".join(i for i in info if i)
    return f"# {title}\n\n_{line}_"


def _meta(res: WebResource, title: str) -> dict:
    meta = {
        "kind": "web",
        "id": res.url,
        "title": title,
        "url": res.url,
        "host": urlsplit(res.url).netloc,
        "content_type": res.content_type,
        "size": len(res.data),
    }
    if res.final_url != res.url:
        meta["final_url"] = res.final_url
    return meta


def _parse_html(res: WebResource, ctx: ParseContext) -> Parsed:
    base = res.final_url
    tree = _html_tree(res.data)
    text = None
    meta = None

    if tree is not None:
        text = trafilatura.extract(
            tree,
            url=base,
            output_format="markdown",
            include_links=True,
            include_tables=True,
            include_formatting=True,
            favor_recall=True,
        )
        meta = trafilatura.extract_metadata(tree, default_url=base)

    soup = BeautifulSoup(res.data, "html.parser")
    title = (meta.title if meta else None) or (soup.title.string if soup.title else None)
    title = " ".join((title or file_name(res.url)).split())

    links: list[Link] = []

    def rewrite(m: re.Match) -> str:
        link = _link(m[2], m[1], base, ctx)
        links.append(link)
        return f"[{m[1]}]({link.target})"

    body = _INLINE.sub(rewrite, text or "")
    seen = {link.target for link in links}
    files = []
    for label, url in _file_anchors(soup, base):
        if url not in seen:  # one entry per url, first label wins
            seen.add(url)
            files.append((label, url))
    listing = "\n".join(f"- [{label}]({url})" for label, url in files)
    links += [Link(text=label, url=url) for label, url in files]

    blocks = [
        _header(title, "Web page", res.url),
        body or "_No main text found._",
        f"## Files on this page\n\n{listing}" if listing else "",
    ]
    text = "\n\n".join(b for b in blocks if b)
    ref = Ref(kind=Kind.WEB, id=res.url)
    meta = {**_meta(res, title), "html": True}
    return Parsed(ref=ref, title=title, text=text, metadata=meta, links=links)


def _html_tree(data: bytes) -> HtmlElement | None:
    """trafilatura's tree of the page. It returns None for an empty body, plain text or a
    bare fragment (`<p>x</p>`) served as HTML; wrapping those in a document gives a tree.
    None only if even that fails."""
    tree = trafilatura.load_html(data)
    if tree is not None:
        return tree

    return trafilatura.load_html(b"<html><body>" + data + b"</body></html>")


def parse_web(res: WebResource, ctx: ParseContext) -> Parsed:
    if is_html(res):
        return _parse_html(res, ctx)
    name = file_name(res.url)
    extract = extractor_for(name, res.content_type)
    head = _header(name, "Web file", res.url, res.content_type, human_size(len(res.data)))
    base = Parsed(
        ref=Ref(kind=Kind.WEB, id=res.url), title=name, text=head, metadata=_meta(res, name)
    )
    skipped = None if extract else f"unsupported type ({res.content_type or 'unknown'})"
    return with_contents(base, extract, res.data, ctx, skipped)
