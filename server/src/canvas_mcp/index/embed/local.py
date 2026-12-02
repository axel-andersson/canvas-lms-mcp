"""Local embedding model (e.g. sentence-transformers). Model TBD."""


class LocalEmbedder:
    dim = 0  # set from the model when implemented

    def __init__(self, model: str = "TBD") -> None:
        self.model = model
        self.id = f"local:{model}"

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError

    def embed_query(self, text: str) -> list[float]:
        raise NotImplementedError
