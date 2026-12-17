"""External pages: polite fetching, parsing HTML and files, and what the walk follows."""

from collections import Counter

import httpx
import pymupdf
import pytest
from canvas_mcp.canvas import NotAvailable, NotFound
from canvas_mcp.canvas.models import Kind, Page, Ref
from canvas_mcp.parse import ParseContext, for_agent
from canvas_mcp.parse.web import parse_web
from canvas_mcp.walk import walk
from canvas_mcp.web import WebFetcher, WebResource, deny_reason
from fakes import FakeCourse

CTX = ParseContext(base_url="https://canvas.test", course_id="1")  # FakeCourse id
MB = 1024 * 1024

BOOK = """<html><head><title>The Book</title></head><body>
<nav><a href="/">Home</a></nav>
<p>This is the online draft of a textbook about language processing. Chapters are
free to read, and the slides may be used in classes. Comments are very welcome, and
the authors are grateful for every report of a typo or bug that readers send in.</p>
<p>Hand in exercises <a href="https://canvas.test/courses/1/assignments/9">in Canvas</a>.</p>
<table><tr><td><a href="1.pdf">Introduction</a></td>
<td>[<a href="slides/intro.pptx">pptx</a>] [<a href="slides/intro.pdf">pdf</a>]</td></tr>
<tr><td><a href="https://other.test/paper.pdf">A paper</a></td></tr></table>
<footer><a href="2.pdf">Chapter two</a> [<a href="slides/two.pdf">pdf</a>]</footer>
</body></html>"""


def _pdf(text: str) -> bytes:
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), text)
    return doc.tobytes()


class Site:
    """A fake internet. `hits` counts requests per URL."""

    def __init__(self) -> None:
        self.hits: Counter[str] = Counter()

    def __call__(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        self.hits[url] = self.hits[url] + 1
        assert "authorization" not in request.headers  # never Canvas credentials
        pdf = {"content-type": "application/pdf"}
        routes = {
            "https://book.test/robots.txt": (200, {}, b"User-agent: *\nDisallow: /private/"),
            "https://book.test/slp/": (200, {"content-type": "text/html"}, BOOK.encode()),
            "https://book.test/slp/1.pdf": (200, pdf, _pdf("Chapter one")),
            "https://book.test/slp/slides/intro.pdf": (200, pdf, _pdf("Slides")),
            "https://book.test/big.pdf": (200, {**pdf, "content-length": str(30 * MB)}, b""),
        }
        if url == "https://book.test/locked":
            return httpx.Response(302, headers={"location": "https://idp.uni.test/login?x=1"})
        if url in routes:
            status, headers, body = routes[url]
            return httpx.Response(status, headers=headers, content=body)
        return httpx.Response(404)


def make_fetcher(site: Site, cache=None) -> WebFetcher:
    return WebFetcher(20 * MB, cache, min_delay=0, transport=httpx.MockTransport(site))


def test_fetch_caches_and_respects_robots_size_and_login(tmp_path):
    site = Site()
    web = make_fetcher(site, tmp_path)
    assert web.fetch("https://book.test/slp/1.pdf#page=3").url == "https://book.test/slp/1.pdf"
    make_fetcher(site, tmp_path).fetch("https://book.test/slp/1.pdf")  # new fetcher, same cache
    assert site.hits["https://book.test/slp/1.pdf"] == 1
    with pytest.raises(NotAvailable, match="robots"):
        web.fetch("https://book.test/private/notes.pdf")
    with pytest.raises(NotAvailable, match="too large"):
        web.fetch("https://book.test/big.pdf")
    with pytest.raises(NotAvailable, match="login"):
        web.fetch("https://book.test/locked")
    with pytest.raises(NotFound):
        web.fetch("https://book.test/gone")
    with pytest.raises(NotAvailable, match="denied"):
        web.fetch("https://www.youtube.com/watch?v=1")
    assert "https://www.youtube.com/watch?v=1" not in site.hits


def test_deny_reason():
    assert deny_reason("https://youtu.be/x") == "denied domain (youtu.be)"
    assert deny_reason("mailto:a@b.c").startswith("not a web URL")
    assert deny_reason("https://web.stanford.edu/~jurafsky/slp3/") is None


def test_html_page_lists_files_the_text_dropped():
    parsed = parse_web(make_fetcher(Site()).fetch("https://book.test/slp/"), CTX)
    assert parsed.ref == Ref(kind=Kind.WEB, id="https://book.test/slp/")
    assert parsed.title == "The Book"
    assert "online draft of a textbook" in parsed.text
    assert "[in Canvas](assignment:9)" in parsed.text  # Canvas links become refs
    assert "[pptx](https://book.test/slp/slides/intro.pptx)" in parsed.text  # kept in text
    files = parsed.text.split("## Files on this page")[1]  # the footer was dropped
    assert files.strip().splitlines() == [
        "- [Chapter two](https://book.test/slp/2.pdf)",
        "- [Chapter two (pdf)](https://book.test/slp/slides/two.pdf)",
    ]
    assert "web:" not in for_agent(parsed)  # external links are listed as URLs


def test_web_pdf_is_parsed_like_a_course_file():
    parsed = parse_web(make_fetcher(Site()).fetch("https://book.test/slp/1.pdf"), CTX)
    assert parsed.title == "1.pdf"
    assert "## Page 1\n\nChapter one" in parsed.text
    assert parsed.metadata["pages"] == 1


def test_walk_follows_one_hop_then_same_host_files_only():
    links = (
        '<a href="https://book.test/slp/">book</a> <a href="https://youtu.be/x">video</a>'
        ' <a href="https://book.test/locked">locked</a>'
    )
    home = Page(ref=Ref(kind=Kind.PAGE, id="home"), title="home", body_html=links, front_page=True)
    site = Site()
    _, visits = walk(FakeCourse(pages=[home]), "https://canvas.test", web=make_fetcher(site))
    by_ref = {str(v.ref): v for v in visits}

    assert by_ref["web:https://book.test/slp/"].found_via == "page:home"
    pdf = by_ref["web:https://book.test/slp/1.pdf"]
    assert pdf.found_via == "web:https://book.test/slp/" and "Chapter one" in pdf.parsed.text
    assert "web:https://book.test/slp/slides/intro.pptx" in by_ref  # 404 here, but tried
    assert "web:https://other.test/paper.pdf" not in by_ref  # other host: not followed
    assert "web:https://youtu.be/x" not in by_ref  # denied: never queued
    assert "requires login" in by_ref["web:https://book.test/locked"].error
    assert by_ref["assignment:9"].found_via == "web:https://book.test/slp/"
    # course items come before external ones
    order = list(by_ref)
    assert order.index("assignment:9") > order.index("web:https://book.test/slp/")
    assert order.index("page:home") < order.index("web:https://book.test/slp/")


def test_walk_without_fetcher_stays_in_canvas():
    home = Page(
        ref=Ref(kind=Kind.PAGE, id="home"),
        title="home",
        body_html='<a href="https://book.test/slp/">book</a>',
        front_page=True,
    )
    _, visits = walk(FakeCourse(pages=[home]), "https://canvas.test")
    assert all(v.ref is None or v.ref.kind is not Kind.WEB for v in visits)


@pytest.mark.parametrize(
    "data", [b"", b"   ", b"plain text, no tags", b"<p>A bare fragment about tokenisers.</p>"]
)
def test_html_without_a_document_does_not_crash(data: bytes) -> None:
    url = "https://example.org/odd"
    res = WebResource(url=url, final_url=url, content_type="text/html", data=data)

    parsed = parse_web(res, ParseContext(base_url="https://canvas.test", course_id="1"))

    assert parsed.ref == Ref(kind=Kind.WEB, id=url)


def test_a_bare_fragment_keeps_its_text() -> None:
    url = "https://example.org/fragment"
    data = b"<p>A bare fragment about tokenisers, long enough to count as text.</p>"
    res = WebResource(url=url, final_url=url, content_type="text/html", data=data)

    parsed = parse_web(res, ParseContext(base_url="https://canvas.test", course_id="1"))

    assert "tokenisers" in parsed.text
