# chorus_dev.py -- DEV-ONLY: what "Hear more patients" (api.ask.more, B61) returns.
#
# For each dev question on an indexed meeting, this runs the real more() chain with
# played_meeting set to the question's own meeting (the meeting the first clip came from in
# the scoped setting) and records every extra clip it returns. It never touches the test
# split. The committed JSON holds clip ids and counts only; the passage words, which two AI
# readers label (does this clip answer the question?), go to a private file outside the repo.
#
# Run from the repo root:
#   OPENROUTER_API_KEY=... .venv/bin/python -m evals.chorus_dev --private PATH_OUTSIDE_REPO
import argparse
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

HEARD = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HEARD))
from evals.run import TEST_SHA256, load_questions, sha256  # noqa: E402

OUT = HEARD / "evals/results/dev-chorus-20261209.json"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--private", type=Path, required=True,
                    help="JSON with the passage words, written OUTSIDE the repo")
    args = ap.parse_args(argv)
    if HEARD in args.private.resolve().parents:
        print("refusing: the private file must be outside the repo", file=sys.stderr)
        return 2
    qpath = HEARD / "evals/split/dev.tsv"
    if sha256(qpath) == TEST_SHA256:
        print("refusing: that is the test split", file=sys.stderr)
        return 2

    from api.app import build_deps
    from api.ask import more

    deps = build_deps(HEARD, os.environ)
    indexed = deps.indexed if deps.indexed is not None else frozenset(deps.meetings)
    questions = [q for q in load_questions(qpath) if q["meeting_id"] in indexed]

    rows, private = [], []
    start = time.time()
    for q in questions:
        out = more(q["question"], deps, q["meeting_id"])
        clips = out.get("clips", []) if out.get("status") == "more" else []
        rows.append({
            "id": q["id"],
            "status": out.get("status"),
            "clips": [c["clip"]["id"] for c in clips],
        })
        for c in clips:
            private.append({
                "question_id": q["id"],
                "question": q["question"],
                "clip_id": c["clip"]["id"],
                "label": c["label"],
                "words": " ".join(c["clip"]["words"]),
            })

    statuses = Counter(r["status"] for r in rows)
    per_question = Counter(len(r["clips"]) for r in rows)
    summary = {
        "questions": len(rows),
        "statuses": dict(statuses),
        "extra_clips": sum(len(r["clips"]) for r in rows),
        "questions_by_extra_clip_count": {str(k): v for k, v in sorted(per_question.items())},
        "seconds": round(time.time() - start, 1),
    }
    OUT.write_text(json.dumps({"summary": summary, "rows": rows}, indent=1) + "\n")
    args.private.write_text(json.dumps(private, indent=1) + "\n")
    print(json.dumps(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main())
