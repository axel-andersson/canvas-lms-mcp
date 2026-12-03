"""Which external URLs are worth fetching. Everything is allowed except the denylist.

Denied: video sites (no text to read), notebooks and drives behind Google login, maps,
timetables and licence pages. Subdomains of a denied domain are denied too.
"""

from urllib.parse import urlsplit, urlunsplit

DEFAULT_DENIED = (
    "youtube.com",
    "youtu.be",
    "vimeo.com",
    "colab.research.google.com",
    "drive.google.com",
    "docs.google.com",
    "aistudio.google.com",
    "maps.chalmers.se",
    "cloud.timeedit.net",
    "creativecommons.org",
    "zoom.us",
    "teams.microsoft.com",
)


def normalize(url: str) -> str:
    """Drop the fragment: page#section and page are the same item."""
    parts = urlsplit(url.strip())
    return urlunsplit((parts.scheme, parts.netloc, parts.path, parts.query, ""))


def _host(url: str) -> str:
    return (urlsplit(url).hostname or "").lower()


def deny_reason(url: str, denied: tuple[str, ...] | list[str] = DEFAULT_DENIED) -> str | None:
    """Why `url` must not be fetched, or None."""
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https"):
        return f"not a web URL ({parts.scheme or 'no scheme'})"
    host = _host(url)
    for domain in denied:
        if host == domain or host.endswith("." + domain):
            return f"denied domain ({domain})"
    return None


def same_host(a: str, b: str) -> bool:
    return _host(a).removeprefix("www.") == _host(b).removeprefix("www.")
