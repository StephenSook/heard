"""The data that ships in git holds no transcript text and no speaker name.

Walks the offset files git tracks (and new ones not yet committed), not fixtures.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from tests.test_build_offsets import _EXPECTED_KEYS

ROOT = Path(__file__).resolve().parent.parent


def _offset_files() -> list[Path]:
    out = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "--cached", "--others", "--exclude-standard", "--", "data/offsets"],
        capture_output=True, text=True, check=True,
    ).stdout.split()
    return sorted(ROOT / p for p in out if p.endswith(".jsonl"))


def test_offset_files_are_exactly_the_meetings_that_pass_every_gate():
    gates = json.loads((ROOT / "data/gates.json").read_text())
    passing = sorted(mid for mid, g in gates.items() if g["passed"])
    assert passing, "no meeting passes the gates"
    assert [p.stem for p in _offset_files()] == passing


def test_every_committed_offset_record_has_only_the_text_free_fields():
    n = 0
    for path in _offset_files():
        for line in path.read_text().splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            assert set(rec) == _EXPECTED_KEYS, f"{path.name}: {sorted(set(rec) ^ _EXPECTED_KEYS)}"
            assert rec["meeting_id"] == path.stem
            assert all(t is None or isinstance(t, (int, float)) for t in rec["word_times"])  # no words
            n += 1
    assert n >= 2000  # 2,056 records committed on 2026-12-08; a walk of nothing must not pass
