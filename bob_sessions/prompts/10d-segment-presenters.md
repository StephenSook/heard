Agent mode. Three more speaker-role fixes in pipeline/segment.py, measured on the real transcripts. Touch only pipeline/segment.py, tests/test_segment.py and bob_sessions/tasks.json. Be brief: about 15 turns, no exploration.

This task is B10d. Its prompt is already at bob_sessions/prompts/10d-segment-presenters.md. Add B10d to bob_sessions/tasks.json (receipt slug 10d-segment-presenters, plan step "Step 2 (segment presenters)", prompt 10d-segment-presenters.md, mode "Agent"). Never create, edit or delete files in bob_sessions/receipts/.

One commit per item. Write a real subject in the form "<type>: <what changed>"; never the literal words "type: summary"; body ends with the trailer "Bob-Task: B10d". No Co-authored-by line. No push. Stage named paths only.

1. pipeline/segment.py
   - Before any role pattern is matched, normalise a copy of the text: curly apostrophes U+2019 and U+2018 become ' and curly quotes U+201C and U+201D become ". Never change Turn.text itself. (Real transcripts write "I’m the director of the Division of ...", which the current pattern misses.)
   - Add one more self-introduction pattern, matched in the first 400 characters of a turn: \b(?:I am|I'm) (?:at|with|from|in) (?:the )?(?:Center for Drug|Center for Biologics|CDER|CBER|Office of|Division of)\b
   - New role "presenter": a speaker any of whose turns matches \b(?:next|this|that|following|previous|last|my) slides?\b, \bon the slide\b, or \b(?:my disclosures|conflicts? of interest|consulting relationship|no financial relationships?)\b (all case-insensitive). Presenters give talks with slides; they are not patients and are never played.
   - Role priority: other, staff, presenter, moderator, participant. role_counts includes "presenter".
   Commit.

2. tests/test_segment.py (synthetic text only): "Good morning. I’m Pat Example, the director of the Division of Example Products" (curly apostrophe) makes the speaker staff; "My name is Pat Example and I’m at the Center for Drug Evaluation and Research" makes the speaker staff; a speaker who says "Next slide, please." becomes presenter and is not in participant_turns; a speaker who says "my disclosures are listed here" becomes presenter; a patient who says "he likes to slide down the slide at the park" stays participant; Turn.text still holds the curly apostrophe after segment. Keep every existing test passing. Commit.

Before the last commit run .venv/bin/python -m pytest -q -m "not ingest". Everything must pass except test_guarded_commits_have_bob_task_receipt, which fails until the runner adds the B10d receipt; do not work around it. Reply with the commit list and the test count.
