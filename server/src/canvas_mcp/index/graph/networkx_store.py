"""Link graph in networkx, persisted to data_dir."""

from pathlib import Path

from canvas_mcp.index.models import Edge


class NetworkxGraphStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def add_edges(self, edges: list[Edge]) -> None:
        raise NotImplementedError

    def remove_item(self, item_id: str) -> None:
        raise NotImplementedError

    def neighbors(self, item_id: str, depth: int = 1) -> list[Edge]:
        raise NotImplementedError
