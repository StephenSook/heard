"""evals/run.py -- run Heard and its baselines over a question split and score them.

Dev (tuning allowed):
    .venv/bin/python -m evals.run --split dev
Final (once, PREREG rule 2; refuses a second run and any file but the frozen test split):
    .venv/bin/python -m evals.run --final --questions PATH/test.tsv --labels PATH/test-labels.tsv

Each question runs scoped to its own meeting (decision D5), because the labels are
spans inside that meeting. Systems: "engine" (the real /ask chain), "keyword" (BM25
top passage when its score clears a threshold tuned on dev, else silence) and
"never" (always silent). Results keep page and line only, never transcript words.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Callable

from evals.score import clip_range, load_gold, outcome, summarize

ROOT = Path(__file__).resolve().parent.parent
TEST_SHA256 = "58bcd729fc5039fbef71e84850d6788e6de5892275733650c73f2de98b8bbcaf"
DEV_SHA256 = "e69ce8a640397d5fd3fbf10b569bb3f95c49adc42be28fce359e0543c737d60f"
# sha256 of the adjudicated test labels; committed BEFORE the single final run
# (PREREG rule 2), so the run and any publication are tied to labels fixed in git.
TEST_LABELS_SHA256: str | None = "7f87927c8adac52d4d7a0cd3d2dfd406fb38664f51618a53f74e4062c821c1e6"
SILENT = {"status": "silent"}

Answer = Callable[[str, str], dict]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_questions(path: Path) -> list[dict]:
    with open(path, newline="") as fh:
        return [
            {"id": r["id"], "question": r["question"], "meeting_id": r["id"].split("-")[0]}
            for r in csv.DictReader(fh, delimiter="\t")
        ]


def load_meetings(path: Path) -> dict[str, dict]:
    with open(path, newline="") as fh:
        return {r["meeting_id"]: r for r in csv.DictReader(fh)}


def load_chunks(index_dir: Path) -> list[dict]:
    with open(index_dir / "chunks.jsonl") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def play_response(chunk: dict, meeting: dict) -> dict:
    """The fields the scorer reads, shaped like the engine's play response."""
    return {
        "status": "play",
        "label": (
            "One person's experience. FDA patient meeting on " + meeting["condition"]
            + ", " + meeting["date"] + ", transcript page " + str(chunk["page_start"])
            + ", line " + str(chunk["line_start"])
        ),
        "source_url": meeting["transcript_pdf_url"],
        "clip": {k: chunk[k] for k in ("page_start", "line_start", "page_end", "line_end")},
    }


class KeywordBaseline:
    """BM25 over the whole index (same IDF as the engine), top chunk of one meeting."""

    def __init__(self, chunks: list[dict], meetings: dict[str, dict]) -> None:
        from rank_bm25 import BM25Okapi

        from pipeline.timing import tokens

        self._tokens = tokens
        self._chunks = chunks
        self._meetings = meetings
        self._bm25 = BM25Okapi([tokens(" ".join(c["words"])) for c in chunks])

    def top(self, question: str, meeting_id: str) -> tuple[float, dict | None]:
        q = self._tokens(question)
        if not q:
            return (0.0, None)
        scores = self._bm25.get_scores(q)
        best_i, best = None, 0.0
        for i, c in enumerate(self._chunks):
            if c["meeting_id"] == meeting_id and scores[i] > best:
                best_i, best = i, float(scores[i])
        return (best, None if best_i is None else self._chunks[best_i])

    def answer(self, question: str, meeting_id: str, threshold: float) -> dict:
        score, chunk = self.top(question, meeting_id)
        if chunk is None or score < threshold:
            return dict(SILENT)
        return play_response(chunk, self._meetings[meeting_id])


def tune_threshold(baseline: KeywordBaseline, items: list[dict], gold: dict, meetings: dict) -> float:
    """Pick the threshold with the most right answers on these items (dev only).

    Candidates are every top score plus infinity (never play); ties go to the
    lower threshold.
    """
    tops = [(baseline.top(it["question"], it["meeting_id"]), it) for it in items]
    candidates = sorted({s for (s, c), _ in tops if c is not None}) + [float("inf")]
    best_t, best_right = float("inf"), -1
    for t in candidates:
        right = 0
        for (s, c), it in tops:
            resp = dict(SILENT) if c is None or s < t else play_response(c, meetings[it["meeting_id"]])
            url = meetings[it["meeting_id"]]["transcript_pdf_url"]
            right += outcome(gold[it["id"]], resp, url) in ("right_clip", "honest_silence")
        if right > best_right:
            best_t, best_right = t, right
    return best_t


def score_split(
    questions: list[dict],
    gold: dict,
    meetings: dict[str, dict],
    indexed: set[str],
    systems: dict[str, Answer],
) -> dict:
    """Run every system on every scorable question and summarize."""
    excluded = {"not_indexed": [], "unlabeled": [], "disputed": []}
    rows = []
    for q in questions:
        if q["meeting_id"] not in indexed:
            excluded["not_indexed"].append(q["id"])
            continue
        g = gold.get(q["id"])
        if g is None:
            excluded["unlabeled"].append(q["id"])
            continue
        if g["verdict"] == "DISPUTED":
            excluded["disputed"].append(q["id"])
            continue
        url = meetings[q["meeting_id"]]["transcript_pdf_url"]
        row = {"id": q["id"], "meeting_id": q["meeting_id"], "gold": g["verdict"]}
        for name, fn in systems.items():
            try:
                resp = fn(q["question"], q["meeting_id"])
            except Exception as exc:  # a crash is scored, never hidden
                resp = {"status": "exception", "error": type(exc).__name__}
            row[name] = outcome(g, resp, url)
            row[name + "_status"] = resp.get("status")
            played = resp.get("status") == "play"
            rng = clip_range(resp) if played else None
            row[name + "_clip"] = list(rng) if rng is not None else None
            row[name + "_same_meeting"] = (resp.get("source_url") == url) if played else None
        rows.append(row)
    return {
        "rows": rows,
        "excluded": {k: sorted(v) for k, v in excluded.items()},
        "summary": summarize(rows, list(systems)),
    }


def engine_answer() -> Answer:
    """The real /ask chain (needs api.app from B17b, the index, and OPENROUTER_API_KEY)."""
    from api.app import build_deps
    from api.ask import ask

    deps = build_deps(ROOT, os.environ)
    return lambda question, meeting_id: ask(question, deps, meeting_id)


# The four meetings indexed after the final run (2026-12-09). Their sealed test
# questions were excluded from final.json as not indexed; the addendum runs them
# once, scored against the same pinned labels, and reports them separately.
ADDENDUM_MEETINGS = ("C03", "C07", "C15", "C22")
ADDENDUM_OUT = "addendum-20261209-new4.json"


def addendum_questions(questions: list[dict]) -> list[dict]:
    """The test questions for ADDENDUM_MEETINGS, in their original order."""
    return [q for q in questions if q["meeting_id"] in ADDENDUM_MEETINGS]


def final_keyword_threshold(final: dict) -> float:
    """The keyword threshold the single final run used (inf means never play)."""
    t = final["config"]["keyword_threshold"]
    return float("inf") if t is None else float(t)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev", choices=["dev"])
    ap.add_argument("--final", action="store_true")
    ap.add_argument("--addendum", action="store_true")
    ap.add_argument("--questions", type=Path)
    ap.add_argument("--labels", type=Path)
    ap.add_argument("--index", type=Path, default=ROOT / "data/index")
    ap.add_argument("--systems", default="engine,keyword,never")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args(argv)
    results = ROOT / "evals/results"

    if args.addendum:
        if args.final or args.out is not None:
            print("refusing: the addendum always writes its own file and is not the final run", file=sys.stderr)
            return 2
        if args.questions is None or args.labels is None:
            print("--addendum needs --questions and --labels", file=sys.stderr)
            return 2
        if sha256(args.questions) != TEST_SHA256 or sha256(args.labels) != TEST_LABELS_SHA256:
            print("refusing: the addendum uses only the frozen test split and the pinned test labels", file=sys.stderr)
            return 2
        out = results / ADDENDUM_OUT
        if out.exists():
            print(f"refusing: {out} exists; the addendum runs once", file=sys.stderr)
            return 2
        tuned = final_keyword_threshold(json.loads((results / "final.json").read_text()))
        questions_path, labels_path = args.questions, args.labels
    elif args.final:
        if args.questions is None or args.labels is None:
            print("--final needs --questions and --labels", file=sys.stderr)
            return 2
        if sha256(args.questions) != TEST_SHA256:
            print("refusing: questions file is not the frozen test split", file=sys.stderr)
            return 2
        if TEST_LABELS_SHA256 is None or sha256(args.labels) != TEST_LABELS_SHA256:
            print("refusing: commit TEST_LABELS_SHA256 for the adjudicated test labels first", file=sys.stderr)
            return 2
        if args.out is not None:
            print("refusing: the final run always writes evals/results/final.json", file=sys.stderr)
            return 2
        out = results / "final.json"
        for done in (out, ROOT / "data/evidence/test.json"):
            if done.exists():
                print(f"refusing: {done} exists; the final run happens once", file=sys.stderr)
                return 2
        saved = json.loads((results / "dev-keyword-threshold.json").read_text())["threshold"]
        tuned = float("inf") if saved is None else float(saved)
        questions_path, labels_path = args.questions, args.labels
    else:
        questions_path = args.questions or ROOT / "evals/split/dev.tsv"
        labels_path = args.labels or ROOT / "evals/labels/dev.tsv"
        if sha256(questions_path) == TEST_SHA256:
            print("refusing: the test split runs only with --final", file=sys.stderr)
            return 2
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        out = args.out or results / f"dev-{stamp}.json"
        if out.resolve() == (results / "final.json").resolve():
            print("refusing: only the --final run writes final.json", file=sys.stderr)
            return 2
        tuned = None

    questions = load_questions(questions_path)
    if args.addendum:
        questions = addendum_questions(questions)
    gold = load_gold(labels_path)
    meetings = load_meetings(ROOT / "data/meetings.csv")
    chunks = load_chunks(args.index)
    indexed = {c["meeting_id"] for c in chunks}
    keyword = KeywordBaseline(chunks, meetings)
    scorable = [
        q for q in questions
        if q["meeting_id"] in indexed and gold.get(q["id"], {}).get("verdict") in ("ANSWER", "NONE")
    ]
    if tuned is None:
        tuned = tune_threshold(keyword, scorable, gold, meetings)

    names = [s for s in args.systems.split(",") if s]
    systems: dict[str, Answer] = {}
    for name in names:
        if name == "engine":
            systems["engine"] = engine_answer()
        elif name == "keyword":
            systems["keyword"] = lambda q, m, t=tuned: keyword.answer(q, m, t)
        elif name == "never":
            systems["never"] = lambda q, m: dict(SILENT)
        else:
            print(f"unknown system {name}", file=sys.stderr)
            return 2

    report = score_split(questions, gold, meetings, indexed, systems)
    report["config"] = {
        "split": "test-addendum" if args.addendum else ("test" if args.final else "dev"),
        "questions_sha256": sha256(questions_path),
        "labels_sha256": sha256(labels_path),
        "index_chunks_sha256": sha256(args.index / "chunks.jsonl"),
        "keyword_threshold": None if tuned == float("inf") else tuned,
        "keyword_never_plays": tuned == float("inf"),
        "systems": list(systems),
        "indexed_meetings": sorted(indexed),
        "scorer_sha256": sha256(ROOT / "evals/score.py"),
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n")
    if not args.final and not args.addendum:
        out.with_name("dev-keyword-threshold.json").write_text(
            json.dumps({"threshold": None if tuned == float("inf") else tuned, "from": out.name}) + "\n"
        )
    s = report["summary"]
    for name, v in s["systems"].items():
        print(f"{name}: right {v['right']} of {s['n']} {v['interval95']} wrong {v['wrong_clip']} missed {v['missed']} card {v['false_card']} err {v['error']}")
    if "mcnemar" in s:
        print(f"mcnemar vs {s['mcnemar']['vs']}: b={s['mcnemar']['b']} c={s['mcnemar']['c']} p={s['mcnemar']['p']:.4g}")
    print("excluded:", {k: len(v) for k, v in report["excluded"].items()}, "->", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
