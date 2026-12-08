Agent mode. Step 4c fix: name withholding misses real name shapes. Touch only pipeline/chunks.py, tests/test_chunks.py and bob_sessions/tasks.json. Be brief: about 10 turns, no exploration.

This task is B14b. Its prompt is already at bob_sessions/prompts/14b-withhold.md. Add B14b to bob_sessions/tasks.json (receipt slug 14b-withhold, plan step "Step 4 (withhold names)", prompt 14b-withhold.md, mode "Agent") in its own commit, first. Never create, edit or delete files in bob_sessions/receipts/. Commit each item as soon as its tests pass; never end the session with uncommitted work.

One commit per item. Write a real subject in the form "<type>: <what changed>"; body ends with the trailer "Bob-Task: B14b". No Co-authored-by line. No push. Stage named paths only.

Measured on the 17 aligned meetings: "my name is" appears 280 times and the current rule leaves 18 name words visible (shapes like O'Roe, Ann-Marie, McRoe and single initials). Self-introductions also come as "I'm <Name>" (more than 100 times), "I am <Name>" and "this is <Name>".

1. Rewrite withhold_names(words) in pipeline/chunks.py. Output length still equals input length; only replaced words change, each to "[withheld]".
   - Triggers (case-insensitive, punctuation on the trigger words ignored, straight or curly apostrophe): "my name is", "I'm", "I am", "this is", "name's".
   - After a trigger, replace each following word, up to 4, whose core (the word with leading and trailing punctuation removed) starts with an uppercase letter A to Z and contains only letters, apostrophes (straight or curly), hyphens and periods. Stop at the first word that does not qualify, at the single word "I", or after replacing a word that ends a sentence (core of the raw word ends with ".", "?" or "!" and it is not a single letter plus period, so "J." does not stop it).
   Tests in tests/test_chunks.py (keep the old ones passing): "my name is Jane O'Roe and" withholds both name words; "my name is Ann-Marie Doe," withholds both; "my name is Sam McRoe." withholds both; "my name is J. Roe and" withholds both; "I'm Jane Roe from" and "I am Jane." and "This is Jane Roe," withhold the names; a curly "I\u2019m Jane" withholds Jane (write the curly character with the \u2019 escape in the test source, so the file stays ASCII); "I'm from Ohio" and "I'm 38 years" and "I'm I'm tired" are unchanged; "my name is Jane. I have" withholds only Jane. Commit.

Test rules: never call pytest.skip or importorskip; keep every source file ASCII.

Before the last commit run .venv/bin/python -m pytest -q. Everything must pass except test_guarded_commits_have_bob_task_receipt, which fails until the runner adds the receipt. Reply with the commit list and the test count.
