"""Walking a course: entry points may be hidden, links lead to the rest."""

from canvas_mcp.canvas.models import File, Kind, Page, Ref
from canvas_mcp.export import write_formatted
from canvas_mcp.walk import walk
from fakes import FakeCourse


def _page(slug: str, body: str = "", front: bool = False) -> Page:
    return Page(ref=Ref(kind=Kind.PAGE, id=slug), title=slug, body_html=body, front_page=front)


def make_course() -> FakeCourse:
    home = _page("home", '<a href="/courses/1/pages/deep">deep</a> <a href="/files/9">f</a>', True)
    deep = _page("deep", '<a href="/courses/1/pages/missing">gone</a>')
    f = File(ref=Ref(kind=Kind.FILE, id="9"), name="notes.pdf")
    return FakeCourse(pages=[home, deep], files={"9": (f, b"")}, hidden={"pages", "files"})


def test_walk_follows_links_past_hidden_lists():
    entries, visits = walk(make_course(), "https://canvas.test")
    status = {e.name: e.status for e in entries}
    assert status["pages"] == "not available" and status["front page"] == "ok"

    by_ref = {str(v.ref): v for v in visits}
    assert by_ref["page:deep"].parsed is not None  # reached only through a link
    assert by_ref["file:9"].found_via == "page:home"
    assert by_ref["page:missing"].error.startswith("NotFound")


def test_formatted_dump(tmp_path):
    entries, visits = walk(make_course(), "https://canvas.test")
    index = write_formatted(entries, visits, tmp_path).read_text()
    assert "- pages: not available" in index
    home = (tmp_path / "page" / "home.md").read_text()
    assert home.startswith("---\nkind: page\n")
    assert "## Links" in home and "- page:deep" in home
    assert (tmp_path / "course.md").exists()
