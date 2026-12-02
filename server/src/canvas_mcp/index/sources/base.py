from collections.abc import Iterator
from typing import Protocol

from canvas_mcp.index.models import RawItem


class Source(Protocol):
    def iter_items(self) -> Iterator[RawItem]: ...
