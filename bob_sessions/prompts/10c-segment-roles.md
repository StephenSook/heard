Agent mode. Fix speaker roles in pipeline/segment.py. Touch only pipeline/segment.py, tests/test_segment.py and bob_sessions/tasks.json. Be brief: about 20 turns, no exploration.

This task is B10c. Its prompt is already at bob_sessions/prompts/10c-segment-roles.md. Add B10c to bob_sessions/tasks.json (receipt slug 10c-segment-roles, plan step "Step 2 (segment roles)", prompt 10c-segment-roles.md, mode "Agent"). Never create, edit or delete files in bob_sessions/receipts/.

One commit per item. Write a real subject in the form "<type>: <what changed>"; never the literal words "type: summary"; body ends with the trailer "Bob-Task: B10c". No Co-authored-by line. No push. Stage named paths only.

Why: on the real Sickle Cell transcript staff_surnames found 2 names and no turn got role "staff", so FDA staff who speak fewer than 12 times were treated as patients. Real rosters write names in mixed case ("First Last, MD"), sometimes put the agency on the same line ("FIRST LAST, FDA, CDER"), sometimes list staff under a header ("FDA STAFF", "FDA REPRESENTATIVES:", "FDA PANEL", "STAFF PRESENTATIONS:"), and some transcripts have no roster at all, where staff introduce themselves in the body. Wrong roles are a safety problem: a staff turn must never be played as a patient's words. When unsure, a speaker is not a participant.

1. pipeline/segment.py
   - Name line (front matter): after removing a trailing "(ph)", the whole row matches ^([A-Z][A-Za-z'\-\.]*(?:\s+[A-Z][A-Za-z'\-\.]*){1,4})(?:,\s*(.*))?$ (2 to 5 words, each starting with a capital letter, optional tail after the first comma).
   - staff_surnames(front_rows) adds a name line's surname when any of these hold: (a) its tail matches the existing government pattern; (b) one of the next 4 rows matches the government pattern, scanning forward and stopping early at the next name line; (c) the row sits in a staff section: a header row matching (case-insensitive) \bFDA\b.*\b(STAFF|REPRESENTATIVES|PANEL|PANELISTS|SPEAKERS)\b or \bSTAFF PRESENTATIONS\b turns the section on, and any later row matching (case-insensitive) PARTICIPANT|PANELIST|PANEL|PATIENT|PUBLIC|EXTERNAL|AGENDA|CONTENTS|PROCEEDINGS, and not the staff header pattern, turns it off. Surname = last word of the name part after dropping titles and credentials (DR MR MS MRS MD PHD RN MPH PHARMD JR SR II III), upper-cased.
   - Self-introduction (body): a speaker is staff when any of their turns matches, within its first 400 characters, either
     \b(?:[Mm]y name is|I am|I'm)\b[^.?!]{0,160}?\b(?:[Dd]irector|[Dd]eputy|[Oo]fficer|[Rr]eviewer|[Tt]eam [Ll]eader|[Cc]hief|[Ss]cientist|[Aa]nalyst|[Mm]anager|[Cc]ommissioner|[Cc]oordinator)\b[^.?!]{0,120}?\b(?:FDA|Food and Drug Administration|CDER|CBER|CDRH|Center for Drug|Center for Biologics|Office of|Division of)\b
     or \bI work (?:at|for|in) (?:the )?(?:FDA|Food and Drug Administration)\b
   - Labels OPERATOR and CALL OPERATOR, and any label starting with UNIDENTIFIED, get role "other".
   - Role priority: other, then staff (roster surname or self-introduction), then moderator (12 or more turns), then participant.
   - role_counts(turns) -> dict[str, int]: number of distinct speakers (label_hash) per role.
   Commit.

2. tests/test_segment.py (synthetic rows only, never real transcript text): a mixed-case roster name followed by a title row and a "CDER, FDA" row is staff; "FIRST LAST, FDA, CDER" on one line is staff; names under an "FDA REPRESENTATIVES:" header are staff until a "PANELISTS:" header; a participant name listed just before an "FDA STAFF" header is not staff; a body turn "My name is Pat Example and I am the Associate Director in the Division of Example Products" makes that speaker staff; a patient turn "I'm so grateful to the FDA for listening" stays participant; OPERATOR and UNIDENTIFIED FEMALE SPEAKER get role "other" and are not in participant_turns; role_counts returns distinct speakers per role. Keep the existing tests passing. Commit.

Before the last commit run .venv/bin/python -m pytest -q -m "not ingest". Everything must pass except test_guarded_commits_have_bob_task_receipt, which fails until the runner adds the B10c receipt; do not work around it. Reply with the commit list and the test count.
