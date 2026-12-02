"""Index manifest: records what built the index, so a config change can't silently mix
vectors from different embedders or chunkers. Written at index time, checked at load time."""

from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel, Field

FILENAME = "manifest.json"


class IndexMismatchError(RuntimeError):
    pass


class IndexManifest(BaseModel):
    embedder_id: str
    dim: int
    chunker: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    def compatible_with(self, other: "IndexManifest") -> bool:
        return (self.embedder_id, self.dim, self.chunker) == (
            other.embedder_id,
            other.dim,
            other.chunker,
        )


def read_manifest(data_dir: Path) -> IndexManifest | None:
    path = data_dir / FILENAME
    return IndexManifest.model_validate_json(path.read_text()) if path.exists() else None


def write_manifest(data_dir: Path, manifest: IndexManifest) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / FILENAME).write_text(manifest.model_dump_json(indent=2))


def check_manifest(data_dir: Path, expected: IndexManifest) -> None:
    """Raise if no index exists or it was built with different settings.
    The fix is always the same: rebuild with `canvas-mcp index --rebuild`."""
    found = read_manifest(data_dir)
    if found is None:
        raise IndexMismatchError(f"No index in {data_dir}. Run `canvas-mcp index` first.")
    if not found.compatible_with(expected):
        raise IndexMismatchError(
            f"Index in {data_dir} was built with {found.embedder_id} (dim {found.dim}, "
            f"chunker {found.chunker}), but config says {expected.embedder_id} "
            f"(dim {expected.dim}, chunker {expected.chunker}). "
            "Run `canvas-mcp index --rebuild`."
        )
