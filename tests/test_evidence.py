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
    assert isinstance(dev["changed_since_run"], list)
    assert isinstance(dev["added_since_run"], list)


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


def test_bundled_gates_must_match_the_shipped_gate_report(tmp_path):
    root = _copy_root(tmp_path)
    live = json.loads((ROOT / "data/gates.json").read_text())
    (root / "data/gates.json").write_text(json.dumps(live))
    # pass/fail map matches bundled -- recomputed_matches stays True
    assert load_evidence(root)["splits"]["dev"]["recomputed_matches"] is True
    passed = next(k for k, v in live.items() if v["passed"])
    live[passed]["passed"] = False  # a meeting that passed now fails -- regression
    (root / "data/gates.json").write_text(json.dumps(live))
    out = load_evidence(root)["splits"]["dev"]
    assert out["recomputed_matches"] is False
    assert "differs from data/gates.json" in " ".join(out["problems"])


def test_fail_to_pass_gives_ok_true_and_added_since_run(tmp_path):
    """A meeting going from fail to pass in the live gates gives ok True and
    appears in added_since_run, not in changed_since_run."""
    import copy
    root = _copy_root(tmp_path)
    bundled_path = root / "data/evidence" / "dev-gates.json"
    bundled = json.loads(bundled_path.read_text())
    live = copy.deepcopy(bundled)
    failed = next(k for k, v in live.items() if not v["passed"])
    live[failed]["passed"] = True
    (root / "data/gates.json").write_text(json.dumps(live))
    out = load_evidence(root)["splits"]["dev"]
    assert out["recomputed_matches"] is True
    assert failed in out["added_since_run"]
    assert failed not in out["changed_since_run"]


def test_changed_since_run_when_only_counts_differ(tmp_path):
    """When pass/fail results match but a meeting's counts changed, recomputed_matches is
    True and changed_since_run lists the affected meeting ids."""
    import copy
    root = _copy_root(tmp_path)
    bundled_path = root / "data/evidence" / "dev-gates.json"
    bundled = json.loads(bundled_path.read_text())
    live = copy.deepcopy(bundled)
    # Change only C26's records count -- pass value unchanged
    live["C26"]["records"] = live["C26"]["records"] + 11
    (root / "data/gates.json").write_text(json.dumps(live))
    out = load_evidence(root)["splits"]["dev"]
    assert out["recomputed_matches"] is True
    assert out["changed_since_run"] == ["C26"]


def test_changed_since_run_empty_when_gates_identical(tmp_path):
    """When the live gates.json is identical to the bundled one, changed_since_run is []."""
    root = _copy_root(tmp_path)
    bundled_path = root / "data/evidence" / "dev-gates.json"
    (root / "data/gates.json").write_text(bundled_path.read_text())
    out = load_evidence(root)["splits"]["dev"]
    assert out["recomputed_matches"] is True
    assert out["changed_since_run"] == []


def test_a_duplicate_key_in_the_report_is_refused(tmp_path):
    import hashlib
    root = _copy_root(tmp_path)
    ev = root / "data/evidence"
    text = (ev / "dev.json").read_text()
    (ev / "dev.json").write_text(text.replace('"split": "dev"', '"split": "some words", "split": "dev"', 1))
    manifest = json.loads((ev / "manifest.json").read_text())
    manifest["splits"]["dev"]["report"]["sha256"] = hashlib.sha256((ev / "dev.json").read_bytes()).hexdigest()
    (ev / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="duplicate key"):
        load_evidence(root)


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


def test_addendum_split_recomputes_and_matches():
    # The Dec 9 addendum: the sealed test questions of the 4 meetings added
    # after the final run, scored once (evals/run.py --addendum).
    add = load_evidence(ROOT)["splits"]["test-addendum"]
    assert add["recomputed_matches"] is True and add["problems"] == []
    assert add["split"] == "test-addendum" and add["n"] == 20
    assert add["systems"]["engine"]["right"] == 8
    assert add["systems"]["keyword"]["right"] == 0
    assert add["excluded"] == {"not_indexed": 0, "unlabeled": 0, "disputed": 0}
    published = json.loads((ROOT / "evals/results/addendum-20261209-new4.json").read_text())
    assert (BUNDLE / "test-addendum.json").read_bytes() == (ROOT / "evals/results/addendum-20261209-new4.json").read_bytes()
    assert add["systems"] == published["summary"]["systems"]


def test_verifier_addendum_meetings_match_the_run():
    from evals import run, verify
    assert tuple(verify.ADDENDUM_MEETINGS) == tuple(run.ADDENDUM_MEETINGS)


def test_addendum_report_missing_a_question_is_refused():
    from evals import verify
    report = json.loads((BUNDLE / "test-addendum.json").read_text())
    report["rows"] = report["rows"][1:]
    gold = __import__("evals.score", fromlist=["load_gold"]).load_gold(BUNDLE / "test-labels.tsv")
    import csv
    with open(BUNDLE / "test-questions.tsv", newline="") as fh:
        qids = [r["id"] for r in csv.DictReader(fh, delimiter="\t")]
    assert "rows are not exactly the scorable questions" in verify.cohort_errors(report, gold, qids)


def _test_question_ids():
    import csv
    with open(BUNDLE / "test-questions.tsv", newline="") as fh:
        return [r["id"] for r in csv.DictReader(fh, delimiter="\t")]


def test_manifest_key_must_match_the_report_split(tmp_path):
    # Codex review of C90: pointing the addendum entry at the main test report
    # must not show 41 of 107 under the addendum heading.
    root = _copy_root(tmp_path)
    ev = root / "data/evidence"
    m = json.loads((ev / "manifest.json").read_text())
    m["splits"]["test-addendum"]["report"] = m["splits"]["test"]["report"]
    m["splits"]["test-addendum"]["gates"] = m["splits"]["test"]["gates"]
    (ev / "manifest.json").write_text(json.dumps(m))
    out = load_evidence(root)
    assert "test-addendum" not in out["splits"]
    assert [u["split"] for u in out["unavailable"]] == ["test-addendum"]
    assert out["splits"]["test"]["recomputed_matches"] is True


def test_verify_refuses_a_report_from_another_split():
    from evals import score, verify
    report = verify.load_json(BUNDLE / "test.json")
    res = verify.verify(report, BUNDLE / "test-labels.tsv", BUNDLE / "test-questions.tsv",
                        BUNDLE / "test-gates.json", score, expected_split="test-addendum")
    assert res["summary"] is None and any("expected split" in e for e in res["errors"])


def test_addendum_needs_its_four_meetings_indexed():
    from evals import score, verify
    report = json.loads((BUNDLE / "test-addendum.json").read_text())
    report["config"]["indexed_meetings"] = [m for m in report["config"]["indexed_meetings"] if m != "C03"]
    errs = verify.cohort_errors(report, score.load_gold(BUNDLE / "test-labels.tsv"), _test_question_ids())
    assert any("addendum meetings" in e for e in errs)


def test_a_broken_addendum_keeps_dev_and_test(tmp_path):
    root = _copy_root(tmp_path)
    (root / "data/evidence/test-addendum-gates.json").unlink()
    out = load_evidence(root)
    assert out["status"] == "ok"
    assert out["splits"]["test"]["recomputed_matches"] is True and out["splits"]["dev"]["recomputed_matches"] is True
    assert "test-addendum" not in out["splits"]
    assert [u["split"] for u in out["unavailable"]] == ["test-addendum"]
