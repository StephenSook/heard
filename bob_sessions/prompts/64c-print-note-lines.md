Agent mode. Small follow-up to B64b, found by Claude printing the live page to PDF: the six note lines print as short "______" stubs and the page has no margin. Touch only web/app/page.tsx, web/app/tokens.css and bob_sessions/tasks.json. Be brief: grep -n "______" web/app/page.tsx and read only those lines plus 3 around them; grep -n "Print card" web/app/tokens.css and read from there to the end of the file.

This task is B64c. Its prompt is already at bob_sessions/prompts/64c-print-note-lines.md. Add B64c to bob_sessions/tasks.json (receipt slug 64c-print-note-lines, plan step "Lane C item 5 (appointment card)", prompt 64c-print-note-lines.md, mode "Agent") in its own commit, first. Never create, edit or delete files in bob_sessions/receipts/. Stage named paths only. Subject "<type>: <what changed>", at most 72 characters; the body ends with "Bob-Task: B64c". No Co-authored-by line. No push. ASCII only, no em or en dashes, straight quotes.

1. web/app/page.tsx: replace the six <p aria-hidden="true">______</p> elements with six <div className="note-line" aria-hidden="true" /> elements.
2. web/app/tokens.css, inside the existing @media print block: .print-card .note-line { border-bottom: 1px solid #000000; height: 2.2em; width: 100%; } and, outside any selector but inside @media print, @page { margin: 0.75in; }. Change nothing else.
Checks: cd web && npm test && npx tsc --noEmit && npm run build (all exit 0). Commit both files together.

Before the commit run .venv/bin/python -m pytest -q at the repo root. Everything must pass except test_guarded_commits_have_bob_task_receipt and test_bob_ledger_is_current; never edit docs/ yourself. Reply with the commit and the check results.
