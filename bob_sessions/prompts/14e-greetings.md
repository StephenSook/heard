Agent mode. Step 4c fix: names right after a greeting stay visible. Touch only pipeline/chunks.py, tests/test_chunks.py and bob_sessions/tasks.json. Be brief: about 8 turns, no exploration.

This task is B14e. Its prompt is already at bob_sessions/prompts/14e-greetings.md. Add B14e to bob_sessions/tasks.json (receipt slug 14e-greetings, plan step "Step 4 (withhold greetings)", prompt 14e-greetings.md, mode "Agent") in its own commit, first. Never create, edit or delete files in bob_sessions/receipts/. Commit each item as soon as its tests pass; never end the session with uncommitted work.

One commit per item. Write a real subject in the form "<type>: <what changed>"; body ends with the trailer "Bob-Task: B14e". No Co-authored-by line. No push. Stage named paths only.

Measured on the real index: 58 of 7,111 passages have a greeting followed by a capitalised word, for example a greeting and then a first name ending in a period, or "Good morning" and then a first name and a comma.

1. In pipeline/chunks.py withhold_names, add greeting triggers: a word whose core lowercased is hi, hello, hey, morning, afternoon or evening. After a greeting trigger, apply the same rules as the other triggers (titles, name-shaped words, the stop at "I" and at a sentence end), with one more stop: a word whose core lowercased is one of everyone, everybody, all, there, again, folks, my, i'm, this, thank, thanks, today, and, so, we, it is never replaced and ends the scan. Everything else stays as it is. Tests in tests/test_chunks.py (keep all current tests passing): "Hi. Jane. If I could" withholds Jane only; "Good morning, Jane Roe, and" withholds both names; "Hello Dr. Roe, thanks" withholds Dr. and Roe; "Hi everyone. I'm Jane" keeps everyone and withholds Jane; "Hi, My name is Jane" withholds only Jane; "Good morning. Today I" is unchanged. Commit.

Test rules: never call pytest.skip or importorskip; keep every source file ASCII.

Before the last commit run .venv/bin/python -m pytest -q. Everything must pass except test_guarded_commits_have_bob_task_receipt, which fails until the runner adds the receipt. Reply with the commit list and the test count.
