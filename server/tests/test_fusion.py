"""Reciprocal rank fusion on fixed rankings (search-plan.md, step 6)."""

import pytest
from canvas_mcp.canvas.models import Kind, Ref
from canvas_mcp.index.models import Chunk, Hit
from canvas_mcp.tools.search.fusion import reciprocal_rank_fusion


def _ranking(*names: str) -> list[Hit]:
    """Best first; the input scores are on purpose meaningless, since RRF ignores them."""
    return [Hit(chunk=_chunk(name), score=-1.0) for name in names]


def _chunk(name: str) -> Chunk:
    return Chunk(
        chunk_id=f"1:page:{name}:0",
        course_id="1",
        ref=Ref(kind=Kind.PAGE, id=name),
        title=name,
        url=None,
        parts=None,
        label=None,
        text=name,
    )


def _names(hits: list[Hit]) -> list[str]:
    return [hit.chunk.title for hit in hits]


def test_chunks_found_by_both_rankings_come_first() -> None:
    fused = reciprocal_rank_fusion([_ranking("a", "b", "c"), _ranking("c", "b", "d")])

    assert _names(fused) == ["c", "b", "a", "d"]  # ranks 3 and 1 beat ranks 2 and 2
    assert fused[0].score == pytest.approx(1 / 63 + 1 / 61)
    assert fused[1].score == pytest.approx(2 / 62)


def test_a_chunk_found_by_one_ranking_keeps_its_place() -> None:
    fused = reciprocal_rank_fusion([_ranking("a", "b"), _ranking("c")])

    assert _names(fused) == ["a", "c", "b"]  # a and c tie; the first ranking breaks it
    assert fused[2].score == pytest.approx(1 / 62)


def test_ties_go_to_the_better_single_rank() -> None:
    # c=0: x scores 1/2 (rank 2 in the second ranking), y 1/4 + 1/4 (rank 4 in both)
    fused = reciprocal_rank_fusion(
        [_ranking("p", "q", "r", "y"), _ranking("s", "x", "t", "y")], c=0
    )

    names = _names(fused)
    assert fused[names.index("x")].score == fused[names.index("y")].score == 0.5
    assert names.index("x") < names.index("y")  # x's rank 2 beats y's rank 4 in the first ranking


def test_equal_ties_go_to_the_earlier_ranking() -> None:
    fused = reciprocal_rank_fusion([_ranking("x", "y"), _ranking("y", "x")])

    assert fused[0].score == fused[1].score
    assert _names(fused) == ["x", "y"]  # both best at rank 1; x's is in the earlier ranking


def test_an_empty_ranking_adds_nothing() -> None:
    assert _names(reciprocal_rank_fusion([[], _ranking("a", "b")])) == ["a", "b"]
    assert reciprocal_rank_fusion([[], []]) == []


def test_the_constant_changes_the_scores() -> None:
    assert reciprocal_rank_fusion([_ranking("a")], c=0)[0].score == 1.0
