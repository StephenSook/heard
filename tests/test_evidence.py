"""Tests for api/evidence.py and GET /api/evidence. No key, no model, no network."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.app import ROOT, create_app
from api.evidence import load_evidence

BUNDLE = ROOT / "data/evidence"


def test_bundled_scorer_and_verifier_are_byte_copies():
    assert (BUNDLE / "score.py").read_bytes() == (ROOT / "evals/score.py").read_bytes()
    assert (BUNDLE / "verify.py").read_bytes() == (ROOT / "evals/verify.py").read_bytes()


def test_committed_bundle_recomputes_and_matches():
    out = load_evidence(ROOT)
    assert out["status"] == "ok"
    dev = out["splits"]["dev"]
    assert dev["recomputed_matches"] is True
    assert dev["split"] == "dev"
    assert set(dev["systems"]) == {"engine", "keyword", "never"}
    published = json.loads((BUNDLE / "dev.json").read_text())["summary"]
    assert dev["systems"] == published["systems"] and dev["mcnemar"] == published["mcnemar"]
    assert dev["check_offline"] == "python -m evals.verify data/evidence/dev.json data/evidence/dev-labels.tsv data/evidence/dev-questions.tsv data/evidence/dev-gates.json"
    assert dev["problems"] == [] and dev["excluded"] == {"not_indexed": 27, "unlabeled": 0, "disputed": 2}


def _copy_root(tmp_path: Path) -> Path:
    root = tmp_path / "root"
    shutil.copytree(BUNDLE, root / "data/evidence")
    return root


@pytest.mark.parametrize("target", ["dev.json", "dev-labels.tsv", "dev-questions.tsv", "dev-gates.json", "score.py", "verify.py"])
def test_one_changed_byte_is_refused(tmp_path, target):
    root = _copy_root(tmp_path)
    path = root / "data/evidence" / target
    data = bytearray(path.read_bytes())
    data[-2] = ord("0") if data[-2] != ord("0") else ord("1")
    path.write_bytes(bytes(data))
    with pytest.raises(ValueError):
        load_evidence(root)


def test_a_rehashed_but_wrong_outcome_reports_no_match(tmp_path):
    import hashlib
    root = _copy_root(tmp_path)
    ev = root / "data/evidence"
    report = json.loads((ev / "dev.json").read_text())
    row = next(r for r in report["rows"] if r["engine"] == "missed")
    row["engine"] = "right_clip"
    (ev / "dev.json").write_text(json.dumps(report))
    manifest = json.loads((ev / "manifest.json").read_text())
    manifest["splits"]["dev"]["report"]["sha256"] = hashlib.sha256((ev / "dev.json").read_bytes()).hexdigest()
    (ev / "manifest.json").write_text(json.dumps(manifest))
    out = load_evidence(root)["splits"]["dev"]
    assert out["recomputed_matches"] is False and out["problems"]


def _client(evidence_factory):
    return TestClient(create_app(lambda: None, lambda: [], evidence_factory=evidence_factory))


def test_route_serves_the_evidence_no_store_and_never_loads_deps():
    r = _client(lambda: load_evidence(ROOT)).get("/api/evidence")
    assert r.status_code == 200
    assert r.headers["cache-control"] == "no-store"
    assert r.json()["splits"]["dev"]["recomputed_matches"] is True


def test_route_says_unavailable_when_loading_fails():
    def broken():
        raise ValueError("hash mismatch")

    r = _client(broken).get("/api/evidence")
    assert r.status_code == 200
    assert r.json() == {"status": "unavailable"}
