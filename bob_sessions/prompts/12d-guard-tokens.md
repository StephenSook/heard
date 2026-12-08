Agent mode. One small fix in pipeline/transcript_guard.py. Touch only pipeline/transcript_guard.py and bob_sessions/tasks.json. Be brief: about 8 turns, no exploration, do not write or run new tests.

This task is B12d. Its prompt is already at bob_sessions/prompts/12d-guard-tokens.md. Add B12d to bob_sessions/tasks.json (receipt slug 12d-guard-tokens, plan step "Step 3 (guard tokens)", prompt 12d-guard-tokens.md, mode "Agent") in its own commit. Never create, edit or delete files in bob_sessions/receipts/.

Commit each item as soon as it is done. One commit per item. Write a real subject in the form "<type>: <what changed>"; never the literal words "type: summary"; body ends with the trailer "Bob-Task: B12d". No Co-authored-by line. No push. Stage named paths only.

Why: pipeline/transcript_guard.py defines its own tokens() that keeps apostrophes, so a transcript's curly "I’m" becomes "i" and "m" while a pasted straight "I'm" becomes "i'm"; changing the quote style slips a passage past the guard. The guard must use the same tokens as the rest of the pipeline.

1. In pipeline/transcript_guard.py delete _TOKEN_RE and the local tokens() and import tokens from pipeline.timing (it lower-cases and drops every character that is not a letter or digit, so "I’m", "I'm" and "Im" all become "im"). Keep every other function and the CLI unchanged. Commit.

Run .venv/bin/python -m pytest -q -m "not ingest" before the last commit; everything must pass except test_guarded_commits_have_bob_task_receipt, which fails until the runner adds the B12d receipt. Reply with the commit list.
