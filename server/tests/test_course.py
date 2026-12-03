"""CanvasCourse against a mocked Canvas: mapping, refs, fallbacks, error translation."""

import httpx
import pytest
from canvas_mcp.canvas import NotAvailable, NotFound, get_item
from canvas_mcp.canvas.auth import PersonalTokenAuth
from canvas_mcp.canvas.course import CanvasCourse
from canvas_mcp.canvas.http import CanvasHTTP
from canvas_mcp.canvas.models import Kind, Ref

BASE = "https://canvas.test"
C = "/api/v1/courses/7"
FILE = {
    "id": 5,
    "display_name": "slides.pdf",
    "content-type": "application/pdf",
    "url": f"{BASE}/files/5/download?verifier=S",
}
ROUTES: dict[str, object] = {
    C: {"id": 7, "name": "NLP\xa0 course", "syllabus_body": "<p>syl</p>"},
    f"{C}/tabs": [
        {"id": "modules", "label": "Modules", "position": 2},
        {"id": "home", "label": "Home", "position": 1},
    ],
    f"{C}/modules": [
        {
            "id": 1,
            "name": "Week 1",
            "items": [
                {"id": 10, "module_id": 1, "title": "Intro", "type": "Page", "page_url": "intro"},
                {"id": 11, "module_id": 1, "title": "Slides", "type": "File", "content_id": 5},
                {"id": 12, "module_id": 1, "title": "Quiz 1", "type": "Quiz", "content_id": 9},
            ],
        },
        {"id": 2, "name": "Week 2"},  # large module: items omitted
    ],
    f"{C}/modules/2/items": [
        {"id": 20, "module_id": 2, "title": "HW", "type": "Assignment", "content_id": 3}
    ],
    f"{C}/pages/intro": {
        "page_id": 2,
        "url": "intro",
        "title": "Intro",
        "body": "<p>hi</p>",
        "last_edited_by": {"display_name": "Teacher T", "id": 99},
    },
    f"{C}/files/5": FILE,
    "/files/5/download": b"%PDF",
    "/api/v1/files/6": {**FILE, "id": 6},
    "/api/v1/announcements": [
        {
            "id": 3,
            "title": "Welcome",
            "message": "<p>x</p>",
            "author": {"display_name": "Teacher T", "id": 99},
            "locked_for_user": True,  # Canvas: closed for comments
            "lock_explanation": "This topic is closed for comments.",
            "attachments": [{"id": 5, "display_name": "slides.pdf", "url": "u?verifier=S"}],
        }
    ],
}


def handler(req: httpx.Request) -> httpx.Response:
    path = req.url.path
    if path == f"{C}/files":
        return httpx.Response(403, json={"status": "unauthorized"})
    if path == f"{C}/front_page":
        return httpx.Response(404, json={"message": "No front page has been set"})
    if path not in ROUTES:
        return httpx.Response(404, json={"errors": [{"message": "not found"}]})
    body = ROUTES[path]
    if isinstance(body, bytes):
        return httpx.Response(200, content=body)
    return httpx.Response(200, json=body)


@pytest.fixture
def course() -> CanvasCourse:
    http = CanvasHTTP(BASE, PersonalTokenAuth("t"), transport=httpx.MockTransport(handler))
    return CanvasCourse(http, "7", web_url=BASE)


def test_ref_roundtrip():
    assert str(Ref.parse("page:week-2")) == "page:week-2"
    assert Ref.parse("file:5").kind is Kind.FILE
    with pytest.raises(ValueError):
        Ref.parse("quiz:1")


def test_course_cleans_names_and_orders_sections(course):
    c = course.get_course()
    assert c.name == "NLP course"
    assert c.sections == ["home", "modules"]


def test_modules_map_items_to_refs_and_fetch_omitted_items(course):
    week1, week2 = course.list_modules()
    targets = [str(i.target) if i.target else None for i in week1.items]
    assert targets == ["page:intro", "file:5", None]  # quizzes are not served
    assert [str(i.target) for i in week2.items] == ["assignment:3"]


def test_page_keeps_html_and_author(course):
    page = course.get_page("intro")
    assert page.body_html == "<p>hi</p>"
    assert page.author == "Teacher T"


def test_hidden_list_raises_not_available(course):
    with pytest.raises(NotAvailable):
        course.list_files()


def test_missing_front_page_is_none(course):
    assert course.get_front_page() is None


def test_file_falls_back_to_any_context_and_hides_verifier(course):
    f = course.get_file("6")
    assert f.ref == Ref(kind=Kind.FILE, id="6")
    assert "verifier" not in f.model_dump_json()
    assert course.read_file("5") == b"%PDF"


def test_unknown_item_raises_not_found(course):
    with pytest.raises(NotFound):
        course.get_page("nope")


def test_announcement_author_and_attachments(course):
    (a,) = course.list_announcements()
    assert a.author == "Teacher T"
    assert not a.locked and a.lock_explanation is None  # comments closed is not a content lock
    assert [str(x.ref) for x in a.attachments] == ["file:5"]
    assert "verifier" not in a.model_dump_json()


def test_get_item_dispatches_on_ref(course):
    assert get_item(course, Ref.parse("page:intro")).title == "Intro"
