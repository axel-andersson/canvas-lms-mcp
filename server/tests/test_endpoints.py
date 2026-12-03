"""Endpoints against a mocked Canvas: validation, pagination, params, error mapping."""

import httpx
import pytest
from canvas_mcp.canvas.auth import PersonalTokenAuth
from canvas_mcp.canvas.endpoints import (
    CanvasSchemaError,
    GetFile,
    GetPage,
    ListAnnouncements,
    ListFiles,
    ListModules,
    ListPages,
)
from canvas_mcp.canvas.http import CanvasHTTP, CanvasUnavailable

BASE = "https://canvas.test"


def make_http(handler) -> CanvasHTTP:
    return CanvasHTTP(BASE, PersonalTokenAuth("secret"), transport=httpx.MockTransport(handler))


def test_get_page_validates_into_schema():
    def handler(req):
        assert req.url.path == "/api/v1/courses/7/pages/syllabus"
        return httpx.Response(
            200,
            json={"page_id": 1, "url": "syllabus", "title": "S", "body": "<p>x</p>", "extra": 1},
        )

    page = GetPage(make_http(handler))(course_id=7, page_url="syllabus")
    assert (page.page_id, page.title, page.locked_for_user) == (1, "S", False)


def test_schema_mismatch_raises():
    http = make_http(lambda req: httpx.Response(200, json={"url": "x"}))
    with pytest.raises(CanvasSchemaError, match="GetPage"):
        GetPage(http)(course_id=7, page_url="x")


def test_missing_path_param_raises_type_error():
    with pytest.raises(TypeError, match="page_url"):
        GetPage(make_http(lambda req: httpx.Response(200)))(course_id=7)


def test_list_follows_pagination_and_sends_defaults():
    seen = []

    def handler(req):
        seen.append(req.url)
        if "page=2" in str(req.url):
            return httpx.Response(200, json=[{"id": 2, "name": "B"}])
        nxt = f'<{BASE}/api/v1/courses/7/modules?page=2>; rel="next"'
        return httpx.Response(200, json=[{"id": 1, "name": "A"}], headers={"Link": nxt})

    modules = ListModules(make_http(handler))(course_id=7)
    assert [m.name for m in modules] == ["A", "B"]
    assert seen[0].params.get_list("include[]") == ["items", "content_details"]


def test_announcements_scope_to_course_and_all_time():
    def handler(req):
        assert req.url.params["context_codes[]"] == "course_7"
        assert req.url.params["start_date"] == "1970-01-01"
        assert req.url.params["end_date"] == "2100-01-01"
        return httpx.Response(200, json=[{"id": 3, "title": "Welcome", "user_name": "Someone"}])

    (ann,) = ListAnnouncements(make_http(handler))(course_id=7)
    assert ann.title == "Welcome" and not hasattr(ann, "user_name")


def test_file_alias_and_verifier_hidden_from_repr():
    def handler(req):
        body = {
            "id": 5,
            "display_name": "a.pdf",
            "content-type": "application/pdf",
            "url": f"{BASE}/files/5?verifier=SECRET",
        }
        return httpx.Response(200, json=body)

    f = GetFile(make_http(handler))(course_id=7, file_id=5)
    assert f.content_type == "application/pdf"
    assert "SECRET" not in repr(f)


def test_forbidden_list_raises_unavailable():
    body = {
        "status": "unauthorized",
        "errors": [{"message": "user not authorized to perform that action"}],
    }
    with pytest.raises(CanvasUnavailable):
        ListFiles(make_http(lambda req: httpx.Response(403, json=body)))(course_id=7)


def test_disabled_tab_raises_unavailable():
    body = {"message": "That page has been disabled for this course"}
    with pytest.raises(CanvasUnavailable):
        ListPages(make_http(lambda req: httpx.Response(404, json=body)))(course_id=7)


def test_plain_404_is_not_unavailable():
    http = make_http(lambda req: httpx.Response(404, json={"message": "page not found"}))
    with pytest.raises(httpx.HTTPStatusError):
        GetPage(http)(course_id=7, page_url="gone")


def test_download_redirect_drops_token_on_other_host():
    seen = {}

    def handler(req):
        if req.url.host == "canvas.test":
            seen["canvas"] = req.headers.get("Authorization")
            return httpx.Response(302, headers={"Location": "https://files.example/signed"})
        seen["storage"] = req.headers.get("Authorization")
        return httpx.Response(200, content=b"pdf")

    data = make_http(handler).download(f"{BASE}/courses/7/files/5/download")
    assert data == b"pdf"
    assert seen == {"canvas": "Bearer secret", "storage": None}
