Agent mode. Finish Step 1. Small task: be brief, no exploration beyond the files named here.

The B03 receipt is now in bob_sessions/receipts/ (20261208-014505-03-step1.jsonl). This task is B04; its receipt is added after the run as <timestamp>-04-step1-fixes.jsonl, so add "B04": ["04-step1-fixes"] to the task map.

One commit per item, each ending with the trailer "Bob-Task: B04". No Co-authored-by line. No push.
1. tests/: keep the checksum allowlist, but remove _PENDING_RECEIPT_TASKS and its early return. A task with no receipt must fail. Commit the two test files.
2. .github/workflows/ci.yml: runs-on ubuntu-24.04 (pinned) for both jobs; actions/checkout with fetch-depth: 0 in the Python job (the evidence test reads git history); a concurrency group keyed on the commit SHA ("ci-${{ github.sha }}", cancel-in-progress false) so every pushed commit gets its own result.
3. web/: run npm install in web/ to create package-lock.json and commit it (npm ci needs it).
4. Run scripts/export_bob_evidence.py. Commit the regenerated docs/BOB-TASKS.md together with the new files in bob_sessions/ (the B03 receipt and this prompt).
5. Tick the finished Step 1 boxes in plans/PLAN.md and TODO.md.

Before the last commit run .venv/bin/python -m pytest -q and, in web/, npm ci then npm test. Both must pass. Reply with the commit list and the test count.
