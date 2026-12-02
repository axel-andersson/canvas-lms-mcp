from pathlib import Path

from canvas_mcp.index.store.base import VectorStore
from canvas_mcp.index.store.memory import MemoryVectorStore

__all__ = ["VectorStore", "make_vector_store"]


def make_vector_store(name: str, data_dir: Path) -> VectorStore:
    match name:
        case "memory":
            return MemoryVectorStore(data_dir / "vectors")
    raise ValueError(f"Unknown vector store: {name}")
