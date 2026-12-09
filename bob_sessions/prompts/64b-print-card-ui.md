Agent mode. Item 2 of B64 (item 1 is committed: 0988345 added web/lib/printcard.mjs and its tests; do not change them). Lane C item 5: "Take this to my appointment". Touch only web/app/page.tsx, web/app/tokens.css and bob_sessions/tasks.json. Add no dependencies. Be brief: in web/app/page.tsx read lines 1 to 30, 295 to 345, 595 to 645 (sendRequest; it already stores the request in lastRequestRef) and 990 to 1120 only; in web/app/tokens.css read only its last 40 lines and append the print rules at the end. Use printCard from ../lib/printcard.mjs and shareUrl from ../lib/share.mjs (already imported).

This task is B64b. Its prompt is already at bob_sessions/prompts/64b-print-card-ui.md. Add B64b to bob_sessions/tasks.json (receipt slug 64b-print-card-ui, plan step "Lane C item 5 (appointment card)", prompt 64b-print-card-ui.md, mode "Agent") in its own commit, first. Never create, edit or delete files in bob_sessions/receipts/. Commit as soon as the checks pass; never end the session with uncommitted work. Stage named paths only. Subject "<type>: <what changed>", at most 72 characters; the body ends with "Bob-Task: B64b". No Co-authored-by line. No push. ASCII only, no em or en dashes, straight quotes.

1. web/app/page.tsx: remember the question that produced the current result (the trimmed question sent with the ask; null for a clip opened from ?clip=). In the clip footer, after "Copy link to this clip", add a button "Print for my appointment" that calls window.print(). Render the card for the current clip in a section with className "print-card" and aria-hidden="true", hidden on screen. Card content, top to bottom:
   - heading "From Heard: one patient's own words"
   - "My question: <question>" (only when question is not null)
   - the quote in a blockquote, wrapped in straight double quotes
   - the label line
   - each link as its text followed by the full URL written out (a printed page cannot be clicked)
   - "My notes for my doctor:" and six empty ruled lines
   - "One person's experience, not medical advice. Heard is not affiliated with or endorsed by FDA."
   Print CSS (@media print): show only .print-card (everything else hidden), black text on white, no background colors or images, readable serif or system font at 12pt or larger, the card starting at the top of the page. On screen .print-card is display none.
   Checks: cd web && npm test && npx tsc --noEmit && npm run build (all exit 0). Commit.


Before the commit run .venv/bin/python -m pytest -q at the repo root. Everything must pass except test_guarded_commits_have_bob_task_receipt and test_bob_ledger_is_current; never edit docs/ yourself. Reply with the commit and the check results.
