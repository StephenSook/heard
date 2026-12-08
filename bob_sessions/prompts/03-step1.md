Agent mode. Do Step 1 (Repo and CI) of plans/PLAN.md, and nothing from later steps.

Commits (git is set up in this repo; there is no remote, do not add one, do not push):
1. First commit: AGENTS.md, plans/PLAN.md and TODO.md exactly as they are now. Subject "docs: add build plan". Body: one line saying Bob wrote them in Plan mode. Trailers on their own lines at the end: "Bob-Task: B01" and "Bob-Task: B02".
2. Then one commit per logical piece of Step 1 (for example gitignore and env example; requirements; CI workflow; Bob mode and rules; quote hook and its test; evidence script and its test; bob_sessions). Each ends with the trailer "Bob-Task: B03".
3. Subjects in the form "type: summary", 72 characters or less. No Co-authored-by line, no "Generated with" line.

Tools on this machine:
- Python 3.12: /Users/stephensookra/.local/share/uv/python/cpython-3.12-macos-aarch64-none/bin/python3.12. Make .venv with it (python3.12 -m venv .venv) and install with .venv/bin/pip. .venv stays gitignored.
- Node 22 is on PATH. web/ is only a stub in this step: its npm test script may print "no web tests yet" and exit 0.

Bob evidence:
- bob_sessions/receipts/ already holds the headless receipts so far, and bob_sessions/prompts/ holds the prompt for each task. Task map: B00 = the two smoke runs (*-smoke.json, *-smoke2.json), B01 = 01-plan (20261208-012357 is an empty run that hung and was stopped; 20261208-013515 is the completed run), B02 = 02-plan-fixes, B03 = this task (its receipt is added after this run ends, as bob_sessions/receipts/<timestamp>-03-step1.jsonl).
- scripts/export_bob_evidence.py: read every receipt (a .json file holds one result object; a .jsonl file is a stream whose last "result" line holds stats), map it to its task by file name, and write docs/BOB-TASKS.md with one row per receipt: task, plan step, mode, prompt file, cost cap, actual cost, turns, tool calls, duration, commit SHAs carrying that Bob-Task trailer, status. Show an empty or stopped run as such. Run it and commit the generated file.
- tests/test_bob_evidence.py: (a) every commit that changes pipeline/, api/, web/ or mcp/ has a Bob-Task trailer whose task has a receipt in bob_sessions/receipts/; (b) no receipt or prompt contains a token-like string; (c) the BOB-TASKS.md table matches a fresh export.
- Quote hook: hooks/pre-commit.sh plus a test with a fixture transcript and fixture quotes (one found, one not found). Real transcripts are wired in a later step.
- .bob/custom_modes.yaml: verbatim-only mode (edits only api/answer.py and tests/). .bob/rules/ (short project rules: ASCII punctuation, verbatim-only answers, no transcript text in git, fail closed on safety) and .bob/rules-verbatim-only/.

Finish:
- Run the full test suite with .venv/bin/python -m pytest and make it pass.
- Run git log to confirm every commit ends with its Bob-Task trailer and none has a Co-authored-by line.
- Tick the Step 1 boxes in plans/PLAN.md and TODO.md in a last commit.
- Reply with the commit list (short SHA and subject) and the test count.
