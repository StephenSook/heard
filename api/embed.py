"""Embedder using the Granite Embedding English R2 int8 ONNX model."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer


class Embedder:
    """Encode text into L2-normalised float32 embeddings via ONNX.

    CLS pooling: take the first token of the last hidden state.
    """

    def __init__(self, model_dir: Path) -> None:
        tok_path = model_dir / "tokenizer.json"
        onnx_path = model_dir / "onnx" / "model_quantized.onnx"

        if not tok_path.exists():
            raise FileNotFoundError(f"tokenizer not found: {tok_path}")
        if not onnx_path.exists():
            raise FileNotFoundError(f"ONNX model not found: {onnx_path}")

        self._tokenizer = Tokenizer.from_file(str(tok_path))
        self._tokenizer.enable_truncation(max_length=512)

        self._session = ort.InferenceSession(
            str(onnx_path),
            providers=["CPUExecutionProvider"],
        )
        self._input_names = {inp.name for inp in self._session.get_inputs()}

    def _dim(self) -> int:
        """Return the embedding dimension from the model output shape."""
        return self._session.get_outputs()[0].shape[2]

    def encode(self, texts: list[str], batch_size: int = 16) -> np.ndarray:
        """Return float32 array of shape (n, dim) with unit-norm rows."""
        if not texts:
            return np.empty((0, self._dim()), dtype=np.float32)

        all_vecs: list[np.ndarray] = []

        for start in range(0, len(texts), batch_size):
            batch = texts[start : start + batch_size]

            self._tokenizer.enable_padding()
            encodings = self._tokenizer.encode_batch(batch)

            feed: dict[str, np.ndarray] = {}
            if "input_ids" in self._input_names:
                feed["input_ids"] = np.array(
                    [e.ids for e in encodings], dtype=np.int64
                )
            if "attention_mask" in self._input_names:
                feed["attention_mask"] = np.array(
                    [e.attention_mask for e in encodings], dtype=np.int64
                )
            if "token_type_ids" in self._input_names:
                feed["token_type_ids"] = np.array(
                    [e.type_ids for e in encodings], dtype=np.int64
                )

            # last_hidden_state shape: (batch, seq_len, dim)
            outputs = self._session.run(None, feed)
            last_hidden = outputs[0]

            # CLS pooling: first token
            cls_vecs = last_hidden[:, 0, :]  # (batch, dim)

            # L2 normalise
            norms = np.linalg.norm(cls_vecs, axis=1, keepdims=True)
            norms = np.where(norms == 0, 1.0, norms)
            cls_vecs = (cls_vecs / norms).astype(np.float32)

            all_vecs.append(cls_vecs)

        return np.concatenate(all_vecs, axis=0)
