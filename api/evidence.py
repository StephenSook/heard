"""api/evidence.py -- recompute the published eval numbers from frozen files.

GET /api/evidence needs no key, no model and no network. It reads
data/evidence/manifest.json, checks the sha256 of every file it names, loads the
bundled scorer (data/evidence/score.py, a byte copy of evals/score.py) and the
bundled verifier, and re-scores every question of every published split from its
stored clip range and the labels. It also checks that the bundled gate report is
the data/gates.json that ships with the app. Anyone can run the same check from a
clone:

    python -m evals.verify data/evidence/<split>.json data/evidence/<split>-labels.tsv \
        data/evidence/<split>-questions.tsv data/evidence/<split>-gates.json
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

EVIDENCE_DIR = "data/evidence"
# The main results: any problem with these makes the whole evidence page unavailable.
PRIMARY_SPLITS = ("dev", "test")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _checked(base: Path, entry: dict) -> Path:
    path = base / entry["path"]
    if path.parent != base or _sha256(path) != entry["sha256"]:
        raise ValueError(f"hash mismatch: {entry['path']}")
    return path


def load_evidence(root: Path) -> dict:
    """Return the recomputed numbers for every published split. Raises on any mismatch."""
    base = (root / EVIDENCE_DIR).resolve()
    manifest = json.loads((base / "manifest.json").read_text())
    scorer_path, verify_path = base / "score.py", base / "verify.py"
    if _sha256(scorer_path) != manifest["scorer_sha256"] or _sha256(verify_path) != manifest["verify_sha256"]:
        raise ValueError("hash mismatch: bundled scorer or verifier")
    score = _load_module(scorer_path, "heard_evidence_score")
    verify = _load_module(verify_path, "heard_evidence_verify")
    splits, unavailable = {}, []
    for name, entry in sorted(manifest["splits"].items()):
        if name in PRIMARY_SPLITS:
            splits[name] = _split(root, base, name, entry, manifest, verify, score)
            continue
        # A later, smaller report (the Dec 9 addendum) must never take the main
        # results down with it: if it cannot be re-scored, it is left off the page.
        try:
            splits[name] = _split(root, base, name, entry, manifest, verify, score)
        except (OSError, ValueError, KeyError) as exc:
            unavailable.append({"split": name, "reason": str(exc)[:200]})
    return {"status": "ok", "splits": splits, "unavailable": unavailable}


def _split(root: Path, base: Path, name: str, entry: dict, manifest: dict, verify, score) -> dict:
    """Re-score one split from its frozen files. Raises on any mismatch it cannot report."""
    report_path = _checked(base, entry["report"])
    labels_path = _checked(base, entry["labels"])
    questions_path = _checked(base, entry["questions"])
    gates_path = _checked(base, entry["gates"])
    report = verify.load_json(report_path)  # refuses duplicate keys
    result = verify.verify(report, labels_path, questions_path, gates_path, score, expected_split=name)
    if result["summary"] is None:
        raise ValueError(f"{name}: " + "; ".join(result["errors"]))
    live_gates = root / "data/gates.json"
    changed_since_run: list[str] = []
    added_since_run: list[str] = []
    if live_gates.exists():
        bundled = verify.load_json(gates_path)
        live = verify.load_json(live_gates)
        bundled_pass = {k: v["passed"] for k, v in bundled.items()}
        live_pass = {k: v["passed"] for k, v in live.items()}
        if bundled_pass != live_pass:
            # A meeting that passed before but now fails is an error.
            # A meeting that failed before but now passes is not an error:
            # it was added after this run, so its questions were not scored.
            regressions = sorted(
                k for k in set(bundled_pass) | set(live_pass)
                if bundled_pass.get(k) is True and live_pass.get(k) is not True
            )
            added_since_run = sorted(
                k for k in set(bundled_pass) | set(live_pass)
                if bundled_pass.get(k) is not True and live_pass.get(k) is True
            )
            if regressions:
                result["ok"] = False
                result["errors"] = result["errors"] + [
                    "the bundled gate report differs from data/gates.json in which meetings pass: "
                    + ", ".join(regressions)
                ]
        if bundled != live:
            changed_since_run = sorted(
                k for k in set(bundled) | set(live)
                if bundled.get(k) != live.get(k)
                and k not in added_since_run
            )
    summary = result["summary"]
    return {
        "split": report["config"]["split"],
        "n": summary["n"],
        "systems": summary["systems"],
        "mcnemar": summary.get("mcnemar"),
        "excluded": {kind: len(ids) for kind, ids in report["excluded"].items()},
        "recomputed_matches": result["ok"],
        "problems": result["errors"],
        "changed_since_run": changed_since_run,
        "added_since_run": added_since_run,
        "files": {
            kind: {"path": f"{EVIDENCE_DIR}/{entry[kind]['path']}", "sha256": entry[kind]["sha256"]}
            for kind in ("report", "labels", "questions", "gates")
        } | {"scorer": {"path": f"{EVIDENCE_DIR}/score.py", "sha256": manifest["scorer_sha256"]}},
        "check_offline": "python -m evals.verify " + " ".join(
            f"{EVIDENCE_DIR}/{entry[kind]['path']}" for kind in ("report", "labels", "questions", "gates")
        ),
    }
