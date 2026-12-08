# diag_unscoped.py -- DEV-ONLY diagnostic: how Heard does when no meeting is picked.
#
# The sealed test (evals/README.md) asks each question inside its own meeting. The live page
# searches all 20 meetings when no tape is picked. This runs the real ask() chain on the dev
# split with meeting_id=None and scores it with the frozen scorer (a right clip must come from
# the question's own meeting, so a relevant answer from another meeting counts as wrong).
# It never touches the test split. Prints counts only; rows go to a private JSON.
#
# Run from the repo root:  OPENROUTER_API_KEY=... .venv/bin/python -m evals.diag_unscoped
import json
import sys
from collections import Counter
from pathlib import Path

HEARD = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HEARD))
from evals.run import (  # noqa: E402
    engine_answer, load_chunks, load_meetings, load_questions, score_split, sha256, TEST_SHA256,
)
from evals.score import load_gold  # noqa: E402

OUT = HEARD / "evals/results/dev-unscoped-20261208.json"


def main() -> int:
    qpath = HEARD / "evals/split/dev.tsv"
    if sha256(qpath) == TEST_SHA256:
        print("refusing: that is the test split", file=sys.stderr)
        return 2
    questions = load_questions(qpath)
    gold = load_gold(HEARD / "evals/labels/dev.tsv")
    meetings = load_meetings(HEARD / "data/meetings.csv")
    indexed = {c["meeting_id"] for c in load_chunks(HEARD / "data/index")}
    engine = engine_answer()
    report = score_split(questions, gold, meetings, indexed,
                         {"unscoped": lambda q, m: engine(q, None)})
    rows = report["rows"]
    out = Counter(r["unscoped"] for r in rows)
    other = sum(1 for r in rows if r["unscoped_status"] == "play" and r["unscoped_same_meeting"] is False)
    errors = sum(1 for r in rows if r["unscoped_status"] not in ("play", "silent", "card"))
    right = out.get("right_clip", 0) + out.get("honest_silence", 0)
    summary = {"n": len(rows), "right": right, "outcomes": dict(out),
               "played_another_meeting": other, "non_answers": errors,
               "labels_sha256": sha256(HEARD / "evals/labels/dev.tsv"),
               "index_chunks_sha256": sha256(HEARD / "data/index/chunks.jsonl")}
    OUT.write_text(json.dumps({"summary": summary, "rows": rows}, indent=2) + "\n")
    print(json.dumps(summary))
    return 0 if errors == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
