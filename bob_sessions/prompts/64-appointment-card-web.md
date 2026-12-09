Agent mode. Lane C item 5: "Take this to my appointment". After a clip plays, the person can print one page to bring to a doctor: their question, the patient's exact words, where they were said, links to check them, and empty lines for their own notes. Web page only. Touch only web/lib/printcard.mjs (new), web/lib/printcard.test.mjs (new), web/app/page.tsx, the stylesheet that already styles the clip footer (find it with grep; do not create a new global stylesheet if one exists) and bob_sessions/tasks.json. Add no dependencies. Be brief: in page.tsx read only the clip result region (grep "Copy link to this clip" and read 60 lines around it) and the place where a question is sent (grep "handleSubmit").

This task is B64. Its prompt is already at bob_sessions/prompts/64-appointment-card-web.md. Add B64 to bob_sessions/tasks.json (receipt slug 64-appointment-card-web, plan step "Lane C item 5 (appointment card)", prompt 64-appointment-card-web.md, mode "Agent") in its own commit, first. Never create, edit or delete files in bob_sessions/receipts/. Commit each item as soon as its checks pass; never end the session with uncommitted work. Stage named paths only. Subject "<type>: <what changed>", at most 72 characters; the body ends with "Bob-Task: B64". No Co-authored-by line. No push. ASCII only, no em or en dashes, straight quotes.

1. web/lib/printcard.mjs exports printCard({ question, words, label, videoId, startSecond, sourceUrl, shareUrl }) returning { question, quote, label, links } where:
   - question is the trimmed question, or null when it is empty or missing (a clip opened from a shared link has no question).
   - quote is the words joined with single spaces, never changed in any other way (Heard never rewrites patient words).
   - label is the label unchanged.
   - links is, in this order: { text: "Watch this moment", url: "https://www.youtube.com/watch?v=" + videoId + "&t=" + Math.floor(startSecond) + "s" }, { text: "FDA transcript", url: sourceUrl }, { text: "This clip on Heard", url: shareUrl }. Leave out a link whose url would be empty.
   printcard.test.mjs (node:test): words joined exactly (punctuation kept), empty question gives null, start 12.9 gives t=12s, a missing sourceUrl drops that link only. Check: cd web && npm test (exit 0). Commit.

2. web/app/page.tsx: remember the question that produced the current result (the trimmed question sent with the ask; null for a clip opened from ?clip=). In the clip footer, after "Copy link to this clip", add a button "Print for my appointment" that calls window.print(). Render the card for the current clip in a section with className "print-card" and aria-hidden="true", hidden on screen. Card content, top to bottom:
   - heading "From Heard: one patient's own words"
   - "My question: <question>" (only when question is not null)
   - the quote in a blockquote, wrapped in straight double quotes
   - the label line
   - each link as its text followed by the full URL written out (a printed page cannot be clicked)
   - "My notes for my doctor:" and six empty ruled lines
   - "One person's experience, not medical advice. Heard is not affiliated with or endorsed by FDA."
   Print CSS (@media print): show only .print-card (everything else hidden), black text on white, no background colors or images, readable serif or system font at 12pt or larger, the card starting at the top of the page. On screen .print-card is display none.
   Checks: cd web && npm test && npx tsc --noEmit && npm run build (all exit 0). Commit.

Before the last commit run .venv/bin/python -m pytest -q at the repo root. Everything must pass except test_guarded_commits_have_bob_task_receipt and test_bob_ledger_is_current; never edit docs/ yourself. Reply with the commit list and the check results.
