Agent mode. Step 2c: speaker turns. Touch only the files named here. Keep it to about 25 turns.

This task is B10. Its prompt is already at bob_sessions/prompts/10-step2-segment.md. Add B10 to bob_sessions/tasks.json (receipt slug 10-step2-segment, plan step "Step 2 (segment)", prompt 10-step2-segment.md). Never create, edit or delete files in bob_sessions/receipts/.

One commit per item. Write a real subject in the form "<type>: <what changed>" (for example "feat: add pipeline/segment.py"); never the literal words "type: summary"; body ends with the trailer "Bob-Task: B10". No Co-authored-by line. No push. Stage named paths only. Use Row from pipeline/lines.py (Row(page, line, text), and body_rows).

Rules that keep names out of git: a speaker label (for example "MS. EXAMPLE") never appears in any file written to data/ or in any return value except Turn.text in memory. Labels are identified by label_hash = sha256(f"{meeting_id}|{label}") hex, first 16 characters, where label is upper-cased with spaces collapsed.

1. pipeline/segment.py
   - Speaker label patterns, matched on a row's text:
     titled: ^(MR|MS|MRS|DR|MISS|MX)\.\s+([A-Z][A-Za-z'\-]+(?:[ \-][A-Z][A-Za-z'\-]+){0,2}):\s*(.*)$
     caps: ^([A-Z][A-Z'\-\.]+(?: [A-Z][A-Z'\-\.]+){0,3}):\s*(.*)$  (not when the label is Q, A, NOTE, AGENDA, CONTENTS or P R O C E E D I N G S)
   - Frozen dataclass Turn(meeting_id, label_hash, role, page_start, line_start, page_end, line_end, text).
   - staff_surnames(front_rows: list[Row]) -> set[str]: in the front matter (rows before body_rows starts, pages 1 to 12), a name line (all caps, 2 to 5 words before any comma) followed within 8 rows by a government affiliation matching (Food and Drug|FDA\b|Health and Human|Centers for Disease|National Institutes|Public Health Service|CDER|CBER|CDRH|Office of New Drugs) (case-insensitive) adds that name's surname (last word after removing titles DR MR MS MRS MD PHD RN JR SR II III).
   - segment(rows: list[Row], meeting_id: str) -> list[Turn]: split body rows into turns at each speaker label; a turn's text is the label's remainder plus every following row until the next label; role is "staff" when the speaker's surname is in staff_surnames, "moderator" when the speaker has 12 or more turns in the meeting, otherwise "participant".
   - participant_turns(turns) -> list[Turn]: only role "participant".
   - strip_name_intro(text: str) -> str: replaces "my name is <Name>" (up to 4 capitalised words, case-insensitive "my name is") with "my name is [name withheld]".
   - roles_record(turns) -> dict[str, str]: label_hash -> role; write_roles(meeting_id, turns, out_dir) writes data/roles/<meeting_id>.json (sorted keys).
   Commit.

2. tests/test_segment.py with synthetic rows (never real transcript text): titled and caps labels start turns; a "Q:" row does not; a speaker listed in the front matter with "Food and Drug Administration" becomes staff; a speaker with 12 turns becomes moderator; turns keep page and line spans across a page break; no label string appears anywhere in json.dumps of roles_record output or in data/roles files written to tmp_path; strip_name_intro("Hi, my name is Jane Q Roe and I have lupus.") keeps "and I have lupus." and removes "Jane". Commit.

Before the last commit run .venv/bin/python -m pytest -q. Everything must pass except test_guarded_commits_have_bob_task_receipt, which fails until the runner adds the B10 receipt; do not work around it. Reply with the commit list and the test count.
