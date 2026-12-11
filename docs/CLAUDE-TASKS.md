# Tasks Claude built while IBM Bob was unavailable

IBM restricted the Bob service globally on 2026-12-07 at 09:53 EST
(status.bob.ibm.com), and from 2026-12-08 04:23 EST Bob rejected this
project's key with "Invalid or expired API key" (re-checked 04:42, 05:57 and
07:01 EST). The build plan says to build with Bob and finish with Claude, and
to keep the Bob share of product code at or above 60% (docs/BOB-LEDGER.md).

Each row is one task that Claude built from the same reviewed prompt Bob would
have run (bob_sessions/prompts/). Its commits carry "Claude-Task: <id>" and
"Built-by: Claude (Bob unavailable)" instead of a Bob-Task trailer, and they
count as not Bob in the ledger. The web page (B18) and the MCP server (B20)
stay with Bob.

| Task | Prompt | Why Claude | Commits |
|---|---|---|---|
| B14g | 14g-chunk-lines.md | Bob key rejected at 07:01 EST, 2026-12-08 | ab3d7e7, 8e3f8d7, a113a67, 249634c |
| B16 | 16-granite.md | Bob key rejected at 07:10 EST, 2026-12-08 | 1fdec3d, e271cbe, e4e486d |
| B17 | 17-ask.md | Bob key rejected at 07:14 EST, 2026-12-08 | c90b6b9, eee6546 |
| S5 | none (red-team R5 follow-up, no Bob prompt) | Bob key rejected at 07:14 EST, 2026-12-08 | e539e8d |
| B17b | 17b-app.md | Bob key rejected at 07:21 EST, 2026-12-08 | 40b8700, 6ecba03, c5c71d5, 3451e97, a182e54 |
| S6 | none (red-team R6 follow-up, no Bob prompt) | Bob key rejected at 07:21 EST, 2026-12-08 | 8565244 |
| S7 | none (Codex and Gemini reviews of the fallback code, no Bob prompt) | Bob key rejected at 07:21 EST, 2026-12-08 | 1fba08a, be33a64, f6d0f33, 963d868, f6fc359, 3880dbb |
| S8 | none (red-team R7 follow-up, no Bob prompt) | Bob key rejected at 08:05 EST, 2026-12-08 | 47ff1ca |
| S9 | none (red-team R8 follow-up, no Bob prompt) | Bob key rejected at 08:05 EST, 2026-12-08 | 46d4514 |
| B19b | 19b-evidence.md | Bob key rejected at 08:05 EST, 2026-12-08 | e4cb7cb, c5278f8, bc4e1fe, c2b0350, 7d08b9d |
| B34 | 34-safety-card-and-notice.md | Bob account 2 out of Bobcoins (50 of 50), 2026-12-08 | 134b637 |
| S10 | none (B35 review follow-up: /judge main landmark, no Bob prompt) | one-line review fix after B35 | c09346d |
| B47d | 47d-android-safe-links.md (item 2; Bob wrote item 1, 7821232) | Bob account 3 out of Bobcoins (49.99 of 50), 2026-12-08 | 516e418 |
| C62r | none (revert of B62 item 2, 3ab3643, after the dev chorus check; no Bob prompt) | Bob account 2 Pro month out of Bobcoins (50 of 50) and key revoked, 2026-12-09 | a2bab25 |
| C76 | none (fixes B76, 6bbaba7, which multiplied multi-video meetings; no Bob prompt) | Bob account 1 Pro month out of Bobcoins (50 of 50), 2026-12-09 | 8111abe |
| C77 | none (B69, 41d371d, added OUTAGE_HEADING but did not render it; no Bob prompt) | Bob account 1 Pro month out of Bobcoins (50 of 50), 2026-12-09 | 78584f9 |
| C78 | 74-request-deadlines.md (written for Bob as B74, never run; built by Claude after three review rounds: Codex, Grok, Codex) | Bob account 1 Pro month out of Bobcoins (50 of 50), 2026-12-09 | 717ee67, c274449, 68d8b84, 5469feb, b77785a, 905dde7, f1d1bf0, 88c09c6, ae59f5a, ff6c386 |
| C79 | none (audit gap 14: shared links previewed with the generic title; no Bob prompt) | Bob account 1 Pro month out of Bobcoins (50 of 50), 2026-12-09 | eecbd76, e7e63af, 942c888 |
| C80 | none (audit gap 11: silence could only repeat the same meeting; no Bob prompt) | Bob account 1 Pro month out of Bobcoins (50 of 50), 2026-12-09 | eb2a475, 069e71f |
| C81 | none (Codex review of C78: model-path emergency card lacked 988; no Bob prompt) | Bob account 1 Pro month out of Bobcoins (50 of 50), 2026-12-09 | 02536b5, 355d43f |
| C83 | none (phone check: the Meeting select overflowed the card at 390 px; no Bob prompt) | Bob account 1 Pro month out of Bobcoins (50 of 50), 2026-12-09 | 3c0e952 |
| C84 | none (audit addendum: offline screen missed plain present-tense emergencies; no Bob prompt) | Bob account 1 Pro month out of Bobcoins (50 of 50), 2026-12-09 | c6419b4 |
| C85 | none (phone check: meeting length and report link ran together; no Bob prompt) | Bob account 1 Pro month out of Bobcoins (50 of 50), 2026-12-09 | 6d1ff20 |
| C86 | none (film take check: ?m= prefill left the deck on All meetings; no Bob prompt) | Bob account 1 Pro month out of Bobcoins (50 of 50), 2026-12-09 | 3662ba1 |
| C87 | none (film take: Chrome offered a typed question back from its form history; no Bob prompt) | Bob account 1 Pro month out of Bobcoins (50 of 50), 2026-12-09 | 33292c2 |
| C88 | none (chip check: the long COVID example went silent 3 of 3; no Bob prompt) | Bob account 1 Pro month out of Bobcoins (50 of 50), 2026-12-09 | ac16ef1 |
| C89 | none (film take: YouTube end screen could suggest other channels; no Bob prompt) | Bob account 1 Pro month out of Bobcoins (50 of 50), 2026-12-09 | 50b59ab |
| C90 | none (audit item: the Dec 9 addendum was not on the evidence page; no Bob prompt) | Bob account 1 Pro month out of Bobcoins (50 of 50), 2026-12-09 | b086f79, d6c8e15 |
| C91 | none (film and page QR codes needed stable /get/android and /get/ios routes; no Bob prompt) | All Bob accounts out of Bobcoins, 2026-12-09 | aa8c335 |
| C91b | none (live check: /get/ios answered 404 because .vercelignore dropped web/app/get/ios; no Bob prompt) | All Bob accounts out of Bobcoins, 2026-12-09 | 0273dd7 |
| C92 | none (claims audit round 2: the silent message claimed "no one spoke"; no Bob prompt) | All Bob accounts out of Bobcoins, 2026-12-09 | 9d545be |
| C93 | none (claims audit round 2: print and share text said "patient" for every clip; no Bob prompt) | All Bob accounts out of Bobcoins, 2026-12-09 | bea8d5c |
| C94 | none (claims audit round 2: a playable FDA presenter clip; phrase scan removed 48 work-role clips; no Bob prompt) | All Bob accounts out of Bobcoins, 2026-12-09 | 972fbfd |
| C95 | none (Stephen read all 107 test labels against their clips; the evidence page said no human checked them; no Bob prompt) | All Bob accounts out of Bobcoins, 2026-12-09 | c2bdac6 |
| C96 | none (whole-repo review: build_offsets deleted the committed offsets when timing files were missing and exited 0; no Bob prompt) | All Bob accounts out of Bobcoins, 2026-12-09 | a7158a7 |
| C97 | none (whole-repo review: MCP dropped the 911 and 988 lines for a question over 500 characters; no Bob prompt) | All Bob accounts out of Bobcoins, 2026-12-09 | af637cd |
| C98 | none (whole-repo review: a superseded Ask out loud start could leave the microphone on; no Bob prompt) | All Bob accounts out of Bobcoins, 2026-12-09 | ebc6cc8 |
| C99 | none (whole-repo review: the judge page stated the per-person limit as exact; no Bob prompt) | All Bob accounts out of Bobcoins, 2026-12-09 | a7058a1 |
| C100 | none (whole-repo review: the evidence page said the addendum ran "with the same rules"; no Bob prompt) | All Bob accounts out of Bobcoins, 2026-12-09 | 047e8be |
| C101 | none (wiring review: the privacy page left out the Android removal link; no Bob prompt) | All Bob accounts out of Bobcoins, 2026-12-09 | f0f9144 |
| C102 | none (code review: the MCP instructions still said "no one spoke" and "real patients"; no Bob prompt) | All Bob accounts out of Bobcoins, 2026-12-09 | 38e94c3 |
| C103 | none (Codex review of the C98 diff: Stop on Ask out loud could stop a new session's microphone; no Bob prompt) | All Bob accounts out of Bobcoins, 2026-12-09 | d478b9f |
| C104 | none (Codex review of the C96 diff: a build_offsets crash still deleted committed offsets; no Bob prompt) | All Bob accounts out of Bobcoins, 2026-12-09 | 874039a |
| C105 | none (Codex review of the C97 diff: an over-long MCP dose question lost the 911 and 988 lines; no Bob prompt) | All Bob accounts out of Bobcoins, 2026-12-09 | 8873649 |
| C106 | none (Codex review round 2: a failed offsets write could leave a truncated file; no Bob prompt) | All Bob accounts out of Bobcoins, 2026-12-09 | 34f6892 |
| C107 | none (silent-failure review: the Android app showed the outage card with no explanation; Stephen approved a new APK; no Bob prompt) | All Bob accounts out of Bobcoins, 2026-12-09 | 6234a08 |
| C108 | none (the /get/ios switch needed a commit after Apple approves, which the submission freeze rules out; no Bob prompt) | All Bob accounts out of Bobcoins, 2026-12-09 | abff4be |
| C109 | none (App Review rejected iPhone 1.0 (2) on Dec 10 under 1.4.1, citations, and 5.2.3, rights to the FDA videos; Stephen asked for a fix and resubmission; no Bob prompt) | All Bob accounts out of Bobcoins, 2026-12-09 | 5e1b034 |
| C110 | none (the scheduled live probe failed one check, a 403 from the unauthenticated GitHub release API on a shared runner, while the site was fine; no Bob prompt) | All Bob accounts out of Bobcoins, 2026-12-09 | 692946c |

a113a67 is not in the prompt: it fixes a name leak in 8e3f8d7 that the
automated commit security review found (a clip's lead or end pad could reach a
name in the next or previous chunk).
