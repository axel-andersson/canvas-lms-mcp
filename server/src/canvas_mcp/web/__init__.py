"""Fetching pages and files outside Canvas that the course links to. Fetching only.

    fetcher = WebFetcher(cache_dir, max_bytes)
    resource = fetcher.fetch(url)        # WebResource: bytes + content type, as fetched

Never sends Canvas credentials: this is a separate, anonymous HTTP client. Honours a
domain denylist (policy.py) and robots.txt, waits between requests to one host, caches
on disk. Raises canvas NotAvailable / NotFound so callers handle both sources alike.
"""

from canvas_mcp.web.fetch import WebFetcher, WebResource
from canvas_mcp.web.policy import DEFAULT_DENIED, deny_reason, normalize

__all__ = ["DEFAULT_DENIED", "WebFetcher", "WebResource", "deny_reason", "normalize"]
