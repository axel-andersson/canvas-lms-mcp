"""Personal access token auth.

The user generates the token in Canvas under Profile -> Approved Integrations.
It does not expire on its own, so there is nothing to refresh.

Canvas API policy: a personal token is for your own use. An app used by other
people must use OAuth with a developer key (see oauth.py) and must not ask them
to paste their own tokens.
"""

from collections.abc import Generator

import httpx

from canvas_mcp.canvas.auth.base import CanvasAuthError, is_auth_failure


class PersonalTokenAuth(httpx.Auth):
    def __init__(self, token: str) -> None:
        if not token:
            raise CanvasAuthError("CANVAS_TOKEN is empty; set it in the environment or .env")
        self._token = token

    def auth_flow(self, request: httpx.Request) -> Generator[httpx.Request, httpx.Response, None]:
        request.headers["Authorization"] = f"Bearer {self._token}"
        response = yield request
        if is_auth_failure(response):
            raise CanvasAuthError("Canvas rejected CANVAS_TOKEN (invalid, expired or revoked)")
