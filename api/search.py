"""api/search.py -- hybrid BM25 + dense search over the index."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from rank_bm25 import BM25Okapi

from pipeline.fuse import rrf
from pipeline.timing import tokens


class Searcher:
    """Hybrid searcher combining BM25 and dense retrieval via RRF."""

    def __init__(self, index_dir: Path, embedder) -> None:
        self._chunks: list[dict] = []
        with open(index_dir / "chunks.jsonl") as f:
            for line in f:
                line = line.strip()
                if line:
                    self._chunks.append(json.loads(line))

        self._vectors: np.ndarray = np.load(str(index_dir / "vectors.npy"))
        self._meeting_ids = np.array([c.get("meeting_id") for c in self._chunks], dtype=object)

        corpus = [tokens(" ".join(c["words"])) for c in self._chunks]
        self._bm25 = BM25Okapi(corpus)
        self._embedder = embedder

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
        qtokens = tokens(query)
        if not qtokens:
            return []

        allowed = None
        if meeting_id is not None:
            allowed = self._meeting_ids == meeting_id
            if not allowed.any():
                return []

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

        # RRF fusion
        fused = rrf([bm25_ids, dense_ids])

        # Build id -> chunk lookup
        id_to_chunk = {c["id"]: c for c in self._chunks}

        result = []
        for chunk_id, score in fused[:k]:
            chunk = dict(id_to_chunk[chunk_id])
            chunk["score"] = float(score)
            result.append(chunk)

        return result
