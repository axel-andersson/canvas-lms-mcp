"""Server configuration, read from environment variables / .env (prefix CANVAS_)."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ALL_TOOLSETS = ("browse", "search", "graph")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CANVAS_", env_file=".env", extra="ignore")

    base_url: str
    token: str
    course_id: str
    data_dir: Path = Path(".canvas-mcp")

    # External web ingestion
    web_allowed_domains: list[str] = []
    web_max_depth: int = 1

    # Component choices, resolved by the make_*() factories
    chunker: str = "fixed"
    embedder: str = "local"
    vector_store: str = "memory"
    graph_store: str = "networkx"
