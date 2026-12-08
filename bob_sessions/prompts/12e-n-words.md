Agent mode. Step 3 fix: the n_words field disagrees with word_times. Touch only pipeline/build_offsets.py, tests/test_build_offsets.py and bob_sessions/tasks.json. Be brief: about 10 turns, no exploration.

This task is B12e. Its prompt is already at bob_sessions/prompts/12e-n-words.md. Add B12e to bob_sessions/tasks.json (receipt slug 12e-n-words, plan step "Step 3 (n_words)", prompt 12e-n-words.md, mode "Agent") in its own commit, first. Never create, edit or delete files in bob_sessions/receipts/. Commit each item as soon as its tests pass; never end the session with uncommitted work.

One commit per item. Write a real subject in the form "<type>: <what changed>"; body ends with the trailer "Bob-Task: B12e". No Co-authored-by line. No push. Stage named paths only.

Bug (measured on all 1,748 real records): build_meeting sets "n_words" to the number of non-null word times, while "word_times" has one entry per word of the turn, nulls included. So n_words == len(word_times) holds for only 369 records, and pipeline.index skips the other 1,379 (it needs n_words to equal the turn's word count).

1. In pipeline/build_offsets.py build_meeting, set "n_words" to len(word_times) (the number of words in the turn, timed or not). Change nothing else. In tests/test_build_offsets.py add an ingest test (same fixtures as test_record_keys) that removes 3 words from the middle of one participant turn in the synthetic whisper words, runs the build, and asserts that at least one record has a null in word_times and that every record has n_words == len(word_times). Commit.

Test rules: never call pytest.skip or importorskip; keep every source file ASCII. Ingest tests need pdftotext and fpdf, which are installed in .venv.

Before the last commit run .venv/bin/python -m pytest -q. Everything must pass except test_guarded_commits_have_bob_task_receipt, which fails until the runner adds the receipt. Reply with the commit list and the test count.
