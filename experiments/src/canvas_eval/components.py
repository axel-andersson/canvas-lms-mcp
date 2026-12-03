"""Which server components a run switches on, and how to launch the server for them.

The switches mirror `canvas-mcp serve --browse --literal --semantic --graph`, so a run's
config says exactly what the server exposes. All off means no server: the model answers
from its own knowledge. `label` is display text for tables and plots only.
"""

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, model_validator

SWITCHES = ("browse", "literal", "semantic", "graph")
SERVER_COMMAND = "canvas-mcp"


class ServerLaunch(BaseModel):
    command: str
    args: list[str] = []
    env: dict[str, str] = {}


class Components(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    label: str | None = None
    browse: bool = False
    literal: bool = False
    semantic: bool = False
    graph: bool = False

    @model_validator(mode="after")
    def _graph_needs_search(self) -> "Components":
        if self.graph and not (self.literal or self.semantic):
            raise ValueError("graph adds context to search results: turn on literal or semantic")
        return self

    @property
    def on(self) -> list[str]:
        return [s for s in SWITCHES if getattr(self, s)]

    @property
    def key(self) -> str:
        """Stable id from the switches, e.g. "browse+literal+semantic", or "none"."""
        return "+".join(self.on) or "none"

    @property
    def name(self) -> str:
        return self.label or self.key

    def launch(self, env: dict[str, str] | None = None) -> ServerLaunch | None:
        """How to start the server, or None when every component is off."""
        if not self.on:
            return None
        flags = [f"--{s}" if getattr(self, s) else f"--no-{s}" for s in SWITCHES]
        return ServerLaunch(command=SERVER_COMMAND, args=["serve", *flags], env=env or {})


def load_components(path: Path) -> Components:
    return Components.model_validate(yaml.safe_load(path.read_text()))
