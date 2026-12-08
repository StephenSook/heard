Agent mode. Step 4c fix: titles stop name withholding too early. Touch only pipeline/chunks.py, tests/test_chunks.py and bob_sessions/tasks.json. Be brief: about 8 turns, no exploration.

This task is B14c. Its prompt is already at bob_sessions/prompts/14c-honorifics.md. Add B14c to bob_sessions/tasks.json (receipt slug 14c-honorifics, plan step "Step 4 (withhold titles)", prompt 14c-honorifics.md, mode "Agent") in its own commit, first. Never create, edit or delete files in bob_sessions/receipts/. Commit each item as soon as its tests pass; never end the session with uncommitted work.

One commit per item. Write a real subject in the form "<type>: <what changed>"; body ends with the trailer "Bob-Task: B14c". No Co-authored-by line. No push. Stage named paths only.

Bug (reproduced): withhold_names(["my", "name", "is", "Dr.", "Jane", "Roe", "and"]) returns ["my", "name", "is", "[withheld]", "Jane", "Roe", "and"], because "Dr." counts as a sentence end. The same happens for "I'm Mrs. Jane Roe" and "this is Ms. Roe."

1. In pipeline/chunks.py withhold_names: a title word, whose core lowercased is one of dr, mr, mrs, ms, miss, prof, rev, st, sr, sister, father, captain, sgt (with or without a trailing period), is replaced by "[withheld]" when it follows a trigger or another replaced word, never ends the scan, and does not count toward the 4-word limit. Everything else stays as it is now. Tests in tests/test_chunks.py (keep all current tests passing): "my name is Dr. Jane Roe and" withholds Dr., Jane and Roe and keeps "and"; "I'm Mrs. Jane Roe." withholds all three; "this is Ms. Roe." withholds both; "I am Dr. Jane Q. Roe Smith," withholds the title and the four name words; "my name is Jane Roe Jr. and" still withholds three words. Commit.

Test rules: never call pytest.skip or importorskip; keep every source file ASCII.

Before the last commit run .venv/bin/python -m pytest -q. Everything must pass except test_guarded_commits_have_bob_task_receipt, which fails until the runner adds the receipt. Reply with the commit list and the test count.
