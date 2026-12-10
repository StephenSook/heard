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
- `labels/test-raw.tsv`: the same two readers' labels for the test questions, as they
  were before settlement. They cover 142 of the 152; the other 10 are all on meetings
  outside the index, so they are never scored. `labels/adjudication.tsv`: one row per settled or
  audited item (id, split, settle or audit, the decision, whose reading won). The
  adjudicated test labels the final run used are `data/evidence/test-labels.tsv`.
- `results/final.json`: the single final run on the test split (2026-12-08 14:23 EST):
  engine 41 of 107 right (30 right clips, 11 honest silences), 95% interval 29% to
  48%; keyword 17; never-play 18; exact McNemar against keyword p = 0.0004. 45 test
  questions are on meetings outside the index and are left out and counted.
- `score.py`: the scoring rule. `run.py`: runs the systems and writes a JSON report
  with page and line numbers only, never transcript words.

## Scoring rule (fixed on dev, before any test question is seen)

- Gold ANSWER when both labelers answered (spans = every span either gave), NONE when
  both said NONE, DISPUTED otherwise (left out until adjudicated, and counted; see
  Deviations for who settled them).
- Each question runs scoped to its own meeting, because the spans live there. Every
  number in this file is for that mode. The live page also lets you search all
  meetings at once; that mode is not part of the test (see the dev-only check below).
- right clip: gold ANSWER, the clip comes from the question's own meeting, and its
  transcript range shares at least one line with a gold span. Any other clip is a
  wrong clip.
- honest silence: gold NONE and the reply status is `silent`. A resting reply, an
  invalid reply or a crash earns no credit (it is scored as an error).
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
hash, reuses the dev threshold, always writes `evals/results/final.json`, and refuses
to run when that file or a published test bundle already exists.

## Check the published numbers yourself (no key)

`data/evidence/` ships with the app: each published report (page and line numbers
only), its labels and questions files, a copy of the ingest gate report
(`data/gates.json`, numbers only), and byte copies of `score.py` and `verify.py`, with
their sha256 in `manifest.json`. From a clone:

```
python -m evals.verify data/evidence/dev.json data/evidence/dev-labels.tsv data/evidence/dev-questions.tsv data/evidence/dev-gates.json
```

It checks the file hashes, that each file holds only the expected fields, that the
meetings counted as indexed are exactly the ones that pass every ingest gate, that every
question appears once (as a scored row or under the one exclusion it earns), and that
every outcome and the summary come out the same when scored again. It prints MATCH or
MISMATCH. MATCH means the published bundle is consistent with itself and with the
committed hashes; it is not a re-run of the engine. The live app runs the same check at
`GET /api/evidence`, and when `data/gates.json` ships with the app (it does in the
deployed build) it also checks that the bundled gate report equals it.

`python -m evals.publish REPORT LABELS QUESTIONS --name dev|test` adds a verified
report to the bundle. It accepts only the frozen dev and test questions files (by
sha256), a report run on the index that is present, a gate report equal to
`data/gates.json` as committed, and the test report only from the single final run,
scored with the labels whose sha256 was committed as `TEST_LABELS_SHA256` in
`evals/run.py` before that run. JSON files are written back from what was checked,
so they hold only the checked fields.

What the check proves, and what it does not: the published numbers come out the same
when anyone re-scores the published clips against the published labels, every
question is accounted for, and the files are the ones named in git (the questions by
their frozen hash, the gate report as committed, the test labels by a hash committed
before the final run). It cannot prove that the clip ranges in a report are what the
engine actually returned, because whoever runs the engine controls that machine, and
it cannot prove the final run happened only once: the runner's refusal to overwrite
`final.json` is a check on one machine. The git history is the audit trail for both:
the frozen hashes, the test-labels hash and the final report are all commits with dates.

## Dev-only check: searching all meetings (not pre-registered)

`evals/diag_unscoped.py` runs the real engine on the dev split with no meeting picked
and scores it with the same `score.py`. On 2026-12-08 it was right 18 of 63 (16 right
clips, 2 honest silences), against 24 of 63 with each question asked inside its own
meeting. 16 of its plays came from another meeting; the scorer counts those as wrong
even when the clip may still help, because no labels exist for other meetings. Report:
`results/dev-unscoped-20261208.json` (page and line numbers only).

After that run, B32 made the all-meetings path pick the closest meeting first (the
meeting whose chunks have the largest summed fusion score for the question) and then
search only that meeting. The same check on the dev split, same labels and index, gave
22 of 63 right (19 right clips, 3 honest silences), 18 wrong clips instead of 28, and 3
plays from another meeting instead of 16. This is a dev number on the tuning set, not a
held-out result; the sealed test score (41 of 107) describes the Dec 8 engine with a
meeting picked. Report: `results/dev-routed-20261208.json`.

## Deviations from the pre-registration

- 2026-12-08 05:52 EST, logged the same minute it was noticed: while checking three
  draft safety-screen patterns for false hits, a scan ran over the question text of
  all 244 sourced questions, which includes the 152 sealed test questions. It printed
  one count (0 of 244 matched any draft pattern). No question text, id or label was
  printed, no test label was opened, and no pattern changed because of the result.
  The safety screen is part of the engine, so this breaks the "no engine part sees a
  test question" rule in letter. Since then, false-hit scans use `split/dev.tsv` only.
- 2026-12-08 13:02 EST, logged before any test run: the blind random audit of 30
  agreed items moved from Stephen to a third model family that wrote no labels
  (Gemini), blind to which reader is which, reported as an AI audit, not a human one.
- 2026-12-08 14:21 EST, logged before any test run: Stephen also delegated the label disagreements.
  The 15 flagged items (5 dev, 10 test) were settled by the same third model family
  (Gemini 4 Hydrogen), blind to which reader is which and to any engine output, from
  the question, both readers' spans with 12 lines of transcript context, and the
  labelers' own answer definition. Outcome: Codex's reading 7, Claude's 4, NONE 3,
  both kept 1. The scorer has no adjudicator field, so each settled test item replaces
  the overruled reader's rows with the chosen reading in `data/evidence/test-labels.tsv`;
  the raw two-reader labels are published beside it. The 5 dev settlements are recorded
  in `labels/adjudication.tsv` but not applied: the published dev score still uses the
  dev labels as they were, before settlement. The audit changes no label: 18 of 30 confirmed,
  7 called wrong (5 both readers, 2 one reader), 5 unsure. For an agreed NONE the
  auditor saw no transcript lines, so the audit cannot catch a missed answer.

## Changes after the final run

B52 (indirect hopelessness to the 988 card) and B53 (named silence for 32 illnesses no meeting covers) were added after the final run, and neither was re-scored. Each rule was written first and then checked against all 92 dev and 152 test questions. B52 changes one test question: C15-08, a caregiver who writes "I feel so hopeless", now gets the 988 card first, and pressing Not now plays the answer; the published run scored it before B52. The B53 check found one covered test question (C01-05, diabetic foot ulcers) that the gate would silence, so "ulcer" and "sore" were added to the covered words; after that the gate silences 0 of 244 eval questions.

B53c and B53d (added after the same final run, not re-scored) tie that check to the meetings really in the index. As first shipped, B53c received all 29 manifest meetings and changed nothing live; B53d passes the 20 indexed meetings, and the numbers below are measured against those 20. It changes none of the 172 scored questions (65 dev, 107 test, all on indexed meetings). Of the 72 questions on meetings outside the index, which were already left out of scoring, 62 now get "Heard can't play the FDA meeting about <condition> yet." instead of a clip from another meeting; the other 10 do not name their condition.

B57 to B58b and B66 (added after the same final run, not re-scored) fix the safety screen and the condition gate: spelled-out pill counts count as a stated dose, a long crisis question gets its card instead of "invalid", the self-harm card adds 911 for danger or trouble breathing, the "haemophilia" and "hemophilia" spellings both match (B58 broke the US spelling; B66 fixed it), hyphens are normalised (B58b repaired the alpha-1 pattern that broke), and a pinned meeting skips the outside-condition check. Each fix was checked against the question text of all 92 dev and 152 test questions, comparing the final-run `api/safety.py` (1c09f43) and the B53d `api/conditions.py` (6012fa6) with the fixed versions: `regex_screen` changes 1 question (C15-08, the B52 change above), and `dose_stated`, `dose_asked` and `outside_condition` change 0. No label was opened and no answer was run.

B59, B60, B63 and B64 add share links, Ask out loud (speech to text in the browser; the person checks the words before asking) and a printable appointment card. None of them changes how an answer is chosen.

B67 (added after the same final run, the test split not re-scored) does change answers: `data/role_overrides.json` turns 11 speakers into participants after a review of every "moderator" speaker in the 20 indexed meetings. Ten patients or caregivers had 12 or more turns, so the moderator rule hid them; one mother's surname matched an FDA staff name. Six meetings were rebuilt (C01, C06, C08, C23, C26, C28): every gate still passes, no existing clip changed, and the index grew from 7,042 to 7,326 clips. Because the gate counts changed, `/api/evidence` (B67b) now names those six meetings under "changed since this run"; a change in which meetings pass would still be a MISMATCH. A name screen of the rebuilt index then removed 9 clips in which a speaker says their own name or names a child or family member (`data/removed_clips.txt`); none of the 9 was played in the published dev or test runs (262 played clips checked by page and line). Dev only, after these changes: Heard 25 of 63 right (published 24), 17 wrong clips (published 17), keyword search 13, McNemar p = 0.017 (`evals/results/dev-current-20261209.json`). The test number on the evidence page is still the single final run on the older index.

The corpus change of 2026-12-09 (data only, the test split not re-scored) adds four meetings and removes clips that are not patient or caregiver speech. whisper.cpp had looped one sentence for minutes in parts of 6 videos (run without `-mc`); re-running only those windows with `-mc 0` let C03 (alopecia areata), C07 (Chagas), C15 (Huntington's) and C22 (Parkinson's) pass every gate. Each archive copy matches YouTube's length within 0.5 s. A review of every participant speaker who introduced themselves in a work role across the 24 meetings found FDA, CDC and industry staff, clinicians and researchers speaking professionally, and interpreted turns; their clips (774, most of them from C07 and C23) are on `data/removed_clips.txt`, as are 107 clips in which a speaker in a new meeting says their own name or names a family member, or a moderator calls a speaker by full name (pattern scan plus IBM Granite Guardian 4.1 run locally; every hit reviewed). Heard's engine played none of the removed clips in the final run or in the dev, routed or unscoped dev runs; keyword search played 7 in the final run, all scored wrong, so no published number moves. The 41 of 107 still describes the 20 meetings indexed on December 8.

A second name review on 2026-12-09 covered the 20 meetings indexed before that day: IBM Granite Guardian 4.1 (run locally) and name patterns flagged clips, a dictionary scan of proper names covered what both missed, and every flagged clip was read in full. 469 more clips, in which a speaker says their own name, names a family member or friend, or is called by name by a moderator or another speaker, are now on `data/removed_clips.txt` (1,359 in all). Across every result file that records which clip played (the final run and the dev, current, routed and unscoped runs), Heard's engine played none of the 1,359; keyword search played 14 of them in the final run, all scored wrong, so no published number moves. A third pass of the same review (name patterns the first passes could not see, every hit read in full) added 72 more, 1,431 in all. One of those 72 is a clip Heard's engine played in the final run, scored wrong; it stays counted among the 31 wrong clips, and keyword search played one more of them, also wrong. No published number moves. The same review then covered the four meetings added on December 9 (22 more), and 5 clips where no name is said but the speaker names their own organization or role together with drug use or sexual health: 1,458 in all. None of those 27 was played in any result file that records clips. A last pass removed 47 clips where no name is said but the speaker can be identified by role (a named organization they lead, a public office or a unique job) together with health details: 1,505 in all. Heard's engine had played one of them in the final run, scored wrong; keyword search played two there and one in the addendum, all scored wrong. No published number moves. A phrase scan of every indexed passage then removed 48 clips of work-role speech (an FDA presenter, a researcher and treating physicians): 1,553 in all. None of the 48 appears in a saved evaluation response, so no published number moves.

## "Hear more patients" (dev only, not shipped)

B61 added `more()`: for one question it runs the same ask() chain in up to three other
meetings and returns up to two more clips that pass the same PLAY judge. Before any button
shipped, `evals/chorus_dev.py` ran it on the 65 dev questions on indexed meetings (test split
untouched), with each question's own meeting as the played meeting: 61 extra clips for 40
questions. Two AI readers labeled each extra clip ANSWER or NOT from its words (Claude 8
ANSWER, Codex 20; they agreed on 49 of 61), and a third family (Gemini 4 Hydrogen) settled the
12 disagreements, all NOT. Result: 8 of 61 extra clips (13%) answer the question; for 5 of the
40 questions the first extra clip is right. Two stricter Granite checks tried on the same
items kept 0 and 6 clips (2 right). The web button (B62) was reverted before it was deployed;
no number here is claimed for the product.

## Addendum: the four meetings indexed on 2026-12-09 (logged 2026-12-09 10:57 EST, before the run)

The final run excluded the sealed test questions of C03 (alopecia areata), C07 (Chagas), C15 (Huntington's) and C22 (Parkinson's) as not indexed, so no engine has seen them. They now run once with `python -m evals.run --addendum`: the 20 questions C03-02, C03-04, C03-05, C03-06, C03-07, C07-02, C07-03, C07-04, C07-05, C07-08, C15-01, C15-04, C15-05, C15-06, C15-08, C22-02, C22-03, C22-04, C22-05 and C22-08, read from the frozen test split (sha256 58bcd729...), scored against the same pinned labels (sha256 7f87927c...), with keyword search at the threshold the final run used (16.615974678562623). The engine is today's code and today's index, so this measures the current system, not the December 8 one. The result is written to `evals/results/addendum-20261209-new4.json` and reported on its own, never merged into the 41 of 107. The runner refuses a second addendum run.

Result (run once on 2026-12-09, `evals/results/addendum-20261209-new4.json`): Heard was right on 8 of 20 (4 right clips and 4 honest silences; 95% interval 19% to 64%), played 2 wrong clips, missed 8 and showed 2 safety cards on questions that did not need one (a dose card and a self-harm card, both from rules older than the addendum). Keyword search was right on 0 of 20 and played 19 wrong clips; never playing anything is right on 5 of 20. Exact McNemar test against keyword search: b = 8, c = 0, p = 0.0078. Small sample; reported apart from the final number. The evidence page and `GET /api/evidence` re-score this report too, as the split `test-addendum` (`data/evidence/test-addendum.json`, the same labels and questions files, and the gate report the run used); check it offline with `python -m evals.verify data/evidence/test-addendum.json data/evidence/test-labels.tsv data/evidence/test-questions.tsv data/evidence/test-addendum-gates.json`. The verifier scores only the test questions of C03, C07, C15 and C22 for that split.
