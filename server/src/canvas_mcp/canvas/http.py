"""Low-level Canvas REST client: pagination, error mapping. Knows HTTP, not courses.

Authentication is injected as an httpx.Auth (see canvas/auth/).
"""

from collections.abc import Iterator
from typing import Any

import httpx

_DISABLED = "That page has been disabled for this course"


class CanvasUnavailable(RuntimeError):
    """The caller may not use this endpoint, e.g. a list whose course tab is hidden.

    Expected for students; fall back to fetching single objects found via modules or links.
    """


def _check(resp: httpx.Response) -> None:
    if resp.status_code == 403 and "Rate Limit Exceeded" not in resp.text:
        raise CanvasUnavailable(f"403 for {resp.request.url.path}")
    if resp.status_code == 404 and _DISABLED in resp.text:
        raise CanvasUnavailable(f"{resp.request.url.path}: {_DISABLED}")
    resp.raise_for_status()


class CanvasHTTP:
    def __init__(
        self,
        base_url: str,
        auth: httpx.Auth,
        timeout: float = 30.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._client = httpx.Client(
            base_url=f"{base_url.rstrip('/')}/api/v1",
            auth=auth,
            timeout=timeout,
            follow_redirects=True,  # httpx drops Authorization on cross-host redirects
            transport=transport,
        )

    def get(self, path: str, **params: Any) -> Any:
        resp = self._client.get(path, params=params)
        _check(resp)
        return resp.json()

    def get_paginated(self, path: str, **params: Any) -> Iterator[dict]:
        """Follows Canvas `Link: rel="next"` headers."""
        url: str | None = path
        query: dict[str, Any] | None = {"per_page": 100, **params}
        while url:
            resp = self._client.get(url, params=query)
            _check(resp)
            yield from resp.json()
            url = resp.links.get("next", {}).get("url")
            query = None  # next URL carries the query; params={} would wipe it (httpx 0.28)

    def download(self, url: str) -> bytes:
        resp = self._client.get(url)
        _check(resp)
        return resp.content

    # TODO: back off on rate limiting (429, or 403 "Rate Limit Exceeded"; see X-Rate-Limit-Remaining)
