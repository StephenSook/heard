import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { ASR_LOAD_LIMIT_MS, ASR_SLOW_NOTE, askDisabled, makeScriptLoader } from "./recover.mjs";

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
// The page uses these
// ---------------------------------------------------------------------------

const PAGE = readFileSync(new URL("../app/page.tsx", import.meta.url), "utf8");

test("page.tsx: the Ask button and Enter both respect askDisabled", () => {
  assert.match(PAGE, /<button type="submit" disabled=\{askDisabled\(\{ waiting, listening \}\)\}/);
  assert.match(PAGE, /if \(askDisabled\(\{ waiting, listening \}\)\) return;\s*sendRequest\(/);
});

test("page.tsx: the speech model wait is limited and ends in the text box", () => {
  assert.match(PAGE, /await withDeadline\(prepareAsr\(\), ASR_LOAD_LIMIT_MS\)/);
  assert.match(PAGE, /setAsrNote\(ASR_SLOW_NOTE\);\s*questionInputRef\.current\?\.focus\(\);/);
});

test("page.tsx: the YouTube script uses the resettable loader", () => {
  assert.match(PAGE, /const ytLoader = makeScriptLoader\(/);
  assert.match(PAGE, /script\.onerror = \(\) => \{/);
  assert.doesNotMatch(PAGE, /ytApiLoaded/);
});

test("page.tsx: a failed YouTube script shows the player fallback", () => {
  assert.match(PAGE, /\}\)\.catch\(\(\) => \{[^}]*if \(cancelled\) return;\s*clearTimeout\(readyTimer\);\s*fireFail\(\);/);
});

test("page.tsx: warming up the YouTube script never leaves a rejection unhandled", () => {
  assert.doesNotMatch(PAGE, /^\s*loadYTApi\(\);\s*$/m);
});

test("recover.mjs is ASCII", () => {
  const src = readFileSync(new URL("./recover.mjs", import.meta.url), "utf8");
  assert.match(src, /^[\x09\x0a\x20-\x7e]*$/);
});
