Agent mode. Step 3 close: a guard that keeps transcript text out of git. Touch only pipeline/transcript_guard.py, hooks/pre-commit.sh, tests/test_transcript_guard.py, tests/test_pre_commit.py and bob_sessions/tasks.json. Be brief: about 20 turns, no exploration.

This task is B12c. Its prompt is already at bob_sessions/prompts/12c-transcript-guard.md. Add B12c to bob_sessions/tasks.json (receipt slug 12c-transcript-guard, plan step "Step 3 (transcript guard)", prompt 12c-transcript-guard.md, mode "Agent") in its own commit. Never create, edit or delete files in bob_sessions/receipts/.

Commit each item as soon as its tests pass, before starting the next item; never end the session with uncommitted work.

One commit per item. Write a real subject in the form "<type>: <what changed>"; never the literal words "type: summary"; body ends with the trailer "Bob-Task: B12c". No Co-authored-by line. No push. Stage named paths only. Standard library only.

Why: the hook only checked double-quoted passages, and against raw pdftotext output, where margin line numbers sit between wrapped lines, so a real quote that spans two lines never matched. The rule is simpler and stronger: no staged text file may contain 26 or more consecutive transcript words, quoted or not.

1. pipeline/transcript_guard.py
   - transcript_tokens(pdf: Path, cache_dir: Path) -> list[str]: tokens(" ".join(r.text for r in body_rows(pdftotext_rows(pdf)))) using pipeline.lines and pipeline.timing; cached as JSON in cache_dir/<pdf stem>.tokens.json (cache_dir defaults to data/turns/, gitignored).
   - window_set(toks: list[str], n: int = 26) -> set[str]: every run of n consecutive tokens joined by single spaces.
   - find_runs(text: str, windows: set[str], n: int = 26) -> int: how many n-token windows of tokens(text) are in windows.
   - main(): python -m pipeline.transcript_guard [--raw-dir data/raw] [--cache-dir data/turns] FILE ...: builds windows from every PDF in raw-dir; prints "<file>: <count> transcript runs of 26+ words" for each file with a count above 0 and exits 1 if any; exits 0 when there are none. When raw-dir has no PDFs it prints "transcript guard: no transcripts in <raw-dir>; skipped" and exits 0. A file that is not valid UTF-8 is skipped with a printed note.
   Commit.

2. hooks/pre-commit.sh: keep the existing fixture check. Add: when data/raw/*.pdf exist and .venv/bin/python exists, write each staged file's staged content (git show ":<path>") into a temporary directory under the same relative path and run .venv/bin/python -m pipeline.transcript_guard on those copies; a non-zero exit blocks the commit with a message naming the file. Clean the temporary directory up on exit (trap). Commit.

3. Tests, synthetic text only (the fixture PDF from tests/fixtures/make_fixture_pdf.py; mark tests that need pdftotext or the fixture PDF with the ingest marker):
   - tests/test_transcript_guard.py: a 26-word run copied from the fixture's body text, with its case and punctuation changed and a line break in the middle, is found; a 25-word run is not; a file with no runs passes; the CLI exits 1 on a planted run, 0 on a clean file, and 0 with the "skipped" note when raw-dir is empty; the token cache file is written and reused.
   - tests/test_pre_commit.py: in a temporary git repo with the hook installed, a copy of this repo's pipeline/ package and .venv path available, and the fixture PDF at data/raw/fixture.pdf, staging a file with a planted 26-word run from the fixture blocks the commit; staging a clean file commits.
   Commit.

Test rules: import ingest-only packages (fpdf, docling) inside the test or fixture, never at module level, because the main CI job runs pytest -m "not ingest" without them; build the fixture PDF fresh with tests/fixtures/make_fixture_pdf.make_fixture_pdf into a tmp path; never call pytest.skip or importorskip.

Before the last commit run .venv/bin/python -m pytest -q. Everything must pass except test_guarded_commits_have_bob_task_receipt, which fails until the runner adds the B12c receipt; do not work around it. Reply with the commit list and the test count.
