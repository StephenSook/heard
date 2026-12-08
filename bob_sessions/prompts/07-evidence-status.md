Agent mode. Evidence honesty fixes. Small task: touch only the files named here, no exploration beyond them. Keep it to about 20 turns.

This task is B07. Its prompt is already at bob_sessions/prompts/07-evidence-status.md. Add B07 to bob_sessions/tasks.json (receipt slug 07-evidence-status, plan step "Step 1 (evidence)", prompt 07-evidence-status.md). Never create, edit or delete any file in bob_sessions/receipts/: receipts come only from the runner, after the run.

One commit per item. Subject in the form "type: summary"; body ends with the trailer "Bob-Task: B07". No Co-authored-by line. No push. Stage named paths only.

1. scripts/export_bob_evidence.py: the Status column says "success" for runs that stopped early. A receipt stream can hold lines like {"type":"error","severity":"error","message":"The task reached the cost limit of 5.00 (spent: 5.07)."} or "...reached the maximum of 45 turns.". When such a line exists, Status must read "stopped: cost cap" or "stopped: turn cap"; keep "empty (stopped)" for an empty file. Add tests in tests/test_bob_evidence.py using small temp receipt files for each case. Commit both files with tasks.json.

2. tests/test_bob_evidence.py: add a test that every non-empty receipt ends with a result line whose stats.session_costs is a number. A placeholder like {"type":"result","status":"in-progress","stats":{"session_costs":null}} must fail. Commit.

3. .bob/rules/project.md: add one rule line: never create, edit or delete files in bob_sessions/receipts/. Commit.

4. AGENTS.md: the Hook bullet is wrong. Replace it with: the pre-commit hook blocks any double-quoted passage longer than 25 words that appears in the source transcript, because transcript text must not enter git; it ships with a fixture test and is wired to real transcripts in step 3. Commit.

Do not regenerate docs/BOB-TASKS.md; that happens after the run. Before the last commit run .venv/bin/python -m pytest -q; note in your reply that test (c) is expected to fail until BOB-TASKS.md is regenerated. Reply with the commit list and the test count.
