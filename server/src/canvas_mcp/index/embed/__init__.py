from canvas_mcp.index.embed.base import Embedder
from canvas_mcp.index.embed.local import LocalEmbedder

__all__ = ["Embedder", "make_embedder"]


def make_embedder(name: str) -> Embedder:
    match name:
        case "local":
            return LocalEmbedder()
    raise ValueError(f"Unknown embedder: {name}")
