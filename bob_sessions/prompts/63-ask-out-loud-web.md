Agent mode. Lane C item 4: "Ask out loud" on the web page. IBM Granite Speech 5.0 470M TurboCTC runs in the user's own browser (WebGPU) through IBM's own engine, so the audio never leaves the device. IBM publishes the engine, the ONNX runtime and the 4-bit model in its Hugging Face Space ibm-granite/granite-speech-streaming-webgpu (Apache-2.0). Do not copy any of IBM's files into the repo: IBM's engine looks its files up relative to the page ("./ort/", "./onnx-ctc/", "./ctc-capture-worklet.js"), so the site redirects those exact paths to IBM's files pinned at commit c3f59960a21ecac56964cf3e01dd01945c3bf173. Hugging Face sends Access-Control-Allow-Origin for these files (checked 2026-12-09 for https://heard-voices.vercel.app, including the 312 MB weights on cdn.hf.co).

Touch only web/lib/asr.mjs (new), web/lib/asr.test.mjs (new), web/next.config.mjs, web/app/page.tsx, web/app/privacy/page.tsx and bob_sessions/tasks.json. Add no dependencies. Be brief: in page.tsx read only lines 280 to 300 (state), 380 to 400 (mount effects) and 1000 to 1020 (the question form); grep for anything else you need.

This task is B63. Its prompt is already at bob_sessions/prompts/63-ask-out-loud-web.md. Add B63 to bob_sessions/tasks.json (receipt slug 63-ask-out-loud-web, plan step "Lane C item 4 (ask out loud)", prompt 63-ask-out-loud-web.md, mode "Agent") in its own commit, first. Never create, edit or delete files in bob_sessions/receipts/. Commit each item as soon as its checks pass; never end the session with uncommitted work. Stage named paths only. Subject "<type>: <what changed>", at most 72 characters; the body ends with "Bob-Task: B63". No Co-authored-by line. No push. ASCII only, no em or en dashes, straight quotes.

1. web/lib/asr.mjs exports:
   - ASR_SOURCE = "https://huggingface.co/spaces/ibm-granite/granite-speech-streaming-webgpu/resolve/c3f59960a21ecac56964cf3e01dd01945c3bf173"
   - ASR_FILES, exactly these 11 paths: "ort/ort.all.min.js", "ort/ort-wasm-simd-threaded.jsep.mjs", "ort/ort-wasm-simd-threaded.jsep.wasm", "granite-engine.js", "ctc-capture-worklet.js", "onnx-ctc/ctc_conformer_q4f16.onnx", "onnx-ctc/ctc_conformer_q4f16.onnx.data", "onnx-ctc/frontend_config.json", "onnx-ctc/mel_filters.bin", "onnx-ctc/stft_window.bin", "onnx-ctc/vocab.json".
   - asrRedirects(): one Next.js redirect per file, { source: "/" + f, destination: ASR_SOURCE + "/" + f, permanent: false }.
   - micSupported({ hasGpu, userAgent }): false when hasGpu is false or userAgent matches /Android|iPhone|iPad|iPod|Mobile/i (IBM says phones are not supported); true otherwise.
   - dictationText({ committed, tentative }): committed segments are separated by "\n\n"; join them and the tentative text with single spaces, collapse runs of whitespace, trim. Empty or missing parts give "".
   asr.test.mjs (node:test, like the other web/lib tests): 11 redirects, every destination starts with ASR_SOURCE and the commit, no source contains ".."; micSupported false for an iPhone, an Android and a no-GPU case, true for desktop Chrome; dictationText for committed only, tentative only, both, extra spaces, and undefined parts. Check: cd web && npm test (exit 0). Commit.

2. web/next.config.mjs: import { asrRedirects } from "./lib/asr.mjs" and add async redirects() { return asrRedirects(); }. Keep everything else unchanged. Check: cd web && npm run build (exit 0). Commit.

3. web/app/page.tsx: an "Ask out loud" button in the question row, before the Ask button.
   - Show it only when, after mount, micSupported({ hasGpu: "gpu" in navigator, userAgent: navigator.userAgent }) is true and (await navigator.gpu.requestAdapter()) is not null. Never render it on the server.
   - type="button", disabled while waiting. While listening its label is "Stop" and aria-pressed is true.
   - First click: if window.GraniteEngine is missing, load "/ort/ort.all.min.js" then "/granite-engine.js" with script elements appended to document.head, one after the other, awaiting each onload (onerror rejects). Then await window.GraniteEngine.init({ onProgress }) once, showing "Getting IBM Granite Speech ready: N%" (N = Math.round(pct)) in a one-line note under the question row; a cached load reports pct 100.
   - Then getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: false, autoGainControl: false } }) and handle = await window.GraniteEngine.startDictation({ stream, onTranscript: (s) => setQuestion(dictationText(s)), onError }). Note: "Listening. Tap Stop when you finish."
   - Stop: await handle.stop(), stop every track of the stream, note "Check the words, then tap Ask.", focus the question input. Never submit the question automatically: the model mishears some drug names, so the person reads and fixes the words first.
   - Errors: a NotAllowedError shows "Heard can't use the microphone. Type your question instead."; anything else shows "Speaking isn't working here. Type your question instead." Always leave the text box working.
   - While the model loads (first visit only) the note's second line says "IBM Granite Speech runs on this computer. Your voice is never sent anywhere."
   - On unmount, stop dictation and the tracks. Ignore a stale callback after Stop (a generation counter, like the existing request handling).
   - Declare the GraniteEngine shape on Window in the file ({ init, startDictation }) so tsc passes without any.
   Checks: cd web && npm test && npx tsc --noEmit && npm run build (all exit 0). Commit.

4. web/app/privacy/page.tsx, in "What happens to your question", add one item after the IBM Granite 4.2 8B item: "If you tap Ask out loud (desktop browsers with WebGPU), IBM Granite Speech 5.0 turns your voice into words on your own computer. The audio is never sent anywhere. The speech model and its code load from IBM's own page on Hugging Face." Checks: cd web && npx tsc --noEmit && npm run build. Commit.

Before the last commit run .venv/bin/python -m pytest -q at the repo root. Everything must pass except test_guarded_commits_have_bob_task_receipt and test_bob_ledger_is_current; never edit docs/ yourself. Reply with the commit list and the check results.
