"""Low-level Canvas REST client: auth, pagination, rate limiting. Knows HTTP, not courses."""

from collections.abc import Iterator
from typing import Any

import httpx


class CanvasHTTP:
    def __init__(self, base_url: str, token: str, timeout: float = 30.0) -> None:
        self._client = httpx.Client(
            base_url=f"{base_url.rstrip('/')}/api/v1",
            headers={"Authorization": f"Bearer {token}"},
            timeout=timeout,
            follow_redirects=True,
        )

    def get(self, path: str, **params: Any) -> Any:
        resp = self._client.get(path, params=params)
        resp.raise_for_status()
        return resp.json()

    def get_paginated(self, path: str, **params: Any) -> Iterator[dict]:
        """Follows Canvas `Link: rel="next"` headers."""
        url: str | None = path
        params = {"per_page": 100, **params}
        while url:
            resp = self._client.get(url, params=params)
            resp.raise_for_status()
            yield from resp.json()
            url = resp.links.get("next", {}).get("url")
            params = {}  # next URL already carries the query

    def download(self, url: str) -> bytes:
        resp = self._client.get(url)
        resp.raise_for_status()
        return resp.content

    # TODO: handle 403 rate limiting (X-Rate-Limit-Remaining) with backoff
