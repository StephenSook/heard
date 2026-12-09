"""evals/verify.py -- re-score a saved eval report from its rows and the labels.

    python -m evals.verify REPORT LABELS QUESTIONS GATES

Needs no key, no model and no index. It checks, in order:
  1. the labels, questions and scorer files are the ones the report names
     (sha256 in report["config"]); if a manifest.json sits beside the report,
     the report and labels also match the manifest;
  2. the report and the labels hold only the expected fields and value types
     (page and line numbers, ids and outcomes; never free text);
  3. the report's indexed meetings are exactly the meetings that pass every
     ingest gate in the public gate report (data/gates.json), and every question
     in the questions file appears exactly once, either as a row or under the one
     exclusion it earns (meeting not indexed, unlabeled, disputed), recomputed
     from the labels and those meetings;
  4. every system's outcome, worked out again with the frozen scorer from the
     stored status and clip range, equals the stored outcome, and the summary
     equals the stored summary.
Exit 0 only when all four pass.

verify() takes the scorer as an argument, so a bundled copy of score.py (see
data/evidence/) is checked the same way: its own bytes must hash to the
report's scorer_sha256.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
from pathlib import Path

CLIP_KEYS = ("page_start", "line_start", "page_end", "line_end")
OUTCOMES = {"right_clip", "honest_silence", "wrong_clip", "missed", "false_card", "error"}
STATUSES = {"play", "silent", "card", "resting", "invalid", "exception", None}
LABEL_HEADER = ["id", "labeler", "verdict", "rank", "page", "line_start", "page_end", "line_end"]
QUESTION_HEADER = ["id", "condition", "question"]
ID = re.compile(r"^C\d\d-\d\d$")
MEETING = re.compile(r"^C\d\d$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
# The Dec 9 addendum scored only the sealed test questions of the meetings added
# after the final run (evals/run.py ADDENDUM_MEETINGS; a test keeps the two equal).
ADDENDUM_SPLIT = "test-addendum"
ADDENDUM_MEETINGS = ("C03", "C07", "C15", "C22")
CONFIG_KEYS = {
    "split", "questions_sha256", "labels_sha256", "index_chunks_sha256", "keyword_threshold",
    "keyword_never_plays", "systems", "indexed_meetings", "scorer_sha256",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def response_from_row(row: dict, name: str) -> dict:
    """Rebuild the fields the scorer reads for one system's stored response."""
    resp = {"status": row.get(name + "_status")}
    if resp["status"] == "play":
        resp["source_url"] = "same" if row.get(name + "_same_meeting") else "other"
        clip = row.get(name + "_clip")
        resp["clip"] = dict(zip(CLIP_KEYS, clip)) if isinstance(clip, list) else {}
    return resp


def schema_errors(report: dict) -> list[str]:
    """Fields and value types of the report; nothing else may ride along."""
    errs = []
    if not isinstance(report, dict) or set(report) != {"rows", "excluded", "summary", "config"}:
        return ["report keys must be exactly rows, excluded, summary, config"]
    cfg = report["config"]
    if not isinstance(cfg, dict) or set(cfg) != CONFIG_KEYS:
        return ["config keys are not the expected set"]
    systems = cfg["systems"]
    if not (isinstance(systems, list) and systems and all(isinstance(s, str) and s.isalpha() for s in systems)):
        return ["config.systems must be a list of plain names"]
    if cfg["split"] not in ("dev", "test", ADDENDUM_SPLIT):
        errs.append("config.split must be dev, test or " + ADDENDUM_SPLIT)
    for k in ("questions_sha256", "labels_sha256", "index_chunks_sha256", "scorer_sha256"):
        if not (isinstance(cfg[k], str) and HEX64.match(cfg[k])):
            errs.append(f"config.{k} is not a sha256")
    if not (isinstance(cfg["indexed_meetings"], list) and all(isinstance(m, str) and MEETING.match(m) for m in cfg["indexed_meetings"])):
        errs.append("config.indexed_meetings must be meeting ids")
    if not (cfg["keyword_threshold"] is None or isinstance(cfg["keyword_threshold"], (int, float))):
        errs.append("config.keyword_threshold must be a number or null")
    if not isinstance(cfg["keyword_never_plays"], bool):
        errs.append("config.keyword_never_plays must be true or false")
    exc = report["excluded"]
    if not (isinstance(exc, dict) and set(exc) == {"not_indexed", "unlabeled", "disputed"}
            and all(isinstance(v, list) and all(isinstance(i, str) and ID.match(i) for i in v) for v in exc.values())):
        errs.append("excluded must hold three lists of question ids")
    row_keys = {"id", "meeting_id", "gold"} | {s + suffix for s in systems for suffix in ("", "_status", "_clip", "_same_meeting")}
    if not isinstance(report["rows"], list):
        return errs + ["rows must be a list"]
    for row in report["rows"]:
        if not isinstance(row, dict) or set(row) != row_keys:
            errs.append("a row has unexpected or missing fields")
            continue
        if not (isinstance(row["id"], str) and ID.match(row["id"]) and row["meeting_id"] == row["id"].split("-")[0]):
            errs.append(f"bad row id {row['id']!r}")
        if row["gold"] not in ("ANSWER", "NONE"):
            errs.append(f"{row['id']}: gold must be ANSWER or NONE")
        for s in systems:
            clip, same = row[s + "_clip"], row[s + "_same_meeting"]
            if row[s] not in OUTCOMES or row[s + "_status"] not in STATUSES:
                errs.append(f"{row['id']}: bad outcome or status for {s}")
            if not (clip is None or (isinstance(clip, list) and len(clip) == 4
                                     and all(isinstance(x, int) and not isinstance(x, bool) for x in clip))):
                errs.append(f"{row['id']}: bad clip for {s}")
            if same not in (True, False, None):
                errs.append(f"{row['id']}: bad same_meeting for {s}")
    return errs


def tsv_errors(path: Path, header: list[str], label: bool) -> list[str]:
    """Exact columns; for labels, typed values only (numbers, ids, verdicts)."""
    with open(path, newline="") as fh:
        reader = csv.reader(fh, delimiter="\t")
        if next(reader, None) != header:
            return [f"{Path(path).name}: columns must be exactly {header}"]
        errs = []
        for n, row in enumerate(reader, 2):
            if len(row) != len(header) or not ID.match(row[0]):
                errs.append(f"{Path(path).name} line {n}: bad shape or id")
                continue
            if label:
                _, labeler, verdict, *nums = row
                if labeler not in ("claude", "codex") or verdict not in ("ANSWERED", "NONE"):
                    errs.append(f"{Path(path).name} line {n}: bad labeler or verdict")
                if not all(x == "" or re.fullmatch(r"[0-9]{1,4}", x) for x in nums):
                    errs.append(f"{Path(path).name} line {n}: page and line fields must be numbers")
        return errs


def _no_duplicate_keys(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"duplicate key {k!r}")
        out[k] = v
    return out


def load_json(path: Path):
    """Parse JSON, refusing duplicate keys (a duplicate could hide text the parse drops)."""
    return json.loads(Path(path).read_text(), object_pairs_hook=_no_duplicate_keys)


GATE_INTS = {"backward_jumps", "dropped_bad_bounds", "dropped_low_match", "dropped_no_start",
             "duplicates_docling", "duplicates_pdftotext", "records", "text_differences"}
GATE_FLOATS = {"coverage", "row_agreement"}
GATE_KEYS = GATE_INTS | GATE_FLOATS | {"long_turn_starts", "meeting_id", "passed", "speakers"}
SPEAKER_KEYS = {"moderator", "other", "participant", "presenter", "staff"}


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def gate_entry_ok(mid: str, g) -> bool:
    """One meeting's gate result: exactly the known fields, numbers only."""
    if not (isinstance(mid, str) and MEETING.match(mid) and isinstance(g, dict) and set(g) == GATE_KEYS):
        return False
    lts, spk = g["long_turn_starts"], g["speakers"]
    return (g["meeting_id"] == mid and isinstance(g["passed"], bool)
            and all(_is_int(g[k]) for k in GATE_INTS) and all(_is_num(g[k]) for k in GATE_FLOATS)
            and isinstance(lts, dict) and set(lts) == {"found", "total", "share"}
            and _is_int(lts["found"]) and _is_int(lts["total"]) and _is_num(lts["share"])
            and isinstance(spk, dict) and set(spk) <= SPEAKER_KEYS and all(_is_int(v) for v in spk.values()))


def gate_errors(report: dict, gates_path: Path) -> list[str]:
    """Indexed meetings must be exactly the gate report's passing meetings.

    The gate report holds numbers only, in exactly the fields the pipeline writes.
    """
    try:
        gates = load_json(gates_path)
    except (OSError, ValueError):
        return ["the gate report is not readable JSON without duplicate keys"]
    if not isinstance(gates, dict):
        return ["the gate report must map meeting ids to results"]
    errs = [f"gate report entry {mid!r} has an unexpected shape" for mid, g in gates.items() if not gate_entry_ok(mid, g)]
    passed = sorted(m for m, g in gates.items() if isinstance(g, dict) and g.get("passed") is True)
    if sorted(report["config"]["indexed_meetings"]) != passed:
        errs.append("indexed meetings differ from the meetings that pass every gate")
    return errs


def cohort_errors(report: dict, gold: dict, question_ids: list[str]) -> list[str]:
    """Every question exactly once: as a row or under the exclusion it earns."""
    errs = []
    if len(set(question_ids)) != len(question_ids):
        errs.append("questions file repeats an id")
    row_ids = [r["id"] for r in report["rows"]]
    if len(set(row_ids)) != len(row_ids):
        errs.append("a question appears in more than one row")
    indexed = set(report["config"]["indexed_meetings"])
    if report["config"]["split"] == ADDENDUM_SPLIT:
        missing = [m for m in ADDENDUM_MEETINGS if m not in indexed]
        if missing:
            errs.append("addendum meetings not indexed: " + ", ".join(missing))
        question_ids = [q for q in question_ids if q.split("-")[0] in ADDENDUM_MEETINGS]
    want = {"rows": [], "not_indexed": [], "unlabeled": [], "disputed": []}
    for qid in question_ids:
        g = gold.get(qid)
        if qid.split("-")[0] not in indexed:
            want["not_indexed"].append(qid)
        elif g is None:
            want["unlabeled"].append(qid)
        elif g["verdict"] == "DISPUTED":
            want["disputed"].append(qid)
        else:
            want["rows"].append(qid)
    if sorted(row_ids) != sorted(want["rows"]):
        errs.append("rows are not exactly the scorable questions")
    for kind in ("not_indexed", "unlabeled", "disputed"):
        if sorted(report["excluded"][kind]) != sorted(want[kind]):
            errs.append(f"excluded.{kind} does not match the labels and indexed meetings")
    for row in report["rows"]:
        g = gold.get(row["id"])
        if g is not None and g["verdict"] != row["gold"]:
            errs.append(f"{row['id']}: stored gold differs from the labels")
    return errs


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


def verify(report: dict, labels: Path, questions: Path, gates: Path, score=None,
           expected_split: str | None = None) -> dict:
    """All four checks. {"ok", "errors", "summary"}; summary is None when a check before scoring fails.

    expected_split is the manifest's name for this report. The report may not pick
    its own split, because the split decides which questions are scored.
    """
    if score is None:
        from evals import score
    errs = schema_errors(report)
    if errs:
        return {"ok": False, "errors": errs, "summary": None}
    cfg = report["config"]
    if expected_split is not None and cfg["split"] != expected_split:
        return {"ok": False, "summary": None,
                "errors": [f"report split {cfg['split']!r} is not the expected split {expected_split!r}"]}
    if sha256(labels) != cfg["labels_sha256"]:
        errs.append("the labels file is not the one this report was scored with")
    if sha256(questions) != cfg["questions_sha256"]:
        errs.append("the questions file is not the one this report was run on")
    if sha256(Path(score.__file__)) != cfg["scorer_sha256"]:
        errs.append("the scorer is not the one this report was scored with")
    errs += tsv_errors(labels, LABEL_HEADER, True) + tsv_errors(questions, QUESTION_HEADER, False)
    errs += gate_errors(report, gates)
    if errs:
        return {"ok": False, "errors": errs, "summary": None}
    gold = score.load_gold(Path(labels))
    with open(questions, newline="") as fh:
        question_ids = [r["id"] for r in csv.DictReader(fh, delimiter="\t")]
    errs += cohort_errors(report, gold, question_ids)
    result = rescore(report, gold, score)
    if not result["rows_match"]:
        errs.append("stored outcomes differ for " + ", ".join(result["mismatches"]))
    if not result["summary_match"]:
        errs.append("stored summary differs from the recomputed one")
    return {"ok": not errs, "errors": errs, "summary": result["summary"]}


def main(argv: list[str] | None = None) -> int:
    from evals import score

    args = sys.argv[1:] if argv is None else argv
    if len(args) != 4:
        print("usage: python -m evals.verify REPORT LABELS QUESTIONS GATES", file=sys.stderr)
        return 2
    report_path, labels_path, questions_path, gates_path = (Path(a) for a in args)
    try:
        report = load_json(report_path)
    except ValueError as exc:
        print(f"MISMATCH: {report_path.name}: {exc}")
        return 1
    errs = []
    expected_split = None
    manifest_path = report_path.parent / "manifest.json"
    if manifest_path.exists():
        splits = json.loads(manifest_path.read_text())["splits"]
        entry = splits.get(report_path.stem, {})
        if report_path.stem in splits:
            expected_split = report_path.stem
        for kind, path in (("report", report_path), ("labels", labels_path), ("questions", questions_path), ("gates", gates_path)):
            if entry.get(kind, {}).get("sha256") != sha256(path):
                errs.append(f"{path.name} does not match {manifest_path.name}")
    result = verify(report, labels_path, questions_path, gates_path, score, expected_split)
    errs += result["errors"]
    s = result["summary"]
    if s is not None:
        for name, v in s["systems"].items():
            print(f"{name}: right {v['right']} of {s['n']} {v['interval95']} wrong {v['wrong_clip']} missed {v['missed']} card {v['false_card']}")
        if "mcnemar" in s:
            m = s["mcnemar"]
            print(f"mcnemar vs {m['vs']}: b={m['b']} c={m['c']} p={m['p']:.4g}")
    for e in errs:
        print("MISMATCH: " + e)
    print("MATCH" if not errs else "MISMATCH")
    return 0 if not errs else 1


if __name__ == "__main__":
    sys.exit(main())
