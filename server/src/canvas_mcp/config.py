"""Server configuration, read from environment variables / .env (prefix CANVAS_)."""

from pathlib import Path
from typing import Annotated

from platformdirs import user_data_path
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

COMPONENTS = ("browse", "literal", "semantic", "graph")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="CANVAS_", env_file=".env", extra="ignore", env_ignore_empty=True
    )

    base_url: str
    course_id: str

    # Auth strategy, resolved by canvas.auth.make_auth(): "token" (personal access token) or "oauth" (not yet)
    auth: str = "token"
    token: str = ""

    # search.db, web-cache/ and dump/. Default: the platform's app-data folder, such as
    # ~/Library/Application Support/canvas-mcp or ~/.local/share/canvas-mcp
    data_dir: Path = user_data_path("canvas-mcp", appauthor=False)

    # Files larger than this are not downloaded; their items show metadata only
    max_file_mb: float = 20

    # Components, each on or off (`canvas-mcp serve --no-graph` etc. override these):
    #   browse    live navigation: course_overview, list_items, open (no index needed)
    #   literal   search: exact / keyword matching over indexed chunks
    #   semantic  search: embedding similarity over indexed chunks
    #   graph     search: each hit also gets context from the course's link graph
    # The search tool exists when literal or semantic is on; graph needs one of them.
    browse: bool = True
    literal: bool = True
    semantic: bool = True
    graph: bool = True

    @property
    def search(self) -> bool:
        return self.literal or self.semantic

    # Browse tools: longer items are shown as an outline plus the first part
    browse_max_chars: int = 12000

    # External pages and files the course links to (see web/ and walk.py)
    web_enabled: bool = True
    # comma-separated; empty means the built-in list (web.policy.DEFAULT_DENIED)
    web_denied_domains: Annotated[list[str], NoDecode] = []

    @field_validator("data_dir")
    @classmethod
    def _absolute(cls, value: Path) -> Path:
        """A relative CANVAS_DATA_DIR is resolved once, against the directory at startup."""
        return value.expanduser().resolve()

    @field_validator("web_denied_domains", mode="before")
    @classmethod
    def _split_commas(cls, value: object) -> object:
        if isinstance(value, str):
            return [part.strip() for part in value.split(",") if part.strip()]
        return value

    # Component choices, resolved by the make_*() factories
    chunker: str = "parts"
    embedder: str = "local"
    graph_store: str = "networkx"

    # Search (docs/design/search.md). k: hits per call, the same for every setup and model.
    # n: candidates taken from each ranking before fusion. chunk_tokens stays under the
    # embedder's 512 to leave room for the "passage: " prefix and special tokens.
    embed_model: str = "intfloat/multilingual-e5-small"
    chunk_tokens: int = 400
    search_k: int = Field(5, ge=1, le=50)
    search_n: int = Field(50, ge=1, le=200)
