import httpx
import pytest
from canvas_mcp.canvas.auth import CanvasAuthError, PersonalTokenAuth, make_auth
from canvas_mcp.config import Settings


def _client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler), auth=PersonalTokenAuth("secret"))


def test_sends_bearer_header():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["auth"] = request.headers.get("Authorization")
        return httpx.Response(200, json={})

    _client(handler).get("https://canvas.test/api/v1/users/self")
    assert seen["auth"] == "Bearer secret"


def test_401_with_www_authenticate_raises_auth_error():
    handler = lambda r: httpx.Response(
        401, headers={"WWW-Authenticate": 'Bearer realm="canvas-lms"'}
    )
    with pytest.raises(CanvasAuthError):
        _client(handler).get("https://canvas.test/api/v1/users/self")


def test_401_without_www_authenticate_is_permission_error_not_auth():
    resp = _client(lambda r: httpx.Response(401)).get("https://canvas.test/api/v1/courses/1")
    assert resp.status_code == 401


def test_empty_token_rejected():
    with pytest.raises(CanvasAuthError):
        PersonalTokenAuth("")


def _settings(**kw) -> Settings:
    return Settings(_env_file=None, base_url="https://canvas.test", course_id="1", **kw)


def test_make_auth_selects_strategy():
    assert isinstance(make_auth(_settings(token="t")), PersonalTokenAuth)
    with pytest.raises(NotImplementedError):
        make_auth(_settings(auth="oauth"))
    with pytest.raises(ValueError):
        make_auth(_settings(auth="nope"))


def test_comma_separated_domains_and_empty_values(monkeypatch):
    monkeypatch.setenv("CANVAS_WEB_DENIED_DOMAINS", "a.com, b.org")
    monkeypatch.setenv("CANVAS_TOKEN", "")
    s = _settings()
    assert s.web_denied_domains == ["a.com", "b.org"]
    assert s.token == ""
    monkeypatch.setenv("CANVAS_WEB_DENIED_DOMAINS", "")
    assert _settings().web_denied_domains == []  # empty: the built-in list is used
