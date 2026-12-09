"""api/search.py -- hybrid BM25 + dense search over the index."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from rank_bm25 import BM25Okapi

from pipeline.fuse import rrf
from pipeline.timing import tokens


def rank_meetings(fused: list[tuple[str, float]], meeting_of: dict[str, str]) -> list[str]:
    """Return every meeting id in *fused*, largest sum of fused scores first.

    Ties are broken by the smaller (lexicographically first) meeting id.
    """
    totals: dict[str, float] = {}
    for chunk_id, score in fused:
        m = meeting_of.get(chunk_id)
        if m is None:
            continue
        totals[m] = totals.get(m, 0.0) + score
    return sorted(totals, key=lambda m: (-totals[m], m))


def top_meeting(fused: list[tuple[str, float]], meeting_of: dict[str, str]) -> str | None:
    """Return the meeting id with the largest sum of fused scores.

    *fused* is a list of (chunk_id, score) pairs.
    *meeting_of* maps chunk id to meeting id.
    Ties are broken by the smaller (lexicographically first) meeting id.
    Returns None for an empty list.
    """
    ranked = rank_meetings(fused, meeting_of)
    return ranked[0] if ranked else None


class Searcher:
    """Hybrid searcher combining BM25 and dense retrieval via RRF."""

    def __init__(self, index_dir: Path, embedder) -> None:
        self._chunks: list[dict] = []
        with open(index_dir / "chunks.jsonl") as f:
            for line in f:
                line = line.strip()
                if line:
                    self._chunks.append(json.loads(line))

        self._by_id: dict[str, dict] = {c["id"]: c for c in self._chunks}
        self._vectors: np.ndarray = np.load(str(index_dir / "vectors.npy"))
        self._meeting_ids = np.array([c.get("meeting_id") for c in self._chunks], dtype=object)

        corpus = [tokens(" ".join(c["words"])) for c in self._chunks]
        self._bm25 = BM25Okapi(corpus)
        self._embedder = embedder

    def _fuse(
        self,
        query: str,
        pool: int,
        meeting_id: str | None = None,
    ) -> tuple[list[tuple[str, float]], bool]:
        """Return (fused pairs, had_tokens).

        When *meeting_id* is given, both rankings are scoped to that meeting.
        Returns ([], False) when query has no tokens.
        Returns ([], True) when meeting_id is given but no chunk belongs to it.
        """
        qtokens = tokens(query)
        if not qtokens:
            return [], False

        allowed = None
        if meeting_id is not None:
            allowed = self._meeting_ids == meeting_id
            if not allowed.any():
                return [], True

        def _ranked(values: np.ndarray) -> np.ndarray:
            order = np.argsort(values)[::-1]
            return order if allowed is None else order[allowed[order]]

        # BM25 ranking
        scores = self._bm25.get_scores(qtokens)
        bm25_ids: list[str] = [
            self._chunks[i]["id"]
            for i in _ranked(scores)[:pool]
            if scores[i] > 0
        ]

        # Dense ranking
        qvec = self._embedder.encode([query])[0]
        dot = self._vectors.dot(qvec)
        dense_ids: list[str] = [
            self._chunks[i]["id"]
            for i in _ranked(dot)[:pool]
        ]

        return rrf([bm25_ids, dense_ids]), True

    def search(
        self,
        query: str,
        k: int = 10,
        pool: int = 50,
        meeting_id: str | None = None,
    ) -> list[dict]:
        """Return up to *k* chunk dicts ranked by RRF score.

        With *meeting_id*, both rankings consider only that meeting's chunks
        (BM25 scores still come from the full corpus). Returns [] when *query*
        has no tokens or no chunk belongs to *meeting_id*.
        """
        fused, _ = self._fuse(query, pool, meeting_id)

        # Build id -> chunk lookup
        id_to_chunk = {c["id"]: c for c in self._chunks}

        result = []
        for chunk_id, score in fused[:k]:
            chunk = dict(id_to_chunk[chunk_id])
            chunk["score"] = float(score)
            result.append(chunk)

        return result

    def route(self, query: str, pool: int = 200, top: int = 100) -> str | None:
        """Return the meeting id whose chunks score highest for *query*.

        Uses an unscoped BM25 + dense search with *pool* candidates, fuses
        with RRF, then sums scores per meeting over the first *top* pairs.
        Returns None when the query has no tokens.
        """
        fused, had_tokens = self._fuse(query, pool)
        if not had_tokens:
            return None
        meeting_of = {c["id"]: c["meeting_id"] for c in self._chunks}
        return top_meeting(fused[:top], meeting_of)

    def rank(self, query: str, pool: int = 200, top: int = 100) -> list[str]:
        """Return meeting ids ordered from closest to *query*, the same way route() picks one."""
        fused, had_tokens = self._fuse(query, pool)
        if not had_tokens:
            return []
        meeting_of = {c["id"]: c["meeting_id"] for c in self._chunks}
        return rank_meetings(fused[:top], meeting_of)

    def chunk_by_id(self, clip_id: str) -> "dict | None":
        """Return the chunk dict for *clip_id*, or None if not in the index."""
        return self._by_id.get(clip_id)
