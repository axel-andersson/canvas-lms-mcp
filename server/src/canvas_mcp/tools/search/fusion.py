"""Reciprocal rank fusion (search.md, "Retrieval"): merges rankings by rank alone, so BM25 and
cosine scores never have to be put on one scale."""

from canvas_mcp.index.models import Hit

RRF_C = 60


def reciprocal_rank_fusion(rankings: list[list[Hit]], c: int = RRF_C) -> list[Hit]:
    """Fuses best-first rankings into one. A chunk scores the sum of 1 / (c + rank) over the
    rankings it appears in, rank counted from 1; the fused hit carries that score.

    Ties go to the better single rank, then to the earlier ranking in `rankings`, so the order
    is always the same. An empty ranking adds nothing.
    """
    hits: dict[str, Hit] = {}
    best: dict[str, tuple[int, int]] = {}  # (rank, ranking index) of the best single rank

    for index, ranking in enumerate(rankings):
        for rank, hit in enumerate(ranking, start=1):
            key = hit.chunk.chunk_id
            score = 1 / (c + rank)

            if key in hits:
                hits[key] = Hit(chunk=hits[key].chunk, score=hits[key].score + score)
                best[key] = min(best[key], (rank, index))
            else:
                hits[key] = Hit(chunk=hit.chunk, score=score)
                best[key] = (rank, index)

    return sorted(hits.values(), key=lambda hit: (-hit.score, best[hit.chunk.chunk_id]))
