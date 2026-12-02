"""Parsing: Canvas HTML patterns seen in real courses, per-type formatting, both renderings."""

from datetime import UTC, datetime

from canvas_mcp.canvas.models import (
    Announcement,
    Assignment,
    Attachment,
    Kind,
    Module,
    ModuleItem,
    Page,
    Ref,
)
from canvas_mcp.parse import ParseContext, for_agent, for_embedding, parse
from canvas_mcp.parse.html import html_to_markdown

CTX = ParseContext(base_url="https://canvas.test", course_id="7", time_zone="Europe/Stockholm")

FILE_LINK = (
    '<a class="instructure_file_link" title="NaiveBayes.pdf" '
    'href="https://canvas.test/courses/7/files/55?verifier=SECRET&amp;wrap=1" '
    'data-api-endpoint="https://canvas.test/api/v1/courses/7/files/55" '
    'data-api-returntype="File">the slides</a>'
)
MATH = (
    '<span class="MathJax_SVG" data-mathml="&lt;math&gt;dup&lt;/math&gt;">'
    '<span class="MJX_Assistive_MathML"><math><mi>α</mi><mo>=</mo><mn>0.1</mn></math>'
    "</span></span>"
)


def test_canvas_file_link_becomes_ref_without_verifier():
    md, links = html_to_markdown(f"<p>See {FILE_LINK}.</p>", CTX)
    assert md == "See [the slides](file:55)."
    assert links[0].ref == Ref(kind=Kind.FILE, id="55")
    assert "SECRET" not in md


def test_page_and_assignment_links_by_path():
    html = '<a href="/courses/7/pages/week-2">notes</a> <a href="/courses/7/assignments/3">hw</a>'
    md, links = html_to_markdown(html, CTX)
    assert md == "[notes](page:week-2) [hw](assignment:3)"
    assert [str(link.ref) for link in links] == ["page:week-2", "assignment:3"]


def test_unserved_and_external_links():
    html = (
        '<a href="https://canvas.test/courses/7/discussion_topics/9?x=1">forum</a> '
        '<a href="https://arxiv.org/abs/1">paper</a>'
    )
    _, (forum, paper) = html_to_markdown(html, CTX)
    assert forum.ref is None and forum.url.endswith("/discussion_topics/9")
    assert forum.note == "discussion, not available"
    assert paper.url == "https://arxiv.org/abs/1" and paper.note is None


def test_math_rendered_once():
    md, _ = html_to_markdown(f"<p>with {MATH} here</p>", CTX)
    assert md == "with $α = 0.1$ here"


def test_image_becomes_file_ref_and_never_shows_src():
    html = (
        '<img src="https://canvas.test/courses/7/files/8/preview?verifier=SECRET" '
        'alt="diagram.png" data-api-endpoint="https://canvas.test/api/v1/courses/7/files/8">'
    )
    md, links = html_to_markdown(html, CTX)
    assert md == "[image: diagram.png](file:8)"
    assert links[0].ref == Ref(kind=Kind.FILE, id="8")
    assert "SECRET" not in md


def test_assignment_header_uses_course_time_zone_and_rubric():
    a = Assignment(
        ref=Ref(kind=Kind.ASSIGNMENT, id="3"),
        title="PA1",
        description_html="<p>Do it</p>",
        due_at=datetime(2026, 11, 14, 22, 59, tzinfo=UTC),
        points=10,
        submission_types=["online_upload"],
    )
    p = parse(a, CTX)
    assert (
        "_Assignment · assignment:3 · due 2026-11-14 23:59 · 10 points · submit: online upload_"
        in p.text
    )
    assert p.metadata["due_at"] == a.due_at


def test_announcement_author_and_attachments_are_links():
    a = Announcement(
        ref=Ref(kind=Kind.ANNOUNCEMENT, id="4"),
        title="Welcome",
        message_html="<p>Hi</p>",
        author="Teacher T",
        attachments=[Attachment(ref=Ref(kind=Kind.FILE, id="5"), name="a.pdf")],
    )
    p = parse(a, CTX)
    assert "by Teacher T" in p.text
    assert "- [a.pdf](file:5)" in p.text
    assert [str(link.ref) for link in p.links] == ["file:5"]


def test_module_lists_items_with_refs():
    m = Module(
        ref=Ref(kind=Kind.MODULE, id="1"),
        name="Week 1",
        items=[
            ModuleItem(title="Intro", type="Page", target=Ref(kind=Kind.PAGE, id="intro")),
            ModuleItem(title="Quiz", type="Quiz", indent=1),
        ],
    )
    p = parse(m, CTX)
    assert "- [Intro](page:intro)" in p.text
    assert "  - Quiz (Quiz, not available)" in p.text


def test_renderings():
    page = Page(
        ref=Ref(kind=Kind.PAGE, id="p"), title="P", body_html=f"<p>{FILE_LINK} {FILE_LINK}</p>"
    )
    p = parse(page, CTX)
    agent = for_agent(p)
    assert agent.endswith('## Links\n\n- file:55 · "the slides" · NaiveBayes.pdf')  # deduplicated
    embed = for_embedding(p)
    assert "file:55" not in embed and "the slides the slides" in embed
