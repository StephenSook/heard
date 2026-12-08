"""evals/verify.py -- re-score a saved eval report from its rows and the labels.

    python -m evals.verify REPORT LABELS

Needs no key, no model and no index: each row keeps the status and the clip's
page and line range for every system, so the outcome of every question can be
worked out again with the frozen scorer (evals/score.py) and compared with the
stored outcomes and summary. Exit 0 only when everything matches.

rescore() takes the scorer as an argument, so a bundled copy of score.py (see
data/evidence/) can be checked the same way.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

CLIP_KEYS = ("page_start", "line_start", "page_end", "line_end")


def response_from_row(row: dict, name: str) -> dict:
    """Rebuild the fields the scorer reads for one system's stored response."""
    resp = {"status": row.get(name + "_status")}
    if resp["status"] == "play":
        resp["source_url"] = "same" if row.get(name + "_same_meeting") else "other"
        clip = row.get(name + "_clip")
        resp["clip"] = dict(zip(CLIP_KEYS, clip)) if isinstance(clip, list) else {}
    return resp


def rescore(report: dict, gold: dict, score=None) -> dict:
    """Work out every outcome again and compare with the report."""
    if score is None:
        from evals import score
    systems = list(report["config"]["systems"])
    rows, mismatches = [], set()
    for row in report["rows"]:
        g = gold.get(row["id"])
        new = {"id": row["id"]}
        for name in systems:
            new[name] = "error" if g is None else score.outcome(g, response_from_row(row, name), "same")
            if new[name] != row.get(name):
                mismatches.add(row["id"])
        rows.append(new)
    summary = score.summarize(rows, systems)
    return {
        "rows_match": not mismatches,
        "summary_match": summary == report["summary"],
        "mismatches": sorted(mismatches),
        "summary": summary,
    }


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main(argv: list[str] | None = None) -> int:
    from evals import score

    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2:
        print("usage: python -m evals.verify REPORT LABELS", file=sys.stderr)
        return 2
    report_path, labels_path = Path(args[0]), Path(args[1])
    report = json.loads(report_path.read_text())
    if sha256(labels_path) != report["config"]["labels_sha256"]:
        print("MISMATCH: the labels file is not the one this report was scored with")
        return 1
    result = rescore(report, score.load_gold(labels_path), score)
    s = result["summary"]
    for name, v in s["systems"].items():
        print(f"{name}: right {v['right']} of {s['n']} {v['interval95']} wrong {v['wrong_clip']} missed {v['missed']} card {v['false_card']}")
    if "mcnemar" in s:
        m = s["mcnemar"]
        print(f"mcnemar vs {m['vs']}: b={m['b']} c={m['c']} p={m['p']:.4g}")
    ok = result["rows_match"] and result["summary_match"]
    print("MATCH" if ok else "MISMATCH: " + ", ".join(result["mismatches"] or ["summary"]))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
