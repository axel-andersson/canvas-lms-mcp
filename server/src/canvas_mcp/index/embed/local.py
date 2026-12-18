"""Local e5 embedder on sentence-transformers. The model loads on first use, so constructing one
costs nothing and servers that never embed never import torch."""

from functools import cached_property
from typing import Any

_QUERY = "query: "
_PASSAGE = "passage: "


class LocalEmbedder:
    def __init__(self, model: str) -> None:
        self.model = model
        self.id = f"local:{model}"

    @property
    def dim(self) -> int:
        return self._model.get_embedding_dimension()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._encode(texts, _PASSAGE).tolist()

    def embed_query(self, text: str) -> list[float]:
        return self._encode([text], _QUERY)[0].tolist()

    def count_tokens(self, text: str) -> int:
        """Tokens without the prefix and special tokens; `chunk_tokens` leaves room for those."""
        return len(self._model.tokenizer.encode(text, add_special_tokens=False))

    def _encode(self, texts: list[str], prefix: str) -> Any:
        return self._model.encode(texts, prompt=prefix, normalize_embeddings=True)

    @cached_property
    def _model(self) -> Any:
        from sentence_transformers import SentenceTransformer

        return SentenceTransformer(self.model, device=_device())


def _device() -> str:
    import torch

    if torch.backends.mps.is_available():
        return "mps"
    if torch.cuda.is_available():
        return "cuda"
    return "cpu"
