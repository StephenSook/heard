Agent mode. Pipeline fix: real patients and family members are never indexed because of role rules. pipeline/segment.py marks any speaker with 12 or more turns "moderator", and a speaker whose surname matches the FDA staff roster "staff"; only "participant" turns are indexed. Claude read every "moderator" speaker in the 20 indexed meetings locally (four longest turns each) and found 10 who are patients or caregivers telling their own story, plus one C26 mother marked staff by surname. Speakers who also host, read web comments or work as clinicians stay as they are (fail closed). Fix it with a committed, reviewed override list keyed by label hash only (no names), not by changing the general rules: the other 14 high-turn speakers really are facilitators.

Touch only data/role_overrides.json (new), pipeline/segment.py, tests/test_segment.py (or the existing segment test file; grep for it), .gitignore, data/offsets/C01.jsonl, C06.jsonl, C08.jsonl, C23.jsonl, C26.jsonl, C28.jsonl, data/gates.json and bob_sessions/tasks.json. Add no dependencies. Be brief: in pipeline/segment.py read lines 285 to 410 only.

This task is B67. Its prompt is already at bob_sessions/prompts/67-role-overrides-c26.md. Add B67 to bob_sessions/tasks.json (receipt slug 67-role-overrides-c26, plan step "Lane C item 7 (role overrides)", prompt 67-role-overrides-c26.md, mode "Agent") in its own commit, first. Never create, edit or delete files in bob_sessions/receipts/. Commit each item as soon as its checks pass; never end the session with uncommitted work. Stage named paths only. Subject "<type>: <what changed>", at most 72 characters; the body ends with "Bob-Task: B67". No Co-authored-by line. No push. ASCII only, no em or en dashes, straight quotes. Never write a speaker's name anywhere.

1. data/role_overrides.json, exactly:
{
  "C01": {"d9093b02d25119db": {"role": "participant", "why": "daughter and caregiver telling her mother's story; 12 turns tripped the moderator rule"}},
  "C06": {"5327a25967b782c9": {"role": "participant", "why": "patient telling her own story; 16 turns tripped the moderator rule"}},
  "C08": {
    "86ff0615c489f431": {"role": "participant", "why": "patient panelist describing her own pain; 12 turns tripped the moderator rule"},
    "cc7385e069a7bf3d": {"role": "participant", "why": "patient describing her own conditions and medicines; 17 turns tripped the moderator rule"},
    "d69cf4f8a11267a3": {"role": "participant", "why": "patient describing her own nerve pain; 16 turns tripped the moderator rule"}
  },
  "C23": {
    "3eefb10b53d05e9a": {"role": "participant", "why": "heart transplant patient; 20 turns tripped the moderator rule"},
    "0ae39bb117bb5fe1": {"role": "participant", "why": "kidney transplant recipient; 14 turns tripped the moderator rule"}
  },
  "C26": {
    "a5d15b83ff4a51a0": {"role": "participant", "why": "panelist with sickle cell disease; 16 short turns tripped the moderator rule"},
    "b385288f60205bb9": {"role": "participant", "why": "patient advocate who says she has sickle cell disease; 16 turns tripped the moderator rule"},
    "9e4cf4f1db4af689": {"role": "participant", "why": "mother of a child with sickle cell; her surname matches a name on the FDA staff roster"}
  },
  "C28": {"74a5f5407bf1b733": {"role": "participant", "why": "patient describing her own systemic sclerosis; 13 turns tripped the moderator rule"}}
}
In pipeline/segment.py, load this file once (module-level path constant next to the data paths; a missing file means no overrides). In segment(), after pass 2 assigns a role, if (meeting_id, label_hash) has an override, use the override's role. Only "participant" is an allowed override role; any other value raises ValueError when the file is loaded. Tests: an override turns a 12-turn speaker into a participant; the same hash in another meeting is unaffected; a non-participant override value raises; every key in the committed file is 16 lowercase hex characters and every "why" is ASCII. Check: .venv/bin/python -m pytest -q tests/ -k segment (exit 0). Commit.

2. Rebuild the six meetings from the cached cells and the local timing files: .venv/bin/python -m pipeline.build_offsets --timing-dir ../research/private/timing/whisper --only C01 C06 C08 C23 C26 C28 (exit 0). Each must still pass every gate in data/gates.json; report each meeting's participant-turn count before and after (git show HEAD:data/offsets/<id>.jsonl gives the before). If data/roles/ is created, add "data/roles/" to .gitignore and do not commit it. Commit data/offsets/C01.jsonl, C06.jsonl, C08.jsonl, C23.jsonl, C26.jsonl, C28.jsonl, data/gates.json and .gitignore together. Do not rebuild the search index; Claude does that.

Before the last commit run .venv/bin/python -m pytest -q at the repo root. Everything must pass except test_guarded_commits_have_bob_task_receipt and test_bob_ledger_is_current; never edit docs/ yourself. Reply with the commit list, each meeting's gate values and the before and after participant counts.
