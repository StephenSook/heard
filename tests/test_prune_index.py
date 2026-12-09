"""Tests for scripts/prune_index.py."""

import json
import sys

import numpy as np

sys.path.insert(0, "scripts")
import prune_index  # noqa: E402


def _index(tmp_path, ids):
    d = tmp_path / "index"
    d.mkdir()
    with open(d / "chunks.jsonl", "w") as f:
        for i in ids:
            f.write(json.dumps({"id": i, "meeting_id": i[:3], "words": [i]}) + "\n")
    np.save(d / "vectors.npy", np.arange(len(ids) * 2, dtype=np.float32).reshape(len(ids), 2))
    (d / "stats.json").write_text(json.dumps({"chunks": len(ids), "dim": 2}))
    return d


def test_prune_drops_listed_clips_and_keeps_rows_aligned(tmp_path):
    d = _index(tmp_path, ["C01-1-1-0", "C01-2-1-0", "C02-3-1-0"])
    removed = tmp_path / "removed.txt"
    removed.write_text("# comment\nC01-2-1-0\n")
    assert prune_index.prune(d, removed) == (3, 2)
    rows = [json.loads(line) for line in (d / "chunks.jsonl").read_text().splitlines()]
    assert [r["id"] for r in rows] == ["C01-1-1-0", "C02-3-1-0"]
    vectors = np.load(d / "vectors.npy")
    assert vectors.tolist() == [[0.0, 1.0], [4.0, 5.0]]
    stats = json.loads((d / "stats.json").read_text())
    assert stats == {"chunks": 2, "dim": 2, "pruned": 1}


def test_prune_refuses_misaligned_index(tmp_path):
    d = _index(tmp_path, ["C01-1-1-0", "C01-2-1-0"])
    np.save(d / "vectors.npy", np.zeros((3, 2), dtype=np.float32))
    removed = tmp_path / "removed.txt"
    removed.write_text("C01-2-1-0\n")
    try:
        prune_index.prune(d, removed)
    except SystemExit as exc:
        assert "!=" in str(exc)
    else:
        raise AssertionError("misaligned index was not refused")
