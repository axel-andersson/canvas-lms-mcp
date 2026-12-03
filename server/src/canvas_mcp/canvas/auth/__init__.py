"""Canvas authentication. Pick a strategy with CANVAS_AUTH; everything else sees only httpx.Auth."""

import httpx

from canvas_mcp.canvas.auth.base import CanvasAuthError, is_auth_failure
from canvas_mcp.canvas.auth.token import PersonalTokenAuth
from canvas_mcp.config import Settings

__all__ = ["CanvasAuthError", "PersonalTokenAuth", "is_auth_failure", "make_auth"]


def make_auth(settings: Settings) -> httpx.Auth:
    if settings.auth == "token":
        return PersonalTokenAuth(settings.token)
    if settings.auth == "oauth":
        raise NotImplementedError("auth='oauth' is not implemented yet; see canvas/auth/oauth.py")
    raise ValueError(f"Unknown auth strategy: {settings.auth!r} (expected 'token' or 'oauth')")
