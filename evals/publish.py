"""evals/publish.py -- copy one verified eval report into the shipped evidence bundle.

    python -m evals.publish REPORT LABELS --name dev

Writes data/evidence/<name>.json, data/evidence/<name>-labels.tsv, byte copies of
evals/score.py and evals/verify.py, and data/evidence/manifest.json with the
sha256 of each file. Refuses unless evals.verify matches the report and labels.
The report holds page and line numbers only, never transcript words.

PREREG: the name "test" is only for the report of the single --final run; its
labels go public at the same time (rule 5).
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from evals import score
from evals.verify import rescore, sha256

ROOT = Path(__file__).resolve().parent.parent
EVIDENCE = ROOT / "data/evidence"


def publish(report_path: Path, labels_path: Path, name: str, out_dir: Path = EVIDENCE) -> dict:
    """Verify, copy and hash. Returns the new manifest. Raises ValueError on refusal."""
    if not name.isalnum():
        raise ValueError("name must be letters and digits")
    report = json.loads(Path(report_path).read_text())
    if sha256(labels_path) != report["config"]["labels_sha256"]:
        raise ValueError("labels file is not the one this report was scored with")
    if name == "test" and report["config"].get("split") != "test":
        raise ValueError("only the --final report may be published as test")
    result = rescore(report, score.load_gold(Path(labels_path)), score)
    if not (result["rows_match"] and result["summary_match"]):
        raise ValueError("report does not re-score to its stored outcomes")
    out_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(report_path, out_dir / f"{name}.json")
    shutil.copyfile(labels_path, out_dir / f"{name}-labels.tsv")
    for mod in ("score.py", "verify.py"):
        shutil.copyfile(ROOT / "evals" / mod, out_dir / mod)
    manifest_path = out_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {"splits": {}}
    manifest["splits"][name] = {
        "report": {"path": f"{name}.json", "sha256": sha256(out_dir / f"{name}.json")},
        "labels": {"path": f"{name}-labels.tsv", "sha256": sha256(out_dir / f"{name}-labels.tsv")},
    }
    manifest["scorer_sha256"] = sha256(out_dir / "score.py")
    manifest["verify_sha256"] = sha256(out_dir / "verify.py")
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("report", type=Path)
    ap.add_argument("labels", type=Path)
    ap.add_argument("--name", required=True)
    args = ap.parse_args(argv)
    try:
        manifest = publish(args.report, args.labels, args.name)
    except ValueError as exc:
        print(f"refusing: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(manifest["splits"][args.name]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
