"""Model tests for api/embed.py -- require downloaded model files.

Marked @pytest.mark.model; run only with: pytest -m model
These tests FAIL (not skip) when model files are missing.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

MODEL_DIR = Path("models/granite-embedding-english-r2-int8")


def _require_model():
    """Raise FileNotFoundError if the model files are missing."""
    for rel in [
        "tokenizer.json",
        "onnx/model_quantized.onnx",
        "onnx/model_quantized.onnx_data",
    ]:
        p = MODEL_DIR / rel
        if not p.exists():
            raise FileNotFoundError(
                f"Model file not found: {p} -- run python -m pipeline.get_model first"
            )


@pytest.mark.model
def test_embeddings_have_unit_norm():
    _require_model()
    from api.embed import Embedder

    embedder = Embedder(MODEL_DIR)
    texts = [
        "chest pain at night",
        "my chest hurts when I sleep",
        "the weather was sunny",
    ]
    vecs = embedder.encode(texts)

    assert vecs.shape == (3, vecs.shape[1])
    norms = np.linalg.norm(vecs, axis=1)
    np.testing.assert_allclose(norms, np.ones(3), atol=1e-5)


@pytest.mark.model
def test_semantic_similarity():
    _require_model()
    from api.embed import Embedder

    embedder = Embedder(MODEL_DIR)
    query = "chest pain at night"
    similar = "my chest hurts when I sleep"
    unrelated = "the weather was sunny"

    vecs = embedder.encode([query, similar, unrelated])
    # cosine similarity (vectors already unit-normed)
    sim_similar = float(np.dot(vecs[0], vecs[1]))
    sim_unrelated = float(np.dot(vecs[0], vecs[2]))

    assert sim_similar > sim_unrelated, (
        f"Expected '{query}' closer to '{similar}' (sim={sim_similar:.4f}) "
        f"than to '{unrelated}' (sim={sim_unrelated:.4f})"
    )


@pytest.mark.model
def test_encode_empty_input():
    _require_model()
    from api.embed import Embedder

    embedder = Embedder(MODEL_DIR)
    result = embedder.encode([])
    d = embedder.encode(["x"]).shape[1]

    assert result.shape == (0, d)
    assert result.dtype == np.float32
