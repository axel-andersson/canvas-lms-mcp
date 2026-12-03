"""OAuth2 auth with a Canvas developer key. NOT IMPLEMENTED YET: stub that marks the spot.

Needed before anyone other than the token's owner uses the server
(Canvas API policy: multi-user apps MUST use OAuth).

Docs:
  https://canvas.instructure.com/doc/api/file.oauth.html
  https://canvas.instructure.com/doc/api/file.oauth_endpoints.html

Flow (authorization_code grant):
  1. Send the user to GET {base_url}/login/oauth2/auth with
     client_id, response_type=code, redirect_uri, state (verify on return),
     scope (optional, space-separated; required if the key enforces scopes).
  2. Canvas redirects to redirect_uri?code=...&state=... (or ?error=...).
  3. POST {base_url}/login/oauth2/token with
     grant_type=authorization_code, client_id, client_secret, redirect_uri, code.
     Response: access_token, token_type, user {id, name}, refresh_token, expires_in (3600).
  4. Refresh: POST /login/oauth2/token with grant_type=refresh_token,
     client_id, client_secret, refresh_token (also send redirect_uri to be safe).
     Response has a new access_token but no new refresh_token; keep the old one.
  5. Logout: DELETE /login/oauth2/token.

Design notes:
  - Implement as httpx.Auth. In auth_flow: refresh first if the token expires
    within a margin, attach the Bearer header, and on is_auth_failure(response)
    refresh once and re-yield the request. Set requires_response_body only if needed.
    Refresh needs a separate httpx client (or sync_auth_flow/async_auth_flow split)
    because it calls the token endpoint itself.
  - Persist {access_token, refresh_token, expires_at} in a token store keyed by
    Canvas domain (a token from one domain fails on another), e.g. under
    settings.data_dir. Never put tokens in URLs.
  - Steps 1-3 need a browser and a redirect target, e.g. a `canvas-mcp login`
    CLI command running a localhost callback server.
  - Settings to add: client_id, client_secret, redirect_uri, scopes.
  - client_credentials grant is only for LTI Advantage services, not the REST API.
"""

from collections.abc import Generator

import httpx


class OAuth2Auth(httpx.Auth):
    def __init__(self, base_url: str, client_id: str, client_secret: str) -> None:
        raise NotImplementedError("OAuth2 auth is not implemented yet; use auth='token'")

    def auth_flow(self, request: httpx.Request) -> Generator[httpx.Request, httpx.Response, None]:
        raise NotImplementedError
        yield request  # pragma: no cover  (keeps this a generator)
