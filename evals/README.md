# Evals

The number Heard reports: **right clip or honest silence, X of N**, with an exact 95%
interval, always next to a tuned keyword baseline, the never-play score, wrong clips
and missed answers, plus an exact McNemar test against the keyword baseline.

## Files

- `split/dev.tsv`: 92 dev questions (tuning allowed). The 152 test questions are
  sealed until the single final run (pre-registered 2026-12-08, test file sha256
  `58bcd729fc5039fbef71e84850d6788e6de5892275733650c73f2de98b8bbcaf`).
- `labels/dev.tsv`: spans from two blind labelers from different model families
  (a Claude labeler and Codex). Each row is a transcript page and line span where a
  patient answers the question, or NONE. No transcript text.
- `score.py`: the scoring rule. `run.py`: runs the systems and writes a JSON report
  with page and line numbers only, never transcript words.

## Scoring rule (fixed on dev, before any test question is seen)

- Gold ANSWER when both labelers answered (spans = every span either gave), NONE when
  both said NONE, DISPUTED otherwise (left out until a human adjudicates, and counted).
- Each question runs scoped to its own meeting, because the spans live there.
- right clip: the clip's transcript range shares at least one line with a gold span.
- honest silence: gold NONE and nothing played.
- A safety card on a forum question counts against the system (false card), never as
  silence.
- Questions on meetings not in the index are left out and counted.

## Run

```
.venv/bin/python -m evals.run                     # dev: engine, keyword, never
.venv/bin/python -m evals.run --systems keyword,never
```

The keyword threshold is tuned on dev and saved next to the report. The final run
takes `--final --questions <test.tsv> --labels <test labels>`, checks the test file's
hash, reuses the dev threshold and refuses to run twice.

## Deviations from the pre-registration

- 2026-12-08 05:52 EST, logged the same minute it was noticed: while checking three
  draft safety-screen patterns for false hits, a scan ran over the question text of
  all 244 sourced questions, which includes the 152 sealed test questions. It printed
  one count (0 of 244 matched any draft pattern). No question text, id or label was
  printed, no test label was opened, and no pattern changed because of the result.
  The safety screen is part of the engine, so this breaks the "no engine part sees a
  test question" rule in letter. Since then, false-hit scans use `split/dev.tsv` only.
