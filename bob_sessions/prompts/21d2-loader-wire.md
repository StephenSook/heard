Agent mode. Fix three bugs in web/app/Loader.tsx and wire it into the page. Touch only web/app/Loader.tsx, web/app/page.tsx and bob_sessions/tasks.json. Add no npm dependencies. Be brief: about 16 turns, no exploration beyond reading web/app/Loader.tsx, web/app/page.tsx and web/lib/progress.mjs.

This task is B21d2. Its prompt is already at bob_sessions/prompts/21d2-loader-wire.md. Add B21d2 to bob_sessions/tasks.json (receipt slug 21d2-loader-wire, plan step "Step 8 (loader)", prompt 21d2-loader-wire.md, mode "Agent") in its own commit, first. Never create, edit or delete files in bob_sessions/receipts/. Commit each item as soon as its checks pass, before starting the next item; never end the session with uncommitted work.

One commit per item. Write a real subject in the form "<type>: <what changed>"; body ends with the trailer "Bob-Task: B21d2". No Co-authored-by line. No push. Stage named paths only. ASCII only in every file and every string on screen. Never use an FDA logo or image, and never write anything that says or suggests FDA made, sponsors or endorses Heard.

1. Fix web/app/Loader.tsx:
   - The 15 s timer sets readyRef.current = true, but every render runs readyRef.current = ready, which sets it back to false. Keep a separate forcedRef that only the 15 s timer sets, and use ready || forcedRef.current wherever the loader decides it is ready.
   - Under prefers-reduced-motion: reduce the loader never hides itself. In that mode: show Math.round(target); when ready (or forced), set the status text to "Loaded" and call onDone at once (no 350 ms wait, no fade).
   - onDone must run once only, however many times the effects re-run (guard it with a ref).
   Run npx tsc --noEmit in web/. Commit.

2. Wire it into web/app/page.tsx:
   - Count three jobs, each once: the /api/meetings fetch finished (success or failure), document.fonts.ready resolved, and loadYTApi() resolved (call it on mount). Keep a number done (0 to 3).
   - Render <Loader done={done} total={3} onDone={() => setLoaderGone(true)} /> while loaderGone is false, as the first child of the page so it is in the first HTML. Once gone it never comes back.
   Run npm test, npm run build and npx tsc --noEmit in web/ and make all three pass. Commit.

Before the last commit run npm test in web/ and .venv/bin/python -m pytest -q at the repo root. Everything must pass except test_guarded_commits_have_bob_task_receipt and test_bob_ledger_is_current, which fail until the runner adds the receipt and regenerates docs/BOB-LEDGER.md; never edit docs/ yourself. Reply with the commit list and the check results.
