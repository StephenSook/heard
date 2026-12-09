Agent mode. App Store review needs a support URL with a way to reach us, and a privacy policy that says how to withdraw consent and that there is nothing to delete. Fix both on the website. Touch only web/app/privacy/page.tsx, web/app/support/page.tsx (new), tests/test_web_policy_pages.py (new) and bob_sessions/tasks.json. Add no dependencies. Be brief: read web/app/privacy/page.tsx whole and nothing else in web/.

This task is B54. Its prompt is already at bob_sessions/prompts/54-privacy-contact-and-support-page.md. Add B54 to bob_sessions/tasks.json (receipt slug 54-privacy-contact-and-support-page, plan step "Step 11 (App Store)", prompt 54-privacy-contact-and-support-page.md, mode "Agent") in its own commit, first. Never create, edit or delete files in bob_sessions/receipts/. Commit each item as soon as its checks pass; never end the session with uncommitted work. Stage named paths only. Subject "<type>: <what changed>", at most 72 characters; the body ends with "Bob-Task: B54". No Co-authored-by line. No push. ASCII only, no em or en dashes, straight quotes.

1. web/app/privacy/page.tsx. In "Removing a clip", change 'under the clip.' to 'under the clip, on this website or in the iPhone app.' Add a section before the Back link, with the same markup style:
   <h2>Your choices</h2> as a list:
   - "Heard keeps nothing about you, so there is nothing to delete or download."
   - "In the iPhone app, tap Withdraw consent at the bottom of the screen. The first screen comes back, and the app sends nothing until you agree again. On the website, stop asking questions; nothing is stored."
   - "Questions, problems or privacy requests: open an issue on GitHub at github.com/StephenSook/heard/issues (a free GitHub account is needed)." with github.com/StephenSook/heard/issues/new/choose as the link target.
   Add a line under the Back link: <a href="/support">Help</a>.

2. web/app/support/page.tsx, a server component in the same markup style as the privacy page (div.stage > div.tv > main.screen.ev-screen), metadata title "Help - Heard". Content, in this order:
   <h1>Help</h1>
   <p>Heard plays the exact moment a real patient or caregiver answered a health question at a public FDA patient meeting, or tells you honestly that no one did.</p>
   <h2>How to use it</h2> list: "Type a question in your own words and tap Ask." / "Pick a meeting first if you want one condition only." / "Heard plays the clip at the second it starts and shows the FDA transcript page and line." / "If no one at the meetings answered it, Heard says so instead of guessing."
   <h2>Not medical advice</h2> <p>Heard shares what people said. Talk to your own care team before you change anything.</p>
   <h2>If you are in crisis</h2> list: "Call or text 988 (Suicide and Crisis Lifeline)." with tel:988 link / "In an emergency, dial 911." with tel:911 link.
   <h2>Contact</h2> list: "Questions or problems: open an issue on GitHub." linked to github.com/StephenSook/heard/issues/new/choose / "Ask to remove a clip: use the link under the clip." / "Privacy and terms" linked to /privacy.
   <p>Not affiliated with or endorsed by FDA.</p> then <p><a href="/">Back to Heard</a></p>.

3. tests/test_web_policy_pages.py, standard library only, reading the two .tsx files as text: support page exists; it contains "tel:988", "tel:911", "issues/new/choose", 'href="/privacy"', "Not medical advice", "Not affiliated with or endorsed by FDA."; privacy page contains "Withdraw consent", "nothing to delete", "issues/new/choose", 'href="/support"', "in the iPhone app"; neither file contains any character above code point 127 (no em or en dashes, no curly quotes). Checks: .venv/bin/python -m pytest -q tests/test_web_policy_pages.py (exit 0); cd web && npm test && npx tsc --noEmit (both exit 0). Commit items 1 to 3 together as one commit.

Before the commit run .venv/bin/python -m pytest -q at the repo root. Everything must pass except test_guarded_commits_have_bob_task_receipt and test_bob_ledger_is_current; never edit docs/ yourself. Reply with the commit list and the check results.
