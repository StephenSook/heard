Agent mode. Evidence fix: two bugs in scripts/export_bob_evidence.py. Touch only scripts/export_bob_evidence.py, bob_sessions/tasks.json, tests/test_bob_evidence.py and docs/BOB-TASKS.md. Be brief: about 15 turns, no exploration.

This task is B10b. Its prompt is already at bob_sessions/prompts/10b-evidence-exporter.md. Add B10b to bob_sessions/tasks.json (receipt slug 10b-evidence-exporter, plan step "Step 2 (evidence exporter)", prompt 10b-evidence-exporter.md). Never create, edit or delete files in bob_sessions/receipts/.

One commit per item. Write a real subject in the form "<type>: <what changed>" (for example "fix: match Bob-Task trailers exactly"); never the literal words "type: summary"; body ends with the trailer "Bob-Task: B10b". No Co-authored-by line. No push. Stage named paths only.

Bug 1: _get_commits_for_task uses git log --grep "Bob-Task: B09", which also matches commits whose trailer is "Bob-Task: B09b" or "Bob-Task: B09c", so the B09 row in docs/BOB-TASKS.md lists commits from other tasks. Fix: read each commit's full message (for example git log --format=%h%x00%B%x01) and keep a commit for task T only when one of its lines matches ^Bob-Task:\s*T\s*$ exactly.

Bug 2: _infer_mode uses a hard-coded map and prints "unknown" for every task after B06. Fix: add a "mode" key to every entry in bob_sessions/tasks.json (B00 "Ask"; B01 and B02 "Plan"; every other task "Agent", B10b included) and read it from there; delete _infer_mode. A task entry with no mode raises an error that names the task; never print "unknown".

1. Fix both bugs in scripts/export_bob_evidence.py and add the mode keys to bob_sessions/tasks.json. Commit.

2. tests/test_bob_evidence.py: add (a) a test that builds a temporary git repo with three commits whose trailers are "Bob-Task: B09", "Bob-Task: B09b" and "Bob-Task: B09c" and checks that the commit lookup returns exactly one commit for each of B09, B09b and B09c; (b) a test that every entry in bob_sessions/tasks.json has a non-empty mode and that no row of a fresh export contains "unknown" in the mode column. Commit.

3. Run .venv/bin/python scripts/export_bob_evidence.py and commit the regenerated docs/BOB-TASKS.md. Check by eye that the B09 row now lists only commits whose trailer is exactly B09.

Before the last commit run .venv/bin/python -m pytest -q -m "not ingest". Everything must pass except test_guarded_commits_have_bob_task_receipt, which may fail until the runner adds the B10b receipt; do not work around it. Reply with the commit list and the test count.
