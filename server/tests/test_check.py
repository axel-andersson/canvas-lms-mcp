"""`canvas-mcp check` against a mocked student view: file and page lists blocked, singles fine."""

import json

import httpx
from canvas_mcp.canvas.auth import PersonalTokenAuth
from canvas_mcp.canvas.check import Checker
from canvas_mcp.canvas.http import CanvasHTTP

C = "/api/v1/courses/7"
FILE = {
    "id": 5,
    "display_name": "a.pdf",
    "url": "https://canvas.test/files/5/download?verifier=S",
    "html": '<a href="/files/5/download?verifier=S">a</a>',  # verifier inside a quoted attribute
}
ROUTES = {
    C: {"id": 7, "name": "NLP"},
    f"{C}/tabs": [{"id": "modules", "label": "Modules"}],
    f"{C}/modules": [
        {
            "id": 1,
            "name": "Week 1",
            "items": [
                {"id": 10, "module_id": 1, "title": "Intro", "type": "Page", "page_url": "intro"},
                {"id": 11, "module_id": 1, "title": "Slides", "type": "File", "content_id": 5},
            ],
        }
    ],
    f"{C}/modules/1": {"id": 1, "name": "Week 1"},
    f"{C}/modules/1/items": [{"id": 10, "module_id": 1, "title": "Intro", "type": "Page"}],
    f"{C}/modules/1/items/10": {"id": 10, "module_id": 1, "title": "Intro", "type": "Page"},
    f"{C}/pages/intro": {"page_id": 2, "url": "intro", "title": "Intro"},
    f"{C}/files/5": FILE,
    "/api/v1/files/5": FILE,
    "/files/5/download": b"pdf",
    f"{C}/folders": [],
    f"{C}/assignments": [],
    f"{C}/assignment_groups": [],
    "/api/v1/announcements": [{"id": 3, "title": "Welcome"}],
    f"{C}/discussion_topics/3": {"id": 3, "title": "Welcome"},
}


def handler(req: httpx.Request) -> httpx.Response:
    path = req.url.path
    if path == f"{C}/files":
        return httpx.Response(403, json={"status": "unauthorized"})
    if path == f"{C}/pages":
        return httpx.Response(404, json={"message": "That page has been disabled for this course"})
    if path not in ROUTES:
        return httpx.Response(404, json={"message": "not found"})
    body = ROUTES[path]
    return (
        httpx.Response(200, content=body)
        if isinstance(body, bytes)
        else httpx.Response(200, json=body)
    )


def test_check_reports_blocked_lists_and_discovers_ids_via_modules():
    http = CanvasHTTP(
        "https://canvas.test", PersonalTokenAuth("t"), transport=httpx.MockTransport(handler)
    )
    checker = Checker(http, "7")
    checker.run()
    status = {r.name: r.status for r in checker.results}

    assert status["ListFiles"] == "unavailable"
    assert status["ListPages"] == "unavailable"
    assert status["GetPage"] == "ok"  # slug found via module item
    assert status["GetFile"] == "ok"  # id found via module item
    assert status["download"] == "ok"
    assert status["GetAssignment"] == "skipped"
    assert status["GetFrontPage"] == "missing"
    assert all("verifier" not in r.detail for r in checker.results)


def test_dump_writes_raw_json_and_index(tmp_path):
    from canvas_mcp.canvas.dump import write_dump

    http = CanvasHTTP(
        "https://canvas.test", PersonalTokenAuth("t"), transport=httpx.MockTransport(handler)
    )
    checker = Checker(http, "7")
    checker.run()
    index = write_dump(checker.results, tmp_path, "Course 7").read_text()

    assert "| ListFiles | unavailable |" in index
    raw = (tmp_path / "GetFile.json").read_text()
    assert "verifier=REDACTED" in raw and "verifier=S" not in raw
    json.loads(raw)  # redaction must keep the JSON valid
    assert not (tmp_path / "ListFiles.json").exists()
