"""WebFetcher: anonymous, polite, size-capped HTTP GET with an on-disk cache."""

import re
import time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import httpx
from pydantic import BaseModel, ConfigDict, Field

from canvas_mcp.canvas.base import NotAvailable, NotFound
from canvas_mcp.web.cache import DiskCache
from canvas_mcp.web.policy import DEFAULT_DENIED, deny_reason, normalize

USER_AGENT = "canvas-mcp/0.1 (reads pages linked from a course; respects robots.txt)"

# A redirect landing here means the content needs a login we don't have
_LOGIN = re.compile(
    r"(^|[/.])(login|signin|sign-in|sign_in|sso|idp|cas|saml)([/.?]|$)", re.IGNORECASE
)


class WebResource(BaseModel):
    """One fetched URL, as fetched."""

    model_config = ConfigDict(frozen=True)

    url: str  # as requested (normalized): this is the item's identity
    final_url: str  # after redirects: relative links resolve against this
    content_type: str | None = None
    data: bytes = Field(repr=False)


class WebFetcher:
    def __init__(
        self,
        max_bytes: int,
        cache_dir: Path | None = None,
        denied: tuple[str, ...] | list[str] = DEFAULT_DENIED,
        min_delay: float = 1.0,
        timeout: float = 20.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._max_bytes = max_bytes
        self._cache = DiskCache(cache_dir) if cache_dir else None
        self._denied = denied
        self._min_delay = min_delay
        self._client = httpx.Client(  # no auth: never Canvas credentials
            headers={"User-Agent": USER_AGENT},
            timeout=timeout,
            follow_redirects=True,
            transport=transport,
        )
        self._robots: dict[str, RobotFileParser] = {}
        self._last: dict[str, float] = {}

    def deny_reason(self, url: str) -> str | None:
        return deny_reason(url, self._denied)

    def fetch(self, url: str) -> WebResource:
        url = normalize(url)
        if reason := self.deny_reason(url):
            raise NotAvailable(f"{url}: {reason}")
        if self._cache and (hit := self._cache.get(url)):
            meta, data = hit
            return WebResource(
                url=url, final_url=meta["final_url"], content_type=meta["content_type"], data=data
            )
        if not self._allowed(url):
            raise NotAvailable(f"{url}: disallowed by robots.txt")
        resource = self._get(url)
        if self._cache:
            meta = {"url": url, "final_url": resource.final_url}
            self._cache.put(url, {**meta, "content_type": resource.content_type}, resource.data)
        return resource

    # politeness

    def _wait(self, host: str) -> None:
        delay = self._last.get(host, 0.0) + self._min_delay - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        self._last[host] = time.monotonic()

    def _allowed(self, url: str) -> bool:
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        if origin not in self._robots:
            parser = RobotFileParser()
            try:
                self._wait(parts.netloc)
                resp = self._client.get(f"{origin}/robots.txt")
                if resp.status_code in (401, 403):
                    parser.disallow_all = True
                elif resp.status_code < 400:
                    parser.parse(resp.text.splitlines())
                else:
                    parser.allow_all = True
            except httpx.HTTPError:
                parser.allow_all = True  # no robots.txt to honour
            self._robots[origin] = parser
        return self._robots[origin].can_fetch(USER_AGENT, url)

    # download

    def _get(self, url: str) -> WebResource:
        self._wait(urlsplit(url).netloc)
        try:
            with self._client.stream("GET", url) as resp:
                final = str(resp.url)
                self._check(url, final, resp)
                data = self._read(url, resp)
        except httpx.HTTPError as e:
            raise NotAvailable(f"{url}: unreachable ({type(e).__name__})") from e
        content_type = resp.headers.get("content-type")
        return WebResource(url=url, final_url=final, content_type=content_type, data=data)

    def _check(self, url: str, final: str, resp: httpx.Response) -> None:
        if final != url:
            if reason := self.deny_reason(final):
                raise NotAvailable(f"{url}: redirects to {reason}")
            parts = urlsplit(final)
            if _LOGIN.search(f"{parts.netloc}{parts.path}"):
                raise NotAvailable(f"{url}: requires login")
        if resp.status_code in (404, 410):
            raise NotFound(url)
        if resp.status_code in (401, 403):
            raise NotAvailable(f"{url}: requires login (HTTP {resp.status_code})")
        if resp.status_code >= 400:
            raise NotAvailable(f"{url}: HTTP {resp.status_code}")
        length = resp.headers.get("content-length")
        if length and length.isdigit() and int(length) > self._max_bytes:
            raise NotAvailable(f"{url}: too large ({int(length) // 1024 // 1024} MB)")

    def _read(self, url: str, resp: httpx.Response) -> bytes:
        chunks, total = [], 0
        for chunk in resp.iter_bytes():
            total += len(chunk)
            if total > self._max_bytes:
                raise NotAvailable(f"{url}: too large (over {self._max_bytes // 1024 // 1024} MB)")
            chunks.append(chunk)
        return b"".join(chunks)
