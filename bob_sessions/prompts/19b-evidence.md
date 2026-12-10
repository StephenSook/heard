# B19b: keyless /api/evidence (MASTER-PLAN step 4, hard rule "headline number recomputed by a keyless endpoint")

Goal: a stranger opens /api/evidence (no key, no model call) and sees the eval
numbers recomputed from frozen files that ship with the app: per-question rows
(page and line only), the labels, and the exact scorer. The same check runs
offline with one command from a clone.

Parts A and B are evals (Claude owns evals, decision D6). Part C is product code.

## A. evals/run.py: keep each clip's range in the report rows

In score_split, for every system name, also write:
- row[name + "_clip"]: [page_start, line_start, page_end, line_end] from
  evals.score.clip_range(resp) when resp["status"] == "play", else None.
- row[name + "_same_meeting"]: resp.get("source_url") == url when the status is
  "play", else None.
No transcript words. evals/score.py does not change (PREREG rule: the scoring
rule is frozen).

## A2. evals/verify.py

- response_from_row(row, name) -> dict: {"status": row[name + "_status"]}; for
  "play" add "source_url": "same" if row[name + "_same_meeting"] else "other",
  and "clip": dict(zip(("page_start","line_start","page_end","line_end"), clip))
  when the stored clip is a list, else {}.
- rescore(report, gold, score=None) -> dict. score defaults to evals.score
  (imported inside the function, so a bundled copy can be passed instead).
  For each row and each system in report["config"]["systems"]: outcome =
  score.outcome(gold[row id], response_from_row(row, name), "same"). Returns
  {"rows_match": every recomputed outcome equals the stored one,
   "summary_match": score.summarize(recomputed rows, systems) == report["summary"],
   "mismatches": sorted ids with any difference,
   "summary": the recomputed summary}.
- main(argv): python -m evals.verify REPORT LABELS. Also checks
  sha256(LABELS) == report["config"]["labels_sha256"]. Prints one line per
  system and MATCH or MISMATCH. Exit 0 only on a full match.

## B. evals/publish.py

python -m evals.publish REPORT LABELS --name dev
- Refuses (exit 2) unless verify passes on the pair.
- Writes data/evidence/<name>.json (the report), data/evidence/<name>-labels.tsv,
  data/evidence/score.py and data/evidence/verify.py (byte copies), and updates
  data/evidence/manifest.json: {"<name>": {"report": ..., "labels": ..., each
  with its sha256}, "scorer_sha256": ..., "verify_sha256": ...}.
- Test split: only the report from the single --final run may be published as
  "test", and its labels go public at the same time (PREREG rule 5).

## C. api/evidence.py + GET /api/evidence (product code)

- load_evidence(root: Path) -> dict: read data/evidence/manifest.json; check every
  listed file's sha256; load data/evidence/score.py and verify.py with importlib
  under private module names; for each split run verify.rescore(report,
  score.load_gold(labels), score=bundled_score). Return
  {"status": "ok", "splits": {name: {"split", "n", "systems", "mcnemar",
  "excluded": {kind: count}, "recomputed_matches": rows_match and summary_match,
  "files": {"report": {"path", "sha256"}, "labels": {...}, "scorer": {...}}}},
  "check_offline": "python -m evals.verify data/evidence/<name>.json data/evidence/<name>-labels.tsv"}.
  Any hash mismatch or exception -> raise.
- api/app.py: create_app gains an optional evidence_factory (default
  lambda: load_evidence(ROOT)); GET /api/evidence returns its value through
  _Lazy, or {"status": "unavailable"} on any error; 200, Cache-Control no-store.
  /api/health stays load-free.
- No key, no network, no model, no numpy.

## Tests

- tests/test_evals.py: rows carry _clip and _same_meeting; verify matches on a
  real score_split report; a planted change to one stored outcome, one clip
  range or the stored summary gives MISMATCH and exit 1; a labels file with a
  different hash is refused.
- tests/test_evidence.py: data/evidence/score.py and verify.py are byte-identical
  to evals/score.py and evals/verify.py; load_evidence on the committed bundle
  returns recomputed_matches True; a tampered copy in tmp_path (one byte of the
  report) raises; the route returns 200 no-store, and {"status": "unavailable"}
  when the factory raises.
