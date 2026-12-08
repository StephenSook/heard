"""Reciprocal Rank Fusion (RRF) for combining multiple ranked lists."""

from __future__ import annotations


def rrf(rankings: list[list[str]], k: int = 60) -> list[tuple[str, float]]:
    """Fuse multiple ranked lists using Reciprocal Rank Fusion.

    Score for an id = sum over rankings containing it of 1/(k + rank),
    where rank starts at 1. An id repeated inside one ranking counts only
    at its first position.

    Args:
        rankings: List of ranked id lists (ranking 0 is highest priority).
        k: RRF constant, must be >= 1.

    Returns:
        List of (id, score) tuples sorted by score descending. Ties are
        broken by first appearance order (reading rankings[0] top to bottom,
        then rankings[1], etc.). Empty input returns [].

    Raises:
        ValueError: If k < 1.
    """
    if k < 1:
        raise ValueError(f"k must be >= 1, got {k}")

    if not rankings:
        return []

    scores: dict[str, float] = {}
    appearance_order: dict[str, int] = {}
    order_counter = 0

    for ranking in rankings:
        seen_in_this_ranking: set[str] = set()
        for rank_zero_based, id_ in enumerate(ranking):
            if id_ in seen_in_this_ranking:
                continue
            seen_in_this_ranking.add(id_)
            rank = rank_zero_based + 1
            scores[id_] = scores.get(id_, 0.0) + 1.0 / (k + rank)
            if id_ not in appearance_order:
                appearance_order[id_] = order_counter
                order_counter += 1

    return sorted(
        scores.items(),
        key=lambda item: (-item[1], appearance_order[item[0]]),
    )
