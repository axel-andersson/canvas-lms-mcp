from typing import Protocol


class Embedder(Protocol):
    """Documents and queries are embedded separately: many models encode them differently
    (prefixes or input-type flags). Implementations may share code for both."""

    id: str  # identifies provider + model, e.g. "local:<model>"; recorded in the index manifest

    @property
    def dim(self) -> int: ...  # may load the model

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...
    def embed_query(self, text: str) -> list[float]: ...

    def count_tokens(self, text: str) -> int:
        """Tokens of `text` as the model sees it, without prefixes or special tokens. The
        chunker sizes chunks with it."""
        ...
