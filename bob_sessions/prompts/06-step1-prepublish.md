Agent mode. Step 1 pre-publish fixes. Small task: touch only the files named here, no exploration beyond them.

This task is B06. Its prompt is already at bob_sessions/prompts/06-step1-prepublish.md; its receipt is added after the run as <timestamp>-06-step1-prepublish.jsonl. Add B06 to bob_sessions/tasks.json (receipt slug 06-step1-prepublish, plan step "Step 1 (pre-publish)", prompt 06-step1-prepublish.md).

One commit per item, even when two items touch the same file. Each commit subject uses the form "type: summary" and the body ends with the trailer "Bob-Task: B06". No Co-authored-by line. No push. Stage named paths only.

1. web/: next 15.1.0 has a critical advisory (CVE-2025-66478). Pin next to exactly 16.5.1, react and react-dom to ^19.3.1, run npm install in web/ to update package-lock.json, then npm audit --omit=dev must report 0 vulnerabilities. Commit web/package.json and web/package-lock.json.

2. .gitignore: add .env.* with !.env.example kept tracked, .pytest_cache/, *.log, evals/split/test.tsv and evals/labels/test* (the sealed test set and its labels must never enter git). Commit .gitignore.

3. scripts/export_bob_evidence.py: costs in receipts are Bobcoins, not dollars. Rename the two cost columns to "Cap (Bobcoins)" and "Cost (Bobcoins)", print plain numbers with 3 decimals and no dollar sign. Commit the script with tasks.json.

4. Run scripts/export_bob_evidence.py and commit the regenerated docs/BOB-TASKS.md with this prompt file.

Before the last commit run .venv/bin/python -m pytest -q and, in web/, npm ci then npm test. Both must pass. Reply with the commit list and the test count.
