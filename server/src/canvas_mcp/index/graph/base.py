from collections.abc import Sequence
from typing import Protocol

from canvas_mcp.index.models import Edge


class GraphStore(Protocol):
    def replace_course_edges(self, course_id: str, edges: Sequence[Edge]) -> None: ...
    def incoming_edges(self, course_id: str, target_ref: str) -> list[Edge]: ...
    def outgoing_edges(self, course_id: str, source_chunk_id: str) -> list[Edge]: ...
