"""Server configuration, read from environment variables / .env (prefix CANVAS_)."""

from pathlib import Path
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

ALL_TOOLSETS = ("browse", "search", "graph")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="CANVAS_", env_file=".env", extra="ignore", env_ignore_empty=True
    )

    base_url: str
    course_id: str

    # Auth strategy, resolved by canvas.auth.make_auth(): "token" (personal access token) or "oauth" (not yet)
    auth: str = "token"
    token: str = ""
    data_dir: Path = Path(".canvas-mcp")

    # Files larger than this are not downloaded; their items show metadata only
    max_file_mb: float = 20

    # External pages and files the course links to (see web/ and walk.py)
    web_enabled: bool = True
    # comma-separated; empty means the built-in list (web.policy.DEFAULT_DENIED)
    web_denied_domains: Annotated[list[str], NoDecode] = []

    @field_validator("web_denied_domains", mode="before")
    @classmethod
    def _split_commas(cls, value: object) -> object:
        if isinstance(value, str):
            return [part.strip() for part in value.split(",") if part.strip()]
        return value

    # Component choices, resolved by the make_*() factories
    chunker: str = "fixed"
    embedder: str = "local"
    vector_store: str = "memory"
    graph_store: str = "networkx"
