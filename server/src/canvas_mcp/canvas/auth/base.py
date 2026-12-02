"""Shared pieces for Canvas auth strategies.

Every strategy is an `httpx.Auth`, so `CanvasHTTP` never needs to know how a
request gets authenticated. Its `auth_flow` generator can inspect the response
and retry, which is what token refresh (see oauth.py) needs.

Canvas docs: https://canvas.instructure.com/doc/api/file.oauth.html
"""

import httpx


class CanvasAuthError(RuntimeError):
    """The credentials were rejected: missing, invalid, expired or revoked."""


def is_auth_failure(response: httpx.Response) -> bool:
    """Canvas marks a bad or expired token with 401 + `WWW-Authenticate`.

    A 401 without that header means the user lacks access to this resource,
    which is a permissions problem, not an auth one.
    """
    return response.status_code == 401 and "www-authenticate" in response.headers
