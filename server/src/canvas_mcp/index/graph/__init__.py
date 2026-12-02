from pathlib import Path

from canvas_mcp.index.graph.base import GraphStore
from canvas_mcp.index.graph.networkx_store import NetworkxGraphStore

__all__ = ["GraphStore", "make_graph_store"]


def make_graph_store(name: str, data_dir: Path) -> GraphStore:
    match name:
        case "networkx":
            return NetworkxGraphStore(data_dir / "graph")
    raise ValueError(f"Unknown graph store: {name}")
