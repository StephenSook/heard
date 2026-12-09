Agent mode. Add the privacy and terms page, link it, and make one silence message fit every surface. Touch only web/app/privacy/page.tsx (new), web/app/page.tsx, api/ask.py, tests/test_ask.py and bob_sessions/tasks.json. Add no dependencies. Be brief: read only web/app/judge/page.tsx (for the page style), web/app/page.tsx lines 880 to 895, api/ask.py lines 184 to 195 and tests/test_ask.py lines 740 to 755.

This task is B44. Its prompt is already at bob_sessions/prompts/44-privacy-page-and-silence-wording.md. Add B44 to bob_sessions/tasks.json (receipt slug 44-privacy-page-and-silence-wording, plan step "Step 8 (answer screen)", prompt 44-privacy-page-and-silence-wording.md, mode "Agent") in its own commit, first. Never create, edit or delete files in bob_sessions/receipts/. Commit each item as soon as its checks pass; never end the session with uncommitted work.

One commit per item. Subject "<type>: <what changed>", at most 72 characters; the body ends with "Bob-Task: B44". No Co-authored-by line. No push. Stage named paths only. ASCII only: straight quotes and apostrophes, no dashes of any kind between words.

1. The page. web/app/privacy/page.tsx, a server component styled like web/app/judge/page.tsx, with metadata title "Privacy and terms - Heard" and a main landmark. Use exactly this text: an h1 "Privacy and terms", then these sections, each an h2 with the lines as paragraphs or a list, and every URL as a link:

h2 "What happens to your question"
- Heard has no accounts and no sign-in.
- Your question goes to Heard's server. Heard's code does not save it to a database or write it to a log.
- To find a clip, the server sends your question and a few passages from FDA's public meeting transcripts to IBM Granite 4.2 8B. OpenRouter runs it on CoreWeave, and Heard's request requires zero data retention and turns data collection off.
- The server keeps your internet address in memory for about one minute, only to limit how many questions one person can send at once. It is not saved.
- In the iPhone and Android apps, the first safety check runs on the phone and sends nothing.

h2 "The videos"
- Clips play in YouTube's own embedded player, from FDA's YouTube channel. Heard uses YouTube API Services.
- By playing a clip you agree to the YouTube Terms of Service: https://www.youtube.com/t/terms
- YouTube may set cookies and collect data when the player loads. Google's Privacy Policy covers that: https://policies.google.com/privacy
- Heard never downloads, saves or changes the videos.

h2 "What Heard is not"
- Not medical advice. Talk to your own care team before you change anything.
- In an emergency, dial 911. To reach the 988 Suicide and Crisis Lifeline, call or text 988.
- Not affiliated with or endorsed by FDA.

h2 "Removing a clip"
- If you spoke at one of these meetings, or you are family or a caregiver of someone who did, use "Ask to remove this clip" under the clip. It opens a short form on GitHub; a free GitHub account is needed. Heard removes the clip within 7 days, and a removed clip never plays again.

In web/app/page.tsx add a footer link "Privacy and terms" to /privacy next to "For judges", in the same style. Check: cd web && npm test and npx tsc --noEmit (both exit 0). Commit.

2. One silence message for every surface. In api/ask.py the routed silence message ends "Pick a meeting on the deck to search another one."; change only that ending to "Pick a meeting to search another one." (the phone apps have a meeting list, not a deck). Update the assertion in tests/test_ask.py to match. Check: .venv/bin/python -m pytest -q tests/test_ask.py. Commit.

Before the last commit run .venv/bin/python -m pytest -q at the repo root. Everything must pass except test_guarded_commits_have_bob_task_receipt and test_bob_ledger_is_current, which fail until the runner adds the receipt and regenerates docs/BOB-LEDGER.md; never edit docs/ yourself. Reply with the commit list and the check results.
