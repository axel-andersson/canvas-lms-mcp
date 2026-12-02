"""In-memory vector store, persisted to data_dir. Fine for one course."""

from pathlib import Path

from canvas_mcp.index.models import Chunk, SearchHit


class MemoryVectorStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def upsert(self, chunks: list[Chunk], vectors: list[list[float]]) -> None:
        raise NotImplementedError

    def delete_item(self, item_id: str) -> None:
        raise NotImplementedError

    def query(self, vector: list[float], k: int) -> list[SearchHit]:
        raise NotImplementedError
