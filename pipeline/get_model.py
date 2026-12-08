"""
Download and verify the Granite Embedding English R2 int8 ONNX model files.

Usage:
    python -m pipeline.get_model
"""

from __future__ import annotations

import hashlib
import urllib.request
from pathlib import Path

REVISION = "2a49b9c076aa627b14bc528b36b67462808ccc23"
BASE_URL = (
    "https://huggingface.co/onnx-community/granite-embedding-english-r2-ONNX"
    f"/resolve/{REVISION}"
)

FILES = [
    (
        "tokenizer.json",
        2_128_614,
        "feeb83348dcb033bc6b9d2e1f7906ca9eb2d122845000c9416d894d7c2927149",
    ),
    (
        "onnx/model_quantized.onnx",
        1_215_232,
        "0be6e9b09fb5f56dc4f58120b66d156218a6e26b8c5bc1362ec5676b61d8e5f3",
    ),
    (
        "onnx/model_quantized.onnx_data",
        157_506_560,
        "97edcb23cacd7c46a766463c721f761f9360da03206f0676284cff81d7476c7d",
    ),
]


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _already_good(dest: Path, expected_size: int, expected_sha: str) -> bool:
    if not dest.exists():
        return False
    if dest.stat().st_size != expected_size:
        return False
    return _sha256(dest) == expected_sha


def get_model(
    out_dir: Path = Path("models/granite-embedding-english-r2-int8"),
    opener=None,
) -> None:
    """Download model files to out_dir, verifying size and sha256."""
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "onnx").mkdir(exist_ok=True)

    _open = opener if opener is not None else urllib.request.urlopen

    for rel_path, expected_size, expected_sha in FILES:
        dest = out_dir / rel_path
        part = dest.with_suffix(dest.suffix + ".part")

        if _already_good(dest, expected_size, expected_sha):
            print(f"  skip  {rel_path} (already present)")
            continue

        url = f"{BASE_URL}/{rel_path}"
        print(f"  fetch {rel_path} ...")
        with _open(url) as resp:
            data = resp.read()

        part.write_bytes(data)

        actual_size = part.stat().st_size
        if actual_size != expected_size:
            part.unlink(missing_ok=True)
            raise ValueError(
                f"{rel_path}: expected {expected_size} bytes, got {actual_size}"
            )

        actual_sha = _sha256(part)
        if actual_sha != expected_sha:
            part.unlink(missing_ok=True)
            raise ValueError(
                f"{rel_path}: sha256 mismatch -- expected {expected_sha}, got {actual_sha}"
            )

        part.rename(dest)
        print(f"  saved {rel_path}")


if __name__ == "__main__":
    get_model()
