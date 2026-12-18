"""The local e5 embedder (search-plan.md, step 5). The slow test loads the real model; run it
with `pytest -m slow`."""

import math

import pytest
from canvas_mcp.config import Settings
from canvas_mcp.index.embed import make_embedder
from canvas_mcp.index.embed.local import LocalEmbedder

MODEL = Settings(_env_file=None, base_url="https://canvas.test", course_id="7").embed_model


def test_constructing_loads_nothing() -> None:
    embedder = make_embedder("local", MODEL)

    assert "_model" not in vars(embedder)  # cached_property not filled yet


@pytest.mark.slow
def test_the_real_model() -> None:
    """Sizes and normalisation match the store's cosine search, and an English question finds
    a Swedish passage, which is why the model is multilingual."""
    pytest.importorskip("sentence_transformers")
    e5 = LocalEmbedder(MODEL)

    exam, lab, recipe = e5.embed_documents(
        [
            "Tentamen skrivs den 12 januari i Hörsalsvägen.",
            "The tokeniser lab is due on Friday.",
            "Koka pastan i saltat vatten i tio minuter.",
        ]
    )
    query = e5.embed_query("When is the written exam?")

    assert e5.dim == 384
    for vector in (exam, lab, recipe, query):
        assert len(vector) == 384
        assert math.sqrt(sum(value * value for value in vector)) == pytest.approx(1, abs=1e-4)
    assert e5.embed_documents([]) == []

    scores = [sum(q * d for q, d in zip(query, v, strict=True)) for v in (exam, lab, recipe)]
    assert scores[0] == max(scores)
