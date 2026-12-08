Agent mode. Step 1 hygiene. Small task: touch only the files named here, no exploration beyond them.

This task is B05. Its prompt is already at bob_sessions/prompts/05-step1-hygiene.md; its receipt is added after the run as <timestamp>-05-step1-hygiene.jsonl. The B04 receipt is already in bob_sessions/receipts/ (20261208-014941-04-step1-fixes.jsonl), untracked.

One commit per item, each ending with the trailer "Bob-Task: B05". No Co-authored-by line. No push. Stage named paths only.

1. One task map. Create bob_sessions/tasks.json mapping each task id to its receipt slugs, plan step and prompt file (B00 smoke and smoke2; B01 01-plan; B02 02-plan-fixes; B03 03-step1; B04 04-step1-fixes; B05 05-step1-hygiene, plan step "Step 1 (hygiene)"). Make scripts/export_bob_evidence.py and tests/test_bob_evidence.py both read it, and delete their hardcoded maps (TASK_ORDER, TASK_META, FILENAME_TO_TASK, slug_map). A task with no receipt must still fail the test.

2. Token scan false positives. tests/test_bob_evidence.py flags 64-hex values that are sha256 checksums from tests/vectors.json when pytest output echoes them inside a receipt. Keep flagging everything else. Treat a match as safe only if (a) it equals a sha256 value in tests/vectors.json, or (b) it is 40 hex chars and git cat-file -e <value>^{commit} succeeds in this repo. Add a positive control test: a temp file holding a random 64-hex string not in vectors.json must be flagged.

3. The commit hook never fails. In hooks/pre-commit.sh, FAIL=1 is set inside a while loop fed by a pipe, so it runs in a subshell and the hook always exits 0. Fix it (for example feed the loop with process substitution). Then rewrite tests/test_pre_commit.py to run the real hook: in pytest tmp_path, git init a repo, copy the hook and tests/fixtures/transcript_fixture.txt into the same relative paths, stage a file and run the hook with bash. Cases: a file holding the long fixture quote in double quotes must exit 1; a long quote not in the fixture exits 0; a short quote exits 0. Keep the executable-bit test. Discard the current uncommitted text edit in that file.

4. Run scripts/export_bob_evidence.py. Commit the regenerated docs/BOB-TASKS.md with the B04 receipt and this prompt file.

Before the last commit run .venv/bin/python -m pytest -q and, in web/, npm ci then npm test. Both must pass. Reply with the commit list and the test count.
