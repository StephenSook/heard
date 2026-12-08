"""evals/publish.py -- copy one verified eval report into the shipped evidence bundle.

    python -m evals.publish REPORT LABELS QUESTIONS --name dev|test

Writes data/evidence/<name>.json, <name>-labels.tsv, <name>-questions.tsv,
<name>-gates.json (a copy of data/gates.json), byte copies of evals/score.py and
evals/verify.py, and data/evidence/manifest.json with the sha256 of each file.
Refuses unless evals.verify passes all four checks, and unless the report was run
on the index that is here now (sha256 of data/index/chunks.jsonl and its meetings).

PREREG: "dev" must be the frozen dev questions file and "test" the frozen test
questions file (by sha256, not by any field in the report), and the test report
must be evals/results/final.json from the single --final run, scored with the
labels whose sha256 was committed as TEST_LABELS_SHA256 before that run. The
test labels and questions go public at the same time (rule 5). The bundle never holds a
second scorer: evals/score.py is frozen.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

from evals import score
from evals import run
from evals.run import DEV_SHA256, TEST_SHA256
from evals.verify import load_json, sha256, verify

ROOT = Path(__file__).resolve().parent.parent
EVIDENCE = ROOT / "data/evidence"
FROZEN = {"dev": DEV_SHA256, "test": TEST_SHA256}


def committed_gates() -> dict:
    """data/gates.json as committed at HEAD (so a changed gate report needs a visible commit)."""
    out = subprocess.run(["git", "-C", str(ROOT), "show", "HEAD:data/gates.json"],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def _write_json(obj, path: Path) -> None:
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")


def index_meetings(chunks: Path) -> list[str]:
    with open(chunks) as fh:
        return sorted({json.loads(line)["meeting_id"] for line in fh if line.strip()})


def publish(
    report_path: Path,
    labels_path: Path,
    questions_path: Path,
    name: str,
    out_dir: Path = EVIDENCE,
    gates_path: Path = ROOT / "data/gates.json",
    chunks_path: Path = ROOT / "data/index/chunks.jsonl",
) -> dict:
    """Verify, copy and hash. Returns the new manifest. Raises ValueError on refusal."""
    if name not in FROZEN:
        raise ValueError("name must be dev or test")
    if sha256(questions_path) != FROZEN[name]:
        raise ValueError(f"questions file is not the frozen {name} split")
    if name == "test" and Path(report_path).resolve() != (ROOT / "evals/results/final.json").resolve():
        raise ValueError("the test report must be evals/results/final.json from the single --final run")
    if name == "test" and (run.TEST_LABELS_SHA256 is None or sha256(labels_path) != run.TEST_LABELS_SHA256):
        raise ValueError("test labels must match TEST_LABELS_SHA256, committed before the final run")
    report = load_json(report_path)
    gates = load_json(gates_path)
    if gates != committed_gates():
        raise ValueError("the gate report differs from data/gates.json as committed at HEAD")
    if report.get("config", {}).get("split") != name:
        raise ValueError(f"report says it is not the {name} split")
    cfg = report.get("config", {})
    if sha256(chunks_path) != cfg.get("index_chunks_sha256") or index_meetings(chunks_path) != sorted(cfg.get("indexed_meetings", [])):
        raise ValueError("the report was not run on the index that is here now")
    result = verify(report, Path(labels_path), Path(questions_path), Path(gates_path), score)
    if not result["ok"]:
        raise ValueError("verify failed: " + "; ".join(result["errors"]))
    out_dir.mkdir(parents=True, exist_ok=True)
    for mod in ("score.py", "verify.py"):
        bundled = out_dir / mod
        if mod == "score.py" and bundled.exists() and bundled.read_bytes() != (ROOT / "evals" / mod).read_bytes():
            raise ValueError("the bundle already holds a different scorer")
    files = {
        "report": (report_path, f"{name}.json"),
        "labels": (labels_path, f"{name}-labels.tsv"),
        "questions": (questions_path, f"{name}-questions.tsv"),
        "gates": (gates_path, f"{name}-gates.json"),
    }
    # JSON is written again from what was parsed and checked, so no byte outside
    # the checked fields can ride along; the TSVs were checked column by column.
    _write_json(report, out_dir / files["report"][1])
    _write_json(gates, out_dir / files["gates"][1])
    for kind in ("labels", "questions"):
        shutil.copyfile(files[kind][0], out_dir / files[kind][1])
    for mod in ("score.py", "verify.py"):
        shutil.copyfile(ROOT / "evals" / mod, out_dir / mod)
    manifest_path = out_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {"splits": {}}
    manifest["splits"][name] = {kind: {"path": dest, "sha256": sha256(out_dir / dest)} for kind, (_, dest) in files.items()}
    manifest["scorer_sha256"] = sha256(out_dir / "score.py")
    manifest["verify_sha256"] = sha256(out_dir / "verify.py")
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("report", type=Path)
    ap.add_argument("labels", type=Path)
    ap.add_argument("questions", type=Path)
    ap.add_argument("--name", required=True, choices=sorted(FROZEN))
    args = ap.parse_args(argv)
    try:
        manifest = publish(args.report, args.labels, args.questions, args.name)
    except ValueError as exc:
        print(f"refusing: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(manifest["splits"][args.name]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
