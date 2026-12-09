# How I used IBM Bob

I built Heard with IBM Bob: 135 headless tasks, 155 receipt files and 4,089 Bob tool calls across the web app, API, transcript pipeline, MCP server and both phone apps. docs/BOB-LEDGER.md credits nonblank lines in selected product files by the last modifying commit's Bob-Task trailer.

## How I worked with Bob

I ran Bob headless, one small task at a time. For build tasks I supplied a prompt (bob_sessions/prompts/)
that names the files Bob may touch and the checks it must run, and set Bobcoin and turn limits on the
headless run; the ledger lists the prompt and limits where recorded. Bob worked
in Agent mode with the project rules in .bob/rules/project.md, wrote the code and the tests, ran the
checks, and committed its work with a "Bob-Task" trailer. I used Plan mode to write the build plan.

docs/BOB-TASKS.md lists the 155 receipt files in bob_sessions/receipts/ (2 are smoke tests), one row per file,
with recorded costs of 247.44 Bobcoins; 382 commits carry a Bob-Task trailer.
A few one-turn key checks saved no receipt.
Most runs stopped at a cap; when tested work was left uncommitted, I committed it unchanged under Bob's
trailer and said so in the commit.

## What Bob built

- The pipeline that reads FDA transcripts, splits speaker turns, lines them up with each video's word
  times, and keeps transcript text out of git.
- Search (Granite Embedding English R2 plus BM25), and the rules that trim self-introductions from clips.
- The first version of the safety screen that puts a 911 or 988 card first.
- Most of the web app: the tape deck, the playing moment with its words lighting up, the silent and
  safety states, the evidence page, share links, the print card, and Ask out loud (Granite Speech).
- The MCP server (list_meetings, ask_heard) at /api/mcp.
- The iPhone (SwiftUI) and Android (Kotlin) apps, with offline safety rules generated from the server's.
- Review fixes. For 11 patients and caregivers my first speaker rules hid, Claude reviewed the
  speakers and supplied the overrides; Bob wired them into the pipeline.

## What Bob did not do

- Plans and review: Claude (Anthropic) wrote the prompts and checked Bob's work before it landed (tests,
  builds, and the real app in a browser and on a phone).
- When Bob was unavailable (IBM restricted Bob on December 7; our key was rejected December 8) or its
  budgets ran out (December 8 and 9), Claude made the 33 changes listed in docs/CLAUDE-TASKS.md (B47d was
  shared: Bob wrote item 1, Claude item 2), among them the Granite client
  (api/granite.py), safety follow-ups from reviews, and the three fixes after the second claims audit. Each commit says "Built-by: Claude (Bob unavailable)" and counts as not Bob.
- Bob built the evidence page. The eval scripts, the labels, the December 8 evaluation and the December 9
  addendum were done outside Bob.
- .bob/custom_modes.yaml defines a verbatim-only mode; no run used it.
