import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  ASR_LOAD_LIMIT_MS,
  ASR_SLOW_NOTE,
  YT_SCRIPT_LIMIT_MS,
  askDisabled,
  cancellable,
  copyShareLink,
  isCancelled,
  makeScriptLoader,
  resetYtBootstrap,
  startupOverlayShown,
  ytApiReady,
  ytScriptUrl,
} from "./recover.mjs";
import { withDeadline } from "./deadline.mjs";

const flush = () => new Promise((r) => setImmediate(r));

// ---------------------------------------------------------------------------
// Ask out loud
// ---------------------------------------------------------------------------

test("Ask out loud stops waiting for the speech model after 90 s", () => {
  assert.equal(ASR_LOAD_LIMIT_MS, 90000);
});

test("the slow-load note tells the person to type instead", () => {
  assert.equal(ASR_SLOW_NOTE, "Ask out loud could not load here. Type your question instead.");
  assert.match(ASR_SLOW_NOTE, /^[\x20-\x7e]+$/);
});

test("askDisabled: Ask is off while dictation listens", () => {
  assert.equal(askDisabled({ waiting: false, listening: true }), true);
});

test("askDisabled: pressing Stop (listening off) turns Ask back on", () => {
  assert.equal(askDisabled({ waiting: false, listening: false }), false);
});

test("askDisabled: Ask is off while a question is being searched", () => {
  assert.equal(askDisabled({ waiting: true, listening: false }), true);
  assert.equal(askDisabled({ waiting: true, listening: true }), true);
});

// ---------------------------------------------------------------------------
// cancellable: a typed question cancels a speech-model wait
// ---------------------------------------------------------------------------

test("cancellable: cancel rejects the wait with Cancelled", async () => {
  const wait = cancellable(new Promise(() => {}));
  wait.cancel();
  await assert.rejects(wait.promise, (err) => isCancelled(err));
});

test("cancellable: cancelling also clears the 90 s timer wrapped around it", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  let fired = 0;
  const wait = cancellable(new Promise(() => {}));
  const limited = withDeadline(wait.promise, ASR_LOAD_LIMIT_MS, () => fired++);
  t.mock.timers.tick(30000);
  wait.cancel();
  await assert.rejects(limited, (err) => isCancelled(err));
  t.mock.timers.tick(120000);
  await flush();
  assert.equal(fired, 0, "no timeout fires after the cancel (it would steal focus)");
});

test("cancellable: a wait that finishes first resolves, and a late cancel does nothing", async () => {
  const wait = cancellable(Promise.resolve("ready"));
  assert.equal(await wait.promise, "ready");
  wait.cancel();
  assert.equal(await wait.promise, "ready");
});

test("cancellable: the work itself keeps going after a cancel", async () => {
  let finish;
  const work = new Promise((r) => (finish = r));
  const wait = cancellable(work);
  wait.cancel();
  await assert.rejects(wait.promise);
  finish("loaded");
  assert.equal(await work, "loaded", "a later tap can still reuse the load");
});

test("isCancelled is false for other errors", () => {
  assert.equal(isCancelled(new Error("x")), false);
  assert.equal(isCancelled(null), false);
});

// ---------------------------------------------------------------------------
// makeScriptLoader
// ---------------------------------------------------------------------------

// An inject() that records each attempt's fail function.
function recorder() {
  const fails = [];
  return { fails, inject: (fail) => fails.push(fail) };
}

test("loader: loads the script once and resolves every waiter when ready", async () => {
  const r = recorder();
  const loader = makeScriptLoader(r.inject);
  const a = loader.load();
  const b = loader.load();
  assert.equal(r.fails.length, 1, "two answers share one script tag");
  assert.equal(loader.state(), "loading");
  loader.ready();
  await Promise.all([a, b]);
  assert.equal(loader.state(), "ready");
  await loader.load();
  assert.equal(r.fails.length, 1, "a ready script is not added again");
});

test("loader: a failed script rejects every waiter and resets to idle", async () => {
  const r = recorder();
  const loader = makeScriptLoader(r.inject);
  const a = loader.load();
  const b = loader.load();
  r.fails[0](new Error("script error"));
  await assert.rejects(a, /script error/);
  await assert.rejects(b, /script error/);
  assert.equal(loader.state(), "idle");
});

test("loader: after a failure the next answer adds the script again", async () => {
  const r = recorder();
  const loader = makeScriptLoader(r.inject);
  const first = loader.load();
  r.fails[0](new Error("script error"));
  await assert.rejects(first);
  const second = loader.load();
  assert.equal(r.fails.length, 2, "a second script tag is added");
  loader.ready();
  await second;
  assert.equal(loader.state(), "ready");
});

test("loader: each attempt gets its own number, so a retry can use a fresh URL", async () => {
  const attempts = [];
  const fails = [];
  const loader = makeScriptLoader((fail, attempt) => {
    attempts.push(attempt);
    fails.push(fail);
  });
  const first = loader.load();
  fails[0](new Error("hung"));
  await assert.rejects(first);
  const second = loader.load();
  assert.deepEqual(attempts, [1, 2]);
  loader.ready();
  await second;
});

test("ytScriptUrl: the first attempt uses the plain URL, a retry a fresh one", () => {
  assert.equal(ytScriptUrl(1), "https://www.youtube.com/iframe_api");
  assert.equal(ytScriptUrl(2), "https://www.youtube.com/iframe_api?attempt=2");
  assert.notEqual(ytScriptUrl(2), ytScriptUrl(3));
});

// ---------------------------------------------------------------------------
// YouTube's bootstrap: iframe_api sets YT.loading = 1, inserts
// #www-widgetapi-script, and never clears YT.loading. The widget script
// defines YT.Player and calls onYouTubeIframeAPIReady.
// ---------------------------------------------------------------------------

function fakeDoc(present) {
  const doc = { removed: 0 };
  doc.getElementById = (id) =>
    present && id === "www-widgetapi-script"
      ? {
          remove: () => {
            doc.removed++;
          },
        }
      : null;
  return doc;
}

test("ytApiReady: only when YT.Player is a function", () => {
  assert.equal(ytApiReady({ YT: { Player: function () {} } }), true);
  assert.equal(ytApiReady({}), false);
  assert.equal(ytApiReady({ YT: { loading: 1, loaded: 0 } }), false, "a late callback with no Player does not count");
  assert.equal(ytApiReady({ YT: { Player: {} } }), false);
  assert.equal(ytApiReady(undefined), false);
});

test("resetYtBootstrap: a hung widget script is removed and YT.loading cleared", () => {
  const win = { YT: { loading: 1, loaded: 0 } };
  const doc = fakeDoc(true);
  resetYtBootstrap(win, doc);
  assert.equal(doc.removed, 1);
  assert.equal(win.YT.loading, 0, "the next iframe_api run inserts a fresh widget script");
});

test("resetYtBootstrap: works on a YT that cannot be deleted (a global var)", () => {
  const win = {};
  const yt = { loading: 1, loaded: 0 };
  Object.defineProperty(win, "YT", { value: yt, writable: true, enumerable: true, configurable: false });
  const doc = fakeDoc(true);
  resetYtBootstrap(win, doc);
  assert.equal(win.YT, yt, "YT is kept, not deleted");
  assert.equal(win.YT.loading, 0);
  assert.equal(doc.removed, 1);
});

test("resetYtBootstrap: leaves a loaded API alone, and is safe with no YT", () => {
  const loaded = { YT: { loading: 1, loaded: 1, Player: function () {} } };
  const doc = fakeDoc(true);
  resetYtBootstrap(loaded, doc);
  assert.equal(loaded.YT.loading, 1);
  assert.equal(doc.removed, 0);
  const none = {};
  const doc2 = fakeDoc(false);
  resetYtBootstrap(none, doc2);
  assert.equal(none.YT, undefined);
  assert.equal(doc2.removed, 0);
});

test("loader: a late failure from an old attempt does not touch the new one", async () => {
  const r = recorder();
  const loader = makeScriptLoader(r.inject);
  const first = loader.load();
  r.fails[0](new Error("first"));
  await assert.rejects(first);
  const second = loader.load();
  r.fails[0](new Error("first again"));
  assert.equal(loader.state(), "loading");
  loader.ready();
  await second;
});

test("loader: a failure after ready is ignored", async () => {
  const r = recorder();
  const loader = makeScriptLoader(r.inject);
  const p = loader.load();
  loader.ready();
  await p;
  r.fails[0](new Error("late"));
  assert.equal(loader.state(), "ready");
});

test("loader: an inject that throws rejects and resets", async () => {
  let calls = 0;
  const loader = makeScriptLoader(() => {
    calls++;
    if (calls === 1) throw new Error("no document");
  });
  await assert.rejects(loader.load(), /no document/);
  assert.equal(loader.state(), "idle");
  const p = loader.load();
  assert.equal(calls, 2);
  loader.ready();
  await p;
});

test("loader: a failure without an Error still rejects with an Error", async () => {
  const r = recorder();
  const loader = makeScriptLoader(r.inject);
  const p = loader.load();
  r.fails[0]();
  await assert.rejects(p, (err) => err instanceof Error);
});

// ---------------------------------------------------------------------------
// makeScriptLoader: a script that never fires load or error
// ---------------------------------------------------------------------------

// An inject() that records each attempt and returns a cleanup that counts
// removed script tags.
function tagRecorder() {
  const rec = { fails: [], removed: 0 };
  rec.inject = (fail) => {
    rec.fails.push(fail);
    return () => {
      rec.removed++;
    };
  };
  return rec;
}

test("the YouTube script gets 10 s per attempt", () => {
  assert.equal(YT_SCRIPT_LIMIT_MS, 10000);
});

test("loader: an attempt that never loads or fails times out and resets", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const rec = tagRecorder();
  const loader = makeScriptLoader(rec.inject, { timeoutMs: 10000 });
  const a = loader.load();
  const b = loader.load();
  t.mock.timers.tick(9999);
  await flush();
  assert.equal(loader.state(), "loading");
  t.mock.timers.tick(1);
  await assert.rejects(a, /did not load/);
  await assert.rejects(b, /did not load/);
  assert.equal(loader.state(), "idle");
  assert.equal(rec.removed, 1, "the stuck script tag is removed");
  const c = loader.load();
  assert.equal(rec.fails.length, 2, "the next answer adds a fresh script tag");
  loader.ready();
  await c;
  assert.equal(loader.state(), "ready");
});

test("loader: ready before the limit clears the attempt timer", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const rec = tagRecorder();
  const loader = makeScriptLoader(rec.inject, { timeoutMs: 10000 });
  const a = loader.load();
  t.mock.timers.tick(5000);
  loader.ready();
  await a;
  t.mock.timers.tick(60000);
  await flush();
  assert.equal(loader.state(), "ready");
  assert.equal(rec.removed, 0);
});

test("loader: an error event clears the attempt timer and removes the tag once", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const rec = tagRecorder();
  const loader = makeScriptLoader(rec.inject, { timeoutMs: 10000 });
  const a = loader.load();
  rec.fails[0](new Error("script error"));
  await assert.rejects(a, /script error/);
  assert.equal(rec.removed, 1);
  t.mock.timers.tick(60000);
  await flush();
  assert.equal(rec.removed, 1, "the timer does not fire after the error");
  assert.equal(loader.state(), "idle");
});

test("loader: a timed-out script that runs late still makes the loader ready", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const rec = tagRecorder();
  const loader = makeScriptLoader(rec.inject, { timeoutMs: 10000 });
  const a = loader.load();
  t.mock.timers.tick(10000);
  await assert.rejects(a);
  const b = loader.load();
  loader.ready(); // the first script finally ran
  await b;
  t.mock.timers.tick(60000);
  await flush();
  assert.equal(loader.state(), "ready", "the second attempt's timer was cleared");
  assert.equal(rec.removed, 1);
});

test("loader: without timeoutMs an attempt waits for load or error", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const rec = tagRecorder();
  const loader = makeScriptLoader(rec.inject);
  loader.load().catch(() => {});
  t.mock.timers.tick(600000);
  await flush();
  assert.equal(loader.state(), "loading");
});

// ---------------------------------------------------------------------------
// The startup overlay never covers an answer (or the YouTube player)
// ---------------------------------------------------------------------------

test("startupOverlayShown: shown while starting up with no answer yet", () => {
  assert.equal(startupOverlayShown({ loaderGone: false, result: null }), true);
});

test("startupOverlayShown: gone as soon as any answer exists", () => {
  assert.equal(startupOverlayShown({ loaderGone: false, result: { status: "play" } }), false);
  assert.equal(startupOverlayShown({ loaderGone: false, result: { status: "card" } }), false);
});

test("startupOverlayShown: gone once the loader finished", () => {
  assert.equal(startupOverlayShown({ loaderGone: true, result: null }), false);
});

// ---------------------------------------------------------------------------
// copyShareLink: a late clipboard answer never touches a newer clip
// ---------------------------------------------------------------------------

function copySpy() {
  const calls = [];
  return { calls, on: { copied: () => calls.push(["copied"]), fallback: (u) => calls.push(["fallback", u]) } };
}

test("copyShareLink: copied while the clip is still current", async () => {
  const spy = copySpy();
  await copyShareLink("https://h/m/A", () => Promise.resolve(), () => true, spy.on);
  assert.deepEqual(spy.calls, [["copied"]]);
});

test("copyShareLink: a refused copy shows the link as a fallback", async () => {
  const spy = copySpy();
  await copyShareLink("https://h/m/A", () => Promise.reject(new Error("denied")), () => true, spy.on);
  assert.deepEqual(spy.calls, [["fallback", "https://h/m/A"]]);
});

test("copyShareLink: no clipboard at all also shows the fallback", async () => {
  const spy = copySpy();
  const missing = () => {
    throw new TypeError("Cannot read properties of undefined (reading 'writeText')");
  };
  await copyShareLink("https://h/m/A", missing, () => true, spy.on);
  assert.deepEqual(spy.calls, [["fallback", "https://h/m/A"]]);
});

test("copyShareLink: once a newer clip opened, a late answer does nothing", async () => {
  let current = "A";
  let finishOk;
  let finishFail;
  const okSpy = copySpy();
  const ok = copyShareLink("https://h/m/A", () => new Promise((r) => (finishOk = r)), () => current === "A", okSpy.on);
  const failSpy = copySpy();
  const bad = copyShareLink("https://h/m/A", () => new Promise((_r, j) => (finishFail = j)), () => current === "A", failSpy.on);
  await flush();
  current = "B"; // clip B opened while both copies were pending
  finishOk();
  finishFail(new Error("denied"));
  await ok;
  await bad;
  assert.deepEqual(okSpy.calls, [], "no stale 'Link copied' or reset timer for B");
  assert.deepEqual(failSpy.calls, [], "A's link never shows under B");
});

// ---------------------------------------------------------------------------
// The page uses these
// ---------------------------------------------------------------------------

const PAGE = readFileSync(new URL("../app/page.tsx", import.meta.url), "utf8");

test("page.tsx: the Ask button and Enter both respect askDisabled", () => {
  assert.match(PAGE, /<button type="submit" disabled=\{askDisabled\(\{ waiting, listening \}\)\}/);
  assert.match(PAGE, /if \(askDisabled\(\{ waiting, listening \}\)\) return;\s*sendRequest\(/);
});

test("page.tsx: starting any request cancels a speech attempt in progress", () => {
  assert.match(PAGE, /async \(req: AskRequest, cardNotice\?: Notice \| null\) => \{[\s\S]{0,400}?cancelSpeech\(\);/);
  assert.match(PAGE, /function loadSharedClip\(id: string\) \{\s*cancelSpeech\(\);/);
  assert.match(PAGE, /const wait = cancellable\(prepareAsr\(\)\);/);
  assert.match(PAGE, /asrCancelWaitRef\.current = wait\.cancel;/);
});

test("page.tsx: the speech model wait is limited and ends in the text box", () => {
  assert.match(PAGE, /await withDeadline\(wait\.promise, ASR_LOAD_LIMIT_MS\)/);
  assert.match(PAGE, /setAsrNote\(ASR_SLOW_NOTE\);\s*questionInputRef\.current\?\.focus\(\);/);
});

test("page.tsx: the YouTube script uses the resettable loader", () => {
  assert.match(PAGE, /const ytLoader = makeScriptLoader\(/);
  assert.match(PAGE, /script\.onerror = \(\) => \{/);
  assert.doesNotMatch(PAGE, /ytApiLoaded/);
});

test("page.tsx: a YouTube script retry uses a fresh URL", () => {
  assert.match(PAGE, /\(fail, attempt\) => \{/);
  assert.match(PAGE, /script\.src = ytScriptUrl\(attempt\);/);
});

test("page.tsx: the loader counts YouTube as ready only with YT.Player, and resets the bootstrap on failure", () => {
  assert.match(PAGE, /if \(ytApiReady\(window\)\) ytLoader\.ready\(\);/);
  assert.doesNotMatch(PAGE, /if \(prev\) prev\(\);\s*ytLoader\.ready\(\);/);
  assert.match(PAGE, /script\.remove\(\);\s*resetYtBootstrap\(window, document\);/);
});

test("page.tsx: each YouTube script attempt has a time limit and removes its tag", () => {
  assert.match(PAGE, /\{ timeoutMs: YT_SCRIPT_LIMIT_MS \}/);
  assert.match(PAGE, /return \(\) => \{\s*script\.remove\(\);/);
});

test("page.tsx: a failed YouTube script shows the player fallback", () => {
  assert.match(PAGE, /\}\)\.catch\(\(\) => \{[^}]*if \(cancelled\) return;\s*clearTimeout\(readyTimer\);\s*fireFail\(\);/);
});

test("page.tsx: warming up the YouTube script never leaves a rejection unhandled", () => {
  assert.doesNotMatch(PAGE, /^\s*loadYTApi\(\);\s*$/m);
});

test("page.tsx: the startup overlay is drawn only while no answer exists, and ends for good", () => {
  assert.match(PAGE, /\{startupOverlayShown\(\{ loaderGone, result \}\) && \(\s*<Loader/);
  assert.match(PAGE, /if \(result !== null && !loaderGone\) setLoaderGone\(true\);/);
});

test("page.tsx: Copy link checks the answer and a new request clears the copy timer", () => {
  assert.match(PAGE, /const answerAt = latestAnswerRef\.current;/);
  assert.match(PAGE, /copyShareLink\(\s*url,[\s\S]{0,200}?\(\) => latestAnswerRef\.current === answerAt/);
  const clears = PAGE.match(/if \(copyTimerRef\.current\) \{ clearTimeout\(copyTimerRef\.current\); copyTimerRef\.current = null; \}/g) || [];
  assert.ok(clears.length >= 2, "sendRequest and loadSharedClip both clear the copy timer");
  assert.doesNotMatch(PAGE, /navigator\.clipboard\.writeText\(url\)\.then/);
});

test("recover.mjs is ASCII", () => {
  const src = readFileSync(new URL("./recover.mjs", import.meta.url), "utf8");
  assert.match(src, /^[\x09\x0a\x20-\x7e]*$/);
});

test("page.tsx: a superseded speech start stops its own mic and leaves a newer stream alone", () => {
  // Both late exits clear the shared ref only while it still holds their own stream.
  const guarded = PAGE.match(/if \(asrStreamRef\.current === stream\) asrStreamRef\.current = null;/g) || [];
  assert.equal(guarded.length, 2);
  assert.match(PAGE, /\} catch \(_\) \{[\s\S]{0,300}?for \(const track of stream\.getTracks\(\)\) track\.stop\(\);\s*if \(asrStreamRef\.current === stream\)/);
  // The late-success exit stops its own handle and tracks before touching the ref.
  assert.match(PAGE, /await handle\.stop\(\)\.catch\(\(\) => \{\}\);\s*for \(const track of stream\.getTracks\(\)\) track\.stop\(\);\s*\/\/ A newer tap may own the ref now/);
});

test("page.tsx: Stop takes its own handle and stream before awaiting, so a new tap keeps its mic", () => {
  assert.match(PAGE, /const handle = asrHandleRef\.current;\s*const stream = asrStreamRef\.current;\s*asrHandleRef\.current = null;\s*asrStreamRef\.current = null;\s*if \(handle\) await handle\.stop\(\)/);
  assert.doesNotMatch(PAGE, /await asrHandleRef\.current\.stop\(\)/);
});
