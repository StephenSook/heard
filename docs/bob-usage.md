# How I used IBM Bob

IBM Bob built Heard: 135 headless tasks, 155 run receipts and 4,089 Bob tool calls across the web app, the API, the transcript pipeline, the MCP server and the iPhone and Android apps. docs/BOB-LEDGER.md counts every product line by author with git blame.

## How I worked with Bob

I ran Bob headless, one small task at a time. Each task is a short prompt in bob_sessions/prompts/ with
a Bobcoin cap and a turn cap, and it names the files Bob may touch and the checks it must run. Bob worked
in Agent mode with the project rules in .bob/rules/project.md, wrote the code and the tests, ran the
checks, and committed its work with a "Bob-Task" trailer. I used Plan mode to write the build plan.

bob_sessions/receipts/ holds 155 receipt files, listed in docs/BOB-TASKS.md (2 are smoke tests): 135 tasks,
4,089 Bob tool calls, recorded costs of 247.44 Bobcoins, and 382 commits that carry a Bob-Task trailer.
A few one-turn key checks saved no receipt.
The caps were tight on purpose, so most runs stopped at a cap. When a run stopped with tested work still
uncommitted, I checked the files and committed them unchanged under Bob's trailer, and the commit says so.

## What Bob built

- The pipeline that reads FDA transcripts, splits speaker turns, lines the transcript up with each
  video's word times, and keeps transcript text out of git.
- Search (Granite Embedding English R2 int8 ONNX plus BM25), and the rules that trim self-introductions
  and greetings from clips.
- The first version of the safety screen that puts a 911 or 988 card first.
- Most of the web app: the tape deck, the moment that plays with its words lighting up, the silent and
  safety states, the evidence page, share links, the printable appointment card, and Ask out loud with
  IBM Granite Speech in the browser.
- The MCP server (list_meetings, ask_heard) at /api/mcp.
- The iPhone app (SwiftUI) and the Android app (Kotlin), which carry offline safety rules generated from
  the server's rules.
- Fixes found in reviews, and the reviewed override list that brought 11 hidden patients and caregivers
  back into the search.

## What Bob did not do

- Plans and review: Claude (Anthropic) wrote the prompts and checked Bob's work before it landed: tests,
  type checks, builds, and the real app in a browser and on a phone.
- When Bob was unavailable (IBM restricted Bob on December 7, and our key was rejected on December 8) or out of
  Bobcoins (December 9), Claude built 30 tasks: the Granite client (api/granite.py), safety follow-ups from
  red-team and Codex reviews, request time limits and retries, share previews, the next-meeting buttons, two
  phone layout fixes, and three fixes found while filming (form history, the long COVID example, YouTube
  suggestions), the addendum on the evidence page, and the QR links for the apps. Each says "Built-by: Claude (Bob unavailable)" and counts as not Bob (docs/CLAUDE-TASKS.md).
- Bob built the evidence page. The eval scripts, the labels and the single final test run were done
  outside Bob.
- .bob/custom_modes.yaml defines a verbatim-only mode. No run used it.
