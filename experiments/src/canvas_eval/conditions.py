"""An experimental condition = how (and whether) to launch the MCP server."""

from pathlib import Path

import yaml
from pydantic import BaseModel


class ServerLaunch(BaseModel):
    command: str
    args: list[str] = []
    env: dict[str, str] = {}


class Condition(BaseModel):
    name: str
    server: ServerLaunch | None  # None = baseline, no tools


def load_condition(path: Path) -> Condition:
    return Condition.model_validate(yaml.safe_load(path.read_text()))
