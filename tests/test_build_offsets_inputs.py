"""tests/test_build_offsets_inputs.py -- build_offsets never destroys outputs over missing inputs.

A missing timing file or PDF is a missing input, not a failed meeting: the committed
offsets file and its gate entry stay as they are, and the run exits non-zero. An empty
or missing --timing-dir refuses before any file is touched. No Docling needed.
"""
from __future__ import annotations

import json
import sys

import pytest

import pipeline.build_offsets as bo

MANIFEST = "meeting_id,condition,date,video_ids,transcript_pdf_url,transcript_pages\n"
ROW_A = "CA,Cond A,2020-01-01,vidA1 vidA2,https://example.org/a.pdf,1-10\n"
ROW_B = "CB,Cond B,2020-01-02,vidB1,https://example.org/b.pdf,1-10\n"


@pytest.fixture()
def data(tmp_path, monkeypatch):
    d = tmp_path / "data"
    (d / "offsets").mkdir(parents=True)
    (d / "meetings.csv").write_text(MANIFEST + ROW_A + ROW_B)
    for mid in ("CA", "CB"):
        (d / "offsets" / f"{mid}.jsonl").write_text('{"meeting_id": "%s"}\n' % mid)
    gates = {"CA": {"meeting_id": "CA", "passed": True}, "CB": {"meeting_id": "CB", "passed": True}}
    (d / "gates.json").write_text(json.dumps(gates, indent=2) + "\n")
    monkeypatch.setattr(bo, "_DATA_DIR", d)
    monkeypatch.setattr(bo, "_OFFSETS_DIR", d / "offsets")
    monkeypatch.setattr(bo, "_ROLES_DIR", d / "roles")
    monkeypatch.setattr(bo, "_GATES_PATH", d / "gates.json")
    monkeypatch.setattr(bo, "_CACHE_DIR", d / "turns")
    monkeypatch.setattr(bo, "_RAW_DIR", d / "raw")
    return d


def _snapshot(d):
    return {p.name: p.read_bytes() for p in sorted((d / "offsets").iterdir())}, (d / "gates.json").read_bytes()


def _run(monkeypatch, timing_dir, *only):
    argv = ["build_offsets", "--timing-dir", str(timing_dir)]
    if only:
        argv += ["--only", *only]
    monkeypatch.setattr(sys, "argv", argv)
    with pytest.raises(SystemExit) as exc:
        bo.main()
    return exc.value.code


def test_empty_timing_dir_refuses_and_touches_nothing(data, tmp_path, monkeypatch):
    empty = tmp_path / "timing"
    empty.mkdir()
    before = _snapshot(data)
    assert _run(monkeypatch, empty) not in (0, None)
    assert _snapshot(data) == before
    assert not (data / "roles").exists() and not (data / "turns").exists()


def test_missing_timing_dir_refuses_and_touches_nothing(data, tmp_path, monkeypatch):
    before = _snapshot(data)
    assert _run(monkeypatch, tmp_path / "nope") not in (0, None)
    assert _snapshot(data) == before


def test_partial_timing_keeps_outputs_and_exits_nonzero(data, tmp_path, monkeypatch):
    # CA has one of its two timing files; CB has its only file but no PDF.
    timing = tmp_path / "timing"
    timing.mkdir()
    (timing / "vidA1.json").write_text("{}")
    (timing / "vidB1.json").write_text("{}")
    before = _snapshot(data)
    assert _run(monkeypatch, timing) == 1
    offsets, gates = _snapshot(data)
    assert offsets == before[0]
    assert json.loads(gates) == json.loads(before[1])


def test_build_error_keeps_outputs_and_exits_nonzero(data, tmp_path, monkeypatch):
    # Every input is present, but the build raises (e.g. a timing file removed mid-run).
    timing = tmp_path / "timing"
    timing.mkdir()
    for vid in ("vidA1", "vidA2", "vidB1"):
        (timing / f"{vid}.json").write_text("{}")
    (data / "raw").mkdir()
    for mid in ("CA", "CB"):
        (data / "raw" / f"{mid}.pdf").write_bytes(b"%PDF-1.4\n")

    def boom(*args, **kwargs):
        raise FileNotFoundError("timing file vanished")

    monkeypatch.setattr(bo, "build_meeting", boom)
    before = _snapshot(data)
    assert _run(monkeypatch, timing) == 1
    offsets, gates = _snapshot(data)
    assert offsets == before[0]
    assert json.loads(gates) == json.loads(before[1])


def test_a_failed_write_never_leaves_a_truncated_offsets_file(data, tmp_path, monkeypatch):
    timing = tmp_path / "timing"
    timing.mkdir()
    for vid in ("vidA1", "vidA2", "vidB1"):
        (timing / f"{vid}.json").write_text("{}")
    (data / "raw").mkdir()
    for mid in ("CA", "CB"):
        (data / "raw" / f"{mid}.pdf").write_bytes(b"%PDF-1.4\n")
    # The second record cannot be written (stands in for a full disk mid-write).
    monkeypatch.setattr(bo, "build_meeting", lambda *a, **k: ([{"ok": 1}, object()], {"passed": True}, []))
    monkeypatch.setattr(bo, "write_roles", lambda *a, **k: None)
    before = _snapshot(data)[0]
    monkeypatch.setattr(sys, "argv", ["build_offsets", "--timing-dir", str(timing), "--only", "CA"])
    with pytest.raises(TypeError):
        bo.main()
    assert _snapshot(data)[0] == before
    assert not list((data / "offsets").glob("*.tmp"))
