Agent mode. Finish step 3 offsets: one bug fix in pipeline/build_offsets.py and its tests. Touch only pipeline/build_offsets.py, tests/test_build_offsets.py, tests/fixtures/make_fixture_pdf.py (only if the fixture needs a roster) and bob_sessions/tasks.json. Be brief: about 20 turns, no exploration. Do not touch hooks/ or tests/test_pre_commit.py.

This task is B12b. Its prompt is already at bob_sessions/prompts/12b-offsets-fixes.md. Add B12b to bob_sessions/tasks.json (receipt slug 12b-offsets-fixes, plan step "Step 3 (offsets fixes)", prompt 12b-offsets-fixes.md, mode "Agent"). Never create, edit or delete files in bob_sessions/receipts/.

One commit per item; the tasks.json change goes in its own commit. Write a real subject in the form "<type>: <what changed>"; never the literal words "type: summary"; body ends with the trailer "Bob-Task: B12b". No Co-authored-by line. No push. Stage named paths only.

Measured on the real Sickle Cell meeting: build_meeting passes body_rows(...) to segment(), so segment() sees no front matter and the roster finds no staff; the meeting reported 4 staff speakers instead of 12, and staff turns became participant records while every gate still passed.

1. pipeline/build_offsets.py
   - Pass every Docling row (front matter included) to segment(); keep the text gate on body rows as now.
   - When a meeting fails its gates, delete any existing data/offsets/<meeting_id>.jsonl so a stale file from an earlier passing run is never left behind.
   - Replace the gates["_turns"] side channel with a return value: build_meeting returns (records, gates, turns); main writes roles from turns and never writes "_turns" into gates.json.
   Commit.

2. tests/test_build_offsets.py (marker ingest; it runs Docling on the synthetic fixture PDF from tests/fixtures/make_fixture_pdf.py; give the fixture a roster page naming one FDA staff member with a "CDER, FDA" row if it has none), with a synthetic whisper JSON built from the fixture's own words (one word per segment, an empty first segment, times increasing 0.4 s per word):
   - records carry exactly the 14 keys meeting_id, video_id, start_second, end_second, page_start, line_start, page_end, line_end, role, label_hash, interpolated, match_share, n_words, word_times; no "text" key; no speaker label string anywhere in the offsets file, the roles file or gates.json;
   - the roster staff member's turns are role "staff" and produce no record;
   - gates pass on the clean fixture and gates.json has no "_turns" key;
   - a timing JSON that drops most words fails the coverage gate and writes no offsets file, and a stale offsets file from a passing run is removed after a failing run;
   - a missing timing file is reported as missing_timing.
   Commit.

Before the last commit run .venv/bin/python -m pytest -q. Everything must pass except test_guarded_commits_have_bob_task_receipt, which fails until the runner adds the B12b receipt; do not work around it. Reply with the commit list and the test count.
