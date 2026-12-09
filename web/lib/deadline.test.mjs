import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createServer } from "node:http";

import {
  ASK_DEADLINE_MS,
  CLIP_DEADLINE_MS,
  MEETINGS_DEADLINE_MS,
  deadlineError,
  isDeadline,
  withDeadline,
  fetchWithDeadline,
  fetchJsonWithDeadline,
  retryAction,
  meetingListFrom,
  isAnswer,
} from "./deadline.mjs";

// A fake fetch that records the signal it was given and never settles on its
// own. abortRejects makes it reject on abort, the way the real fetch does.
function hangingFetch({ abortRejects = true } = {}) {
  const calls = [];
  const impl = (url, init) => {
    calls.push({ url, init });
    return new Promise((_resolve, reject) => {
      if (abortRejects && init && init.signal) {
        const onAbort = () => {
          const err = new Error("The operation was aborted.");
          err.name = "AbortError";
          reject(err);
        };
        if (init.signal.aborted) onAbort();
        else init.signal.addEventListener("abort", onAbort);
      }
    });
  };
  return { impl, calls };
}

// Lets pending promise callbacks run.
const flush = () => new Promise((r) => setImmediate(r));

// ---------------------------------------------------------------------------
// Time limits
// ---------------------------------------------------------------------------

test("time limits: 25 s for ask and clip, 15 s for the meeting list", () => {
  assert.equal(ASK_DEADLINE_MS, 25000);
  assert.equal(CLIP_DEADLINE_MS, 25000);
  assert.equal(MEETINGS_DEADLINE_MS, 15000);
});

test("deadlineError is an Error named Deadline", () => {
  const err = deadlineError(10);
  assert.ok(err instanceof Error);
  assert.equal(err.name, "Deadline");
  assert.ok(isDeadline(err));
  assert.ok(!isDeadline(new TypeError("Failed to fetch")));
  assert.ok(!isDeadline(null));
});

// ---------------------------------------------------------------------------
// withDeadline
// ---------------------------------------------------------------------------

test("withDeadline: rejects with Deadline when the promise is too slow", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  let ran = 0;
  const p = withDeadline(new Promise(() => {}), 1000, () => ran++);
  t.mock.timers.tick(999);
  await flush();
  assert.equal(ran, 0);
  t.mock.timers.tick(1);
  await assert.rejects(p, (err) => err.name === "Deadline");
  assert.equal(ran, 1);
});

test("withDeadline: resolves and clears its timer when the promise is in time", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  let ran = 0;
  const value = await withDeadline(Promise.resolve("ok"), 1000, () => ran++);
  assert.equal(value, "ok");
  t.mock.timers.tick(5000);
  await flush();
  assert.equal(ran, 0);
});

test("withDeadline: passes a rejection through unchanged", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  let ran = 0;
  const boom = new TypeError("Failed to fetch");
  await assert.rejects(withDeadline(Promise.reject(boom), 1000, () => ran++), (err) => err === boom);
  t.mock.timers.tick(5000);
  await flush();
  assert.equal(ran, 0);
});

// ---------------------------------------------------------------------------
// fetchWithDeadline (fake fetch)
// ---------------------------------------------------------------------------

test("fetchWithDeadline: success resolves with the response and clears the timer", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  let seen = null;
  const response = { ok: true, status: 200 };
  const impl = (_url, init) => {
    seen = init.signal;
    return Promise.resolve(response);
  };
  const r = await fetchWithDeadline("/api/meetings", {}, 15000, impl);
  assert.equal(r, response);
  t.mock.timers.tick(60000);
  await flush();
  assert.equal(seen.aborted, false, "the request must not be aborted after a success");
});

test("fetchWithDeadline: after ms it aborts the request and rejects with Deadline", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const { impl, calls } = hangingFetch();
  const p = fetchWithDeadline("/api/ask", { method: "POST" }, 25000, impl);
  t.mock.timers.tick(24999);
  await flush();
  assert.equal(calls[0].init.signal.aborted, false);
  t.mock.timers.tick(1);
  await assert.rejects(p, (err) => err.name === "Deadline");
  assert.equal(calls[0].init.signal.aborted, true);
});

test("fetchWithDeadline: rejects with Deadline even if fetch ignores the abort", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const { impl } = hangingFetch({ abortRejects: false });
  const p = fetchWithDeadline("/api/clip/C01-1-2-3", {}, 25000, impl);
  t.mock.timers.tick(25000);
  await assert.rejects(p, (err) => err.name === "Deadline");
});

test("fetchWithDeadline: a network error passes through and the timer is cleared", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  let seen = null;
  const boom = new TypeError("Failed to fetch");
  const impl = (_url, init) => {
    seen = init.signal;
    return Promise.reject(boom);
  };
  await assert.rejects(fetchWithDeadline("/api/ask", {}, 25000, impl), (err) => err === boom);
  t.mock.timers.tick(60000);
  await flush();
  assert.equal(seen.aborted, false);
});

test("fetchWithDeadline: a fetch that throws at once becomes a rejection", async () => {
  const boom = new TypeError("bad url");
  const impl = () => {
    throw boom;
  };
  await assert.rejects(fetchWithDeadline("/api/ask", {}, 25000, impl), (err) => err === boom);
});

test("fetchWithDeadline: passes method, headers and body through to fetch", async () => {
  let seen = null;
  const impl = (url, init) => {
    seen = { url, init };
    return Promise.resolve({ ok: true });
  };
  await fetchWithDeadline(
    "/api/ask",
    { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" },
    25000,
    impl
  );
  assert.equal(seen.url, "/api/ask");
  assert.equal(seen.init.method, "POST");
  assert.deepEqual(seen.init.headers, { "Content-Type": "application/json" });
  assert.equal(seen.init.body, "{}");
  assert.ok(seen.init.signal instanceof AbortSignal);
});

test("fetchWithDeadline: the caller's own abort passes through, not Deadline", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const { impl, calls } = hangingFetch();
  const caller = new AbortController();
  const p = fetchWithDeadline("/api/ask", { signal: caller.signal }, 25000, impl);
  caller.abort();
  await assert.rejects(p, (err) => err.name === "AbortError");
  assert.equal(calls[0].init.signal.aborted, true);
  // The deadline timer was cleared by the abort: nothing fires later.
  t.mock.timers.tick(60000);
  await flush();
});

test("fetchWithDeadline: an already aborted caller signal aborts at once", async () => {
  const { impl, calls } = hangingFetch();
  const caller = new AbortController();
  caller.abort();
  await assert.rejects(
    fetchWithDeadline("/api/ask", { signal: caller.signal }, 25000, impl),
    (err) => err.name === "AbortError"
  );
  assert.equal(calls[0].init.signal.aborted, true);
});

// ---------------------------------------------------------------------------
// fetchJsonWithDeadline: one deadline over the headers AND the body
// ---------------------------------------------------------------------------

// A response whose body never finishes. abortRejects makes json() reject when
// the request's signal aborts, the way a real body stream does.
function stalledBodyFetch({ abortRejects = true } = {}) {
  const calls = [];
  const impl = (url, init) => {
    calls.push({ url, init });
    return Promise.resolve({
      ok: true,
      status: 200,
      json: () =>
        new Promise((_resolve, reject) => {
          if (!abortRejects) return;
          const onAbort = () => {
            const err = new Error("The operation was aborted.");
            err.name = "AbortError";
            reject(err);
          };
          if (init.signal.aborted) onAbort();
          else init.signal.addEventListener("abort", onAbort);
        }),
    });
  };
  return { impl, calls };
}

test("fetchJsonWithDeadline: resolves with the parsed body and clears the timer", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  let seen = null;
  const impl = (_url, init) => {
    seen = init.signal;
    return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({ status: "silent", message: "x" }) });
  };
  const data = await fetchJsonWithDeadline("/api/ask", {}, 25000, impl);
  assert.deepEqual(data, { status: "silent", message: "x" });
  t.mock.timers.tick(60000);
  await flush();
  assert.equal(seen.aborted, false);
});

test("fetchJsonWithDeadline: a body that stalls after the headers gives Deadline", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const { impl, calls } = stalledBodyFetch();
  const p = fetchJsonWithDeadline("/api/ask", { method: "POST" }, 25000, impl);
  await flush();
  t.mock.timers.tick(24999);
  await flush();
  assert.equal(calls[0].init.signal.aborted, false, "still waiting before the limit");
  t.mock.timers.tick(1);
  await assert.rejects(p, (err) => err.name === "Deadline");
  assert.equal(calls[0].init.signal.aborted, true, "the body read is aborted too");
});

test("fetchJsonWithDeadline: Deadline even if the body ignores the abort", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const { impl } = stalledBodyFetch({ abortRejects: false });
  const p = fetchJsonWithDeadline("/api/meetings", {}, 15000, impl);
  await flush();
  t.mock.timers.tick(15000);
  await assert.rejects(p, (err) => err.name === "Deadline");
});

test("fetchJsonWithDeadline: a body that is not JSON passes its error through", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  let seen = null;
  const bad = new SyntaxError("Unexpected token <");
  const impl = (_url, init) => {
    seen = init.signal;
    return Promise.resolve({ ok: false, status: 504, json: () => Promise.reject(bad) });
  };
  await assert.rejects(fetchJsonWithDeadline("/api/clip/C01-1-2-3", {}, 25000, impl), (err) => err === bad);
  t.mock.timers.tick(60000);
  await flush();
  assert.equal(seen.aborted, false);
});

// ---------------------------------------------------------------------------
// fetchWithDeadline (real fetch, local server)
// ---------------------------------------------------------------------------

function startServer(handler) {
  return new Promise((resolve) => {
    const server = createServer(handler);
    server.listen(0, "127.0.0.1", () => {
      const { port } = server.address();
      resolve({ server, base: "http://127.0.0.1:" + port });
    });
  });
}

function stopServer(server) {
  server.closeAllConnections();
  return new Promise((resolve) => server.close(() => resolve()));
}

test("fetchWithDeadline + real fetch: a server that never answers gives Deadline", async () => {
  const { server, base } = await startServer(() => {
    // never answer
  });
  try {
    const started = Date.now();
    await assert.rejects(fetchWithDeadline(base + "/api/ask", {}, 150), (err) => err.name === "Deadline");
    const took = Date.now() - started;
    assert.ok(took >= 140 && took < 2000, "took " + took + " ms");
  } finally {
    await stopServer(server);
  }
});

test("real fetch: headers then a stalled body gives Deadline from fetchJsonWithDeadline", async () => {
  const { server, base } = await startServer((_req, res) => {
    res.writeHead(200, { "Content-Type": "application/json" });
    res.write('{"status": "pla'); // headers and part of the body, then nothing
  });
  try {
    // Headers alone arrive in time, so the old header-only limit resolves...
    const r = await fetchWithDeadline(base + "/api/ask", {}, 1000);
    assert.equal(r.status, 200);
    // ...but reading the body under one limit gives Deadline.
    const started = Date.now();
    await assert.rejects(fetchJsonWithDeadline(base + "/api/ask", {}, 150), (err) => err.name === "Deadline");
    const took = Date.now() - started;
    assert.ok(took >= 140 && took < 2000, "took " + took + " ms");
  } finally {
    await stopServer(server);
  }
});

test("real fetch: fetchJsonWithDeadline reads a quick JSON body", async () => {
  const { server, base } = await startServer((_req, res) => {
    res.setHeader("Content-Type", "application/json");
    res.end(JSON.stringify({ meetings: [{ meeting_id: "C01" }] }));
  });
  try {
    assert.deepEqual(await fetchJsonWithDeadline(base + "/api/meetings", {}, 2000), {
      meetings: [{ meeting_id: "C01" }],
    });
  } finally {
    await stopServer(server);
  }
});

test("fetchWithDeadline + real fetch: a quick server answers normally", async () => {
  const { server, base } = await startServer((_req, res) => {
    res.setHeader("Content-Type", "application/json");
    res.end(JSON.stringify({ meetings: [] }));
  });
  try {
    const r = await fetchWithDeadline(base + "/api/meetings", {}, 2000);
    assert.equal(r.status, 200);
    assert.deepEqual(await r.json(), { meetings: [] });
  } finally {
    await stopServer(server);
  }
});

// ---------------------------------------------------------------------------
// retryAction
// ---------------------------------------------------------------------------

test("retryAction: a shared clip link reloads the clip", () => {
  assert.deepEqual(retryAction({ kind: "clip", id: "C26-1-2-3" }), { kind: "clip", id: "C26-1-2-3" });
});

test("retryAction: a bad clip id retries nothing", () => {
  assert.equal(retryAction({ kind: "clip", id: "not-a-clip" }), null);
});

test("retryAction: a question is sent again, with not_now false and no ack_label", () => {
  const plan = retryAction({
    kind: "ask",
    request: { question: "Does it hurt?", meeting_id: "C26", not_now: true, ack_label: "DOSE_OR_MED_CHANGE" },
  });
  assert.deepEqual(plan, {
    kind: "ask",
    request: { question: "Does it hurt?", meeting_id: "C26", not_now: false },
  });
});

test("retryAction: a plain question is sent again unchanged", () => {
  const request = { question: "How do you sleep?", meeting_id: null, not_now: false };
  assert.deepEqual(retryAction({ kind: "ask", request }), { kind: "ask", request });
});

test("retryAction: nothing to retry gives null", () => {
  assert.equal(retryAction(null), null);
  assert.equal(retryAction({}), null);
  assert.equal(retryAction({ kind: "ask" }), null);
  assert.equal(retryAction({ kind: "other", id: "C26-1-2-3" }), null);
});

// ---------------------------------------------------------------------------
// meetingListFrom
// ---------------------------------------------------------------------------

const M1 = { meeting_id: "C01", condition: "Fibromyalgia", date: "2014-03-26" };
const M2 = { meeting_id: "C02", condition: "Lupus", date: "2017-09-25" };

test("meetingListFrom: a normal reply gives the meetings and the archive", () => {
  const archive = { meetings: 2, hours: 9, passages: 10 };
  assert.deepEqual(meetingListFrom({ meetings: [M1, M2], archive }), { meetings: [M1, M2], archive });
});

test("meetingListFrom: an empty list counts as a failed load", () => {
  assert.equal(meetingListFrom({ meetings: [], archive: null }), null);
});

test("meetingListFrom: a reply without a list counts as a failed load", () => {
  assert.equal(meetingListFrom(null), null);
  assert.equal(meetingListFrom("oops"), null);
  assert.equal(meetingListFrom({ detail: "error" }), null);
  assert.equal(meetingListFrom({ meetings: "C01" }), null);
});

test("meetingListFrom: entries the deck cannot draw are dropped", () => {
  const out = meetingListFrom({ meetings: [M1, null, { meeting_id: "C09" }, M2] });
  assert.deepEqual(out, { meetings: [M1, M2], archive: null });
  assert.equal(meetingListFrom({ meetings: [{ meeting_id: 3 }] }), null);
});

// ---------------------------------------------------------------------------
// isAnswer
// ---------------------------------------------------------------------------

const CLIP = {
  id: "C26-1-2-3",
  video_id: "abc",
  start_second: 1,
  end_second: 9,
  words: ["Hello"],
  word_times: [1],
  interpolated: false,
};

const PLAY_REPLY = {
  status: "play",
  clip: CLIP,
  label: "One person's experience. Meeting, 2020-01-01, transcript page 1, line 2",
  source_url: "https://www.fda.gov/media/1/download",
  notice: null,
};

test("isAnswer: every reply the page draws is accepted", () => {
  assert.ok(isAnswer({ status: "invalid" }));
  assert.ok(isAnswer({ status: "invalid", reason: "too_long" }));
  assert.ok(isAnswer({ status: "silent", message: "No one spoke to that." }));
  assert.ok(isAnswer({ status: "silent", message: "No one spoke to that.", notice: { lines: ["Call: 988"], links: [] } }));
  assert.ok(isAnswer({ status: "resting", message: "Busy.", notice: null }));
  assert.ok(isAnswer({ status: "card", card: { label: "SELF_HARM", play: false, lines: ["Call: 988"], links: [] } }));
  assert.ok(isAnswer(PLAY_REPLY));
  assert.ok(isAnswer({ ...PLAY_REPLY, clip: { ...CLIP, word_times: [1, null] , words: ["a", "b"] } }));
});

test("isAnswer: every real safety card passes, and the offline card", async () => {
  const rules = JSON.parse(readFileSync(new URL("../../data/safety_rules.json", import.meta.url), "utf8"));
  const labels = Object.keys(rules.cards);
  assert.ok(labels.length >= 5, "walked the real cards");
  for (const label of labels) {
    const card = { label, play: false, lines: rules.cards[label].lines, links: rules.cards[label].links };
    assert.ok(isAnswer({ status: "card", card }), label);
  }
  const { UNAVAILABLE_CARD } = await import("./offline_card.mjs");
  assert.ok(isAnswer({ status: "card", card: UNAVAILABLE_CARD }));
});

test("isAnswer: unknown or broken replies are refused", () => {
  assert.ok(!isAnswer(null));
  assert.ok(!isAnswer({}));
  assert.ok(!isAnswer({ status: "not_found" }));
  assert.ok(!isAnswer({ detail: "Internal Server Error" }));
  assert.ok(!isAnswer({ status: "card" }));
  assert.ok(!isAnswer({ status: "card", card: { label: "SELF_HARM" } }));
  assert.ok(!isAnswer({ status: "play" }));
  assert.ok(!isAnswer({ status: "play", clip: { ...CLIP, words: undefined } }));
});

test("isAnswer: a card with no lines is refused (it would show only the button)", () => {
  assert.ok(!isAnswer({ status: "card", card: { label: "SELF_HARM", play: false, lines: [], links: [] } }));
});

test("isAnswer: a card with a line that is not text is refused (it would crash the page)", () => {
  assert.ok(!isAnswer({ status: "card", card: { label: "SELF_HARM", play: false, lines: ["Call: 988", 988], links: [] } }));
  assert.ok(!isAnswer({ status: "card", card: { label: "SELF_HARM", play: false, lines: ["Call: 988", ""], links: [] } }));
  assert.ok(!isAnswer({ status: "card", card: { label: "SELF_HARM", play: false, lines: ["Chat"], links: [5] } }));
});

test("isAnswer: a card with an unknown label is refused", () => {
  assert.ok(!isAnswer({ status: "card", card: { label: "SOMETHING_ELSE", play: false, lines: ["Call: 988"], links: [] } }));
  assert.ok(!isAnswer({ status: "card", card: { play: false, lines: ["Call: 988"], links: [] } }));
});

test("isAnswer: a clip missing what the page draws is refused", () => {
  const broken = [
    { ...CLIP, id: 7 },
    { ...CLIP, video_id: null },
    { ...CLIP, start_second: "1" },
    { ...CLIP, end_second: undefined },
    { ...CLIP, words: ["ok", 3] },
    { ...CLIP, word_times: [1, "2"] },
    { ...CLIP, word_times: undefined },
  ];
  for (const clip of broken) assert.ok(!isAnswer({ ...PLAY_REPLY, clip }), JSON.stringify(clip));
  assert.ok(!isAnswer({ ...PLAY_REPLY, label: 5 }));
  assert.ok(!isAnswer({ ...PLAY_REPLY, source_url: undefined }));
});

test("isAnswer: a notice or message the page cannot draw is refused", () => {
  assert.ok(!isAnswer({ ...PLAY_REPLY, notice: { lines: [988], links: [] } }));
  assert.ok(!isAnswer({ ...PLAY_REPLY, notice: { lines: ["Call: 988"] } }));
  assert.ok(!isAnswer({ status: "silent", message: { text: "x" } }));
  assert.ok(!isAnswer({ status: "resting", message: "Busy.", notice: "x" }));
});

// ---------------------------------------------------------------------------
// The page reads all three calls with fetchJsonWithDeadline, so one limit
// covers the headers and the body
// ---------------------------------------------------------------------------

const PAGE = readFileSync(new URL("../app/page.tsx", import.meta.url), "utf8");

test("page.tsx imports fetchJsonWithDeadline and the time limits", () => {
  for (const name of ["fetchJsonWithDeadline", "ASK_DEADLINE_MS", "CLIP_DEADLINE_MS", "MEETINGS_DEADLINE_MS"]) {
    assert.match(PAGE, new RegExp("import \\{[^}]*\\b" + name + "\\b[^}]*\\} from \"\\.\\./lib/deadline\\.mjs\""), name);
  }
});

test("page.tsx asks /api/ask with the 25 s limit over the whole reply", () => {
  assert.match(PAGE, /fetchJsonWithDeadline\(\s*"\/api\/ask",\s*\{[\s\S]*?\},\s*ASK_DEADLINE_MS\s*\)/);
});

test("page.tsx loads a shared clip with the 25 s limit over the whole reply", () => {
  assert.match(PAGE, /fetchJsonWithDeadline\(\s*"\/api\/clip\/" \+ encodeURIComponent\(\w+\),\s*\{\},\s*CLIP_DEADLINE_MS\s*\)/);
});

test("page.tsx loads the meeting list with the 15 s limit over the whole reply", () => {
  assert.match(PAGE, /fetchJsonWithDeadline\(\s*"\/api\/meetings",\s*\{\},\s*MEETINGS_DEADLINE_MS\s*\)/);
});

test("page.tsx has no fetch, and no body read, outside the time limit", () => {
  assert.doesNotMatch(PAGE, /(?<![\w.$])fetch\(/);
  assert.doesNotMatch(PAGE, /\bfetchWithDeadline\(/, "a header-only limit leaves the body unbounded");
  assert.doesNotMatch(PAGE, /\.json\(\)/);
});

test("the outage card's Try again uses retryAction", () => {
  assert.match(PAGE, /retryAction\(retryRef\.current\)/);
});

test("deadline.mjs is ASCII", () => {
  const src = readFileSync(new URL("./deadline.mjs", import.meta.url), "utf8");
  assert.match(src, /^[\x09\x0a\x20-\x7e]*$/);
});
