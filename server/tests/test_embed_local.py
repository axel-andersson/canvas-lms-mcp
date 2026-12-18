"""The local e5 embedder (search-plan.md, step 5). The slow tests load the real model; run them
with `pytest -m slow`."""

import math

import pytest
from canvas_mcp.config import Settings
from canvas_mcp.index.embed import make_embedder
from canvas_mcp.index.embed.local import LocalEmbedder

MODEL = Settings(_env_file=None, base_url="https://canvas.test", course_id="7").embed_model


def test_constructing_loads_nothing() -> None:
    embedder = make_embedder("local", MODEL)

    assert embedder.id == f"local:{MODEL}"
    assert "_model" not in vars(embedder)  # cached_property not filled yet


def test_an_unknown_embedder_is_refused() -> None:
    with pytest.raises(ValueError, match="Unknown embedder"):
        make_embedder("remote", MODEL)


@pytest.fixture(scope="module")
def e5() -> LocalEmbedder:
    pytest.importorskip("sentence_transformers")
    return LocalEmbedder(MODEL)


@pytest.mark.slow
def test_vectors_are_normalised_and_sized(e5: LocalEmbedder) -> None:
    documents = e5.embed_documents(["Tentan är den 12 januari.", "The lab is due on Friday."])
    query = e5.embed_query("When is the exam?")

    assert e5.dim == 384
    assert [len(vector) for vector in [*documents, query]] == [384, 384, 384]
    for vector in [*documents, query]:
        assert math.sqrt(sum(value * value for value in vector)) == pytest.approx(1, abs=1e-4)
    assert e5.embed_documents([]) == []


@pytest.mark.slow
def test_an_english_question_finds_a_swedish_passage(e5: LocalEmbedder) -> None:
    exam, lab, recipe = e5.embed_documents(
        [
            "Tentamen skrivs den 12 januari i Hörsalsvägen.",
            "The tokeniser lab is due on Friday.",
            "Koka pastan i saltat vatten i tio minuter.",
        ]
    )
    query = e5.embed_query("When is the written exam?")

    scores = [
        sum(q * d for q, d in zip(query, vector, strict=True)) for vector in (exam, lab, recipe)
    ]
    assert scores[0] == max(scores)


@pytest.mark.slow
def test_queries_and_passages_get_different_prefixes(e5: LocalEmbedder) -> None:
    assert e5.embed_query("tokeniser") != e5.embed_documents(["tokeniser"])[0]


@pytest.mark.slow
def test_tokens_are_counted_without_special_tokens(e5: LocalEmbedder) -> None:
    assert e5.count_tokens("") == 0
    assert 0 < e5.count_tokens("Inlämningsuppgift") < e5.count_tokens("Inlämningsuppgift fyra")


@pytest.mark.slow
def test_the_model_prefers_mps_then_cuda_then_cpu(e5: LocalEmbedder) -> None:
    import torch

    if torch.backends.mps.is_available():
        expected = "mps"
    elif torch.cuda.is_available():
        expected = "cuda"
    else:
        expected = "cpu"

    assert e5._model.device.type == expected
