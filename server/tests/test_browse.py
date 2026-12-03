"""Browse tools: overview, lists, opening refs and URLs, the web allowlist, paging."""

import asyncio

import pymupdf
from canvas_mcp.canvas.models import Course, File, Module, ModuleItem, Page, Ref
from canvas_mcp.config import Settings
from canvas_mcp.parse.sections import split_parts
from canvas_mcp.tools import register_tools
from canvas_mcp.tools.browse.browser import Browser
from canvas_mcp.tools.browse.paging import parse_spec
from canvas_mcp.tools.session import Session
from fakes import FakeCourse
from mcp.server.mcpserver import MCPServer
from test_web import Site, make_fetcher

BASE = "https://canvas.test"


def _pdf(pages: int, chars: int = 600) -> bytes:
    doc = pymupdf.open()
    for n in range(1, pages + 1):
        page = doc.new_page()
        words = " ".join(f"word{n}" for _ in range(chars // 7))
        page.insert_textbox(pymupdf.Rect(72, 72, 520, 760), f"Topic {n}. {words}")
    return doc.tobytes()


def _course(**kw) -> FakeCourse:
    home = Page(
        ref=Ref.parse("page:home"),
        title="Home",
        front_page=True,
        body_html='<p>Read <a href="https://book.test/slp/">the book</a> and '
        '<a href="/courses/1/pages/week-1">week 1</a>.</p>',
    )
    week = Page(ref=Ref.parse("page:week-1"), title="Week 1", body_html="<p>Tokens.</p>")
    module = Module(
        ref=Ref.parse("module:5"),
        name="Week 1",
        items=[
            ModuleItem(title="Week 1", type="Page", target=week.ref),
            ModuleItem(title="Paper", type="ExternalUrl", external_url="https://other.test/p"),
        ],
    )
    data = _pdf(30)
    lecture = File(
        ref=Ref.parse("file:7"), name="lecture.pdf", content_type="application/pdf", size=len(data)
    )
    return FakeCourse(
        pages=[home, week],
        modules=[module],
        files={"7": (lecture, data)},
        **kw,
    )


def _browser(course: FakeCourse | None = None, web=True, max_chars: int = 4000) -> Browser:
    fetcher = make_fetcher(Site()) if web else None
    return Browser(Session(course or _course(), BASE, fetcher), 20 * 1024 * 1024, max_chars)


def test_overview_shows_syllabus_front_page_and_lists():
    course = _course(hidden={"files"})
    course.get_course = lambda: Course(id="1", name="NLP", syllabus_html="<p>Welcome</p>")
    out = _browser(course).overview()
    assert "# NLP" in out and "Welcome" in out
    assert "**Front page** (page:home)" in out and "page:week-1" in out
    assert "- modules: 1" in out and "- files: not available" in out


def test_list_items():
    b = _browser(_course(hidden={"pages"}))
    modules = b.list_items("modules")
    assert "## Week 1" in modules and "[Week 1](page:week-1)" in modules
    assert "not available to students" in b.list_items("pages")
    assert "[lecture.pdf](file:7)" in b.list_items("files")
    assert "None" in b.list_items("assignments")
    assert "Unknown kind" in b.list_items("quizzes")


def test_open_refs_and_canvas_urls():
    b = _browser()
    assert "Tokens." in b.open("page:week-1")
    assert "Tokens." in b.open(f"{BASE}/courses/1/pages/week-1?verifier=SECRET")
    assert "not available" in b.open(f"{BASE}/courses/1/quizzes/3")
    assert "Not a ref" in b.open("week-1")
    assert "Could not open page:nope: NotFound" in b.open("page:nope")
    assert b.open("course").startswith("# Fake course")


def test_web_opens_only_when_linked():
    b = _browser()
    assert "not linked" in b.open("https://book.test/slp/")
    b.open("page:home")  # links to the book
    book = b.open("https://book.test/slp/#ch1")
    assert "Introduction" in book
    assert "Chapter one" in b.open("web:https://book.test/slp/1.pdf")  # a file on that page
    assert "not linked" in b.open("https://other.test/paper.pdf")  # other host: not followed
    b.list_items("modules")  # module item links to other.test/p
    assert "https://other.test/p" in b._s.linked


def test_web_disabled():
    b = _browser(web=False)
    b.open("page:home")
    assert "not enabled" in b.open("https://book.test/slp/")


def test_long_file_outline_then_pages():
    b = _browser(max_chars=4000)
    first = b.open("file:7")
    assert "Long item: 30 pages" in first and "## Outline" in first
    assert "- Page 30" in first and "## Page 1" in first and "## Page 30\n" not in first
    assert 'open("file:7", pages="' in first
    part = b.open("file:7", pages="12-13")
    assert "## Page 12" in part and "## Page 13" in part and "## Page 11" not in part
    assert "Showing pages 12-13 of 1-30" in part
    capped = b.open("file:7", pages="1-30")
    assert "Stopped at the size limit" in capped
    assert "No pages 40" in b.open("file:7", pages="40")
    assert "Invalid pages" in b.open("file:7", pages="x")


def test_long_text_without_pages_is_split_into_sections():
    text = "# T\n\n_Page_\n\n" + "\n\n".join(f"## S{i}\n\n" + "para. " * 300 for i in range(4))
    head, parts, unit = split_parts(text, 1000)
    assert unit == "section" and head.startswith("# T")
    assert parts[0].label == "S0" and parts[1].label == "S0 (cont.)"
    assert [p.number for p in parts] == list(range(1, len(parts) + 1))


def test_parse_spec():
    assert parse_spec("3") == [3]
    assert parse_spec("1, 4,7-9") == [1, 4, 7, 8, 9]


def test_open_callable_over_mcp():
    mcp = MCPServer("t")
    settings = Settings(_env_file=None, base_url=BASE, course_id="1")
    register_tools(mcp, settings, _course())
    result = asyncio.run(mcp.call_tool("open", {"ref": "page:week-1"}))
    assert "Tokens." in str(result)
