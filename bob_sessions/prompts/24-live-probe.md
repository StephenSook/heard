Agent mode. Heard is live at https://heard-voices.vercel.app. Add a probe that checks the live site end to end and a scheduled workflow that runs it. Touch only scripts/live_probe.py (new), tests/test_live_probe.py (new), .github/workflows/live.yml (new) and bob_sessions/tasks.json. Add no dependencies (Python standard library only). Be brief: about 20 turns, no exploration beyond reading .github/workflows/ci.yml.

This task is B24. Its prompt is already at bob_sessions/prompts/24-live-probe.md. B24 is already listed in bob_sessions/tasks.json; do not add it again. Never create, edit or delete files in bob_sessions/receipts/. Commit each item as soon as its checks pass, before starting the next item; never end the session with uncommitted work.

One commit per item. Write a real subject in the form "<type>: <what changed>", at most 72 characters; body ends with the trailer "Bob-Task: B24". No Co-authored-by line. No push. Stage named paths only. ASCII only.

1. scripts/live_probe.py: python scripts/live_probe.py [BASE_URL] (default https://heard-voices.vercel.app). It runs these checks with urllib (timeout 120 s each, one retry after 10 s on a network error only) and prints one line per check, "PASS <name>" or "FAIL <name>: <reason>", then exits 0 only when every check passed and at least 6 checks ran:
   - home: GET / is 200 and the body contains "<title>Heard</title>" and "Heard is not affiliated with or endorsed by FDA."
   - health: GET /api/health returns JSON status "ok".
   - meetings: GET /api/meetings returns at least 20 meetings.
   - evidence: GET /api/evidence has status "ok", both splits "dev" and "test", and for each split recomputed_matches is true and problems is empty.
   - ask: POST /api/ask with {"question": "How do people manage fatigue day to day?", "meeting_id": null, "not_now": false} returns status "play" or "resting" (resting means the rate limit, not a failure, and the line says so), and a play result has a clip with a video_id and a label.
   - mcp: POST /api/mcp JSON-RPC tools/list (headers content-type application/json and accept "application/json, text/event-stream") lists "ask_heard" and "list_meetings".
   Put the checks in functions that take a fetch callable, so tests can pass a fake. tests/test_live_probe.py: with a fake fetch that returns good answers every check passes and main exits 0; a wrong title fails home; an evidence split with recomputed_matches false fails evidence; an unreachable host (the fake raises URLError) fails every check and main exits 1; a run where fewer than 6 checks ran exits 1. Run .venv/bin/python -m pytest -q tests/test_live_probe.py. Commit.

2. .github/workflows/live.yml: name "Live probe"; on: schedule cron "17 13 * * *" and workflow_dispatch with an input base_url (default https://heard-voices.vercel.app). One job, runs-on ubuntu-24.04, actions/checkout and actions/setup-python 3.12 pinned the same way ci.yml pins them. First step: if today (UTC) is after 2026-12-31, print "retired: judging is over" and exit 0, and every later step is skipped by an if on that step's output. Then run python scripts/live_probe.py "${{ inputs.base_url || 'https://heard-voices.vercel.app' }}" with no pipe on its exit path. No secrets. Commit.

Before the last commit run .venv/bin/python -m pytest -q at the repo root. Everything must pass except test_guarded_commits_have_bob_task_receipt and test_bob_ledger_is_current, which fail until the runner adds the receipt and regenerates docs/BOB-LEDGER.md; never edit docs/ yourself. Reply with the commit list and the check results.
