// web/lib/deadline.mjs -- time limits for Heard's API calls, and what the page
// redoes when one of them fails. Plain ES module, no imports from the page.
// ASCII only: no em dashes, no curly quotes, no ellipsis character.

import { isClipId } from "./share.mjs";

// How long the page waits for each call before it gives up and shows
// the error state with a working "Try again".
export const ASK_DEADLINE_MS = 25000;
export const CLIP_DEADLINE_MS = 25000;
export const MEETINGS_DEADLINE_MS = 15000;

/** The error a deadline rejects with. Its name is "Deadline". */
export function deadlineError(ms) {
  const err = new Error("No answer within " + ms + " ms");
  err.name = "Deadline";
  return err;
}

export function isDeadline(err) {
  return Boolean(err) && err.name === "Deadline";
}

/**
 * Settles the way `promise` settles, or rejects with deadlineError(ms) when
 * `promise` has not settled after ms. The timer is cleared as soon as `promise`
 * settles. onDeadline runs once, when the time runs out.
 * @template T
 * @param {Promise<T>} promise
 * @param {number} ms
 * @param {() => void} [onDeadline]
 * @returns {Promise<T>}
 */
export function withDeadline(promise, ms, onDeadline) {
  return new Promise((resolve, reject) => {
    let done = false;
    const timer = setTimeout(() => {
      if (done) return;
      done = true;
      if (onDeadline) {
        try {
          onDeadline();
        } catch (_) {
          // the deadline error below is the one that matters
        }
      }
      reject(deadlineError(ms));
    }, ms);
    Promise.resolve(promise).then(
      (value) => {
        if (done) return;
        done = true;
        clearTimeout(timer);
        resolve(value);
      },
      (err) => {
        if (done) return;
        done = true;
        clearTimeout(timer);
        reject(err);
      }
    );
  });
}

// Runs fetch, then read(response) when given, all under one time limit and one
// abort signal. The signal stays live while the body is read, so a body that
// stalls after the headers is aborted too.
function fetchUnderDeadline(url, init, ms, fetchImpl, read) {
  const doFetch = fetchImpl || globalThis.fetch;
  const opts = init || {};
  const controller = new AbortController();
  const outer = opts.signal || null;
  const passAbort = () => controller.abort(outer.reason);
  if (outer) {
    if (outer.aborted) passAbort();
    else outer.addEventListener("abort", passAbort, { once: true });
  }
  let request;
  try {
    request = doFetch(url, { ...opts, signal: controller.signal });
    if (read) request = request.then(read);
  } catch (err) {
    request = Promise.reject(err);
  }
  const settled = withDeadline(request, ms, () => controller.abort(deadlineError(ms)));
  if (outer) {
    const stopListening = () => outer.removeEventListener("abort", passAbort);
    settled.then(stopListening, stopListening);
  }
  return settled;
}

/**
 * fetch() with a time limit on the headers. After ms the request is aborted
 * and the promise rejects with an Error named "Deadline". On success the
 * timer is cleared, so the body read that follows has no limit: use
 * fetchJsonWithDeadline when the body matters.
 * A caller's own init.signal still works: aborting it aborts the request, and
 * the promise rejects with that abort, not with "Deadline".
 * fetchImpl is for tests; the page always uses the browser's fetch.
 * @param {string} url
 * @param {RequestInit} [init]
 * @param {number} ms
 * @param {typeof fetch} [fetchImpl]
 * @returns {Promise<Response>}
 */
export function fetchWithDeadline(url, init, ms, fetchImpl) {
  return fetchUnderDeadline(url, init, ms, fetchImpl, null);
}

/**
 * fetch() plus response.json() under ONE time limit: it resolves only once
 * the body is read and parsed. A body that stalls after the headers is
 * aborted at ms and the promise rejects with an Error named "Deadline".
 * A body that is not JSON rejects with the parse error. The timer is cleared
 * when the parse settles. The page reads all three API calls this way.
 * @param {string} url
 * @param {RequestInit} [init]
 * @param {number} ms
 * @param {typeof fetch} [fetchImpl]
 * @returns {Promise<any>}
 */
export function fetchJsonWithDeadline(url, init, ms, fetchImpl) {
  return fetchUnderDeadline(url, init, ms, fetchImpl, (r) => r.json());
}

/**
 * What "Try again" under the outage card redoes.
 * - { kind: "clip", id }: the page was opened from a shared /m/ link; load
 *   that clip again.
 * - { kind: "ask", request }: send the same question again. It goes with
 *   not_now false and no ack_label, so any safety card shows again first.
 * Returns null when there is nothing to retry.
 * @param {any} target
 * @returns {{ kind: "clip", id: string } | { kind: "ask", request: { question: string, meeting_id: string | null, not_now: boolean } } | null}
 */
export function retryAction(target) {
  if (!target || typeof target !== "object") return null;
  if (target.kind === "clip") {
    return isClipId(target.id) ? { kind: "clip", id: target.id } : null;
  }
  if (target.kind === "ask" && target.request && typeof target.request.question === "string") {
    const { ack_label: _dropped, ...rest } = target.request;
    return { kind: "ask", request: { ...rest, not_now: false } };
  }
  return null;
}

/**
 * The meeting list from an /api/meetings reply, or null when it did not load.
 * Heard always has meetings, so an empty list counts as a failed load.
 * Entries without the fields the deck draws are dropped.
 * @param {any} data
 * @returns {{ meetings: any[], archive: any } | null}
 */
export function meetingListFrom(data) {
  if (!data || typeof data !== "object" || !Array.isArray(data.meetings)) return null;
  const meetings = data.meetings.filter(
    (m) =>
      m &&
      typeof m === "object" &&
      typeof m.meeting_id === "string" &&
      typeof m.condition === "string" &&
      typeof m.date === "string"
  );
  if (meetings.length === 0) return null;
  const archive = data.archive && typeof data.archive === "object" ? data.archive : null;
  return { meetings, archive };
}

const ANSWER_STATUSES = new Set(["invalid", "silent", "resting", "card", "play"]);

/**
 * True when an /api/ask or /api/clip reply is one the page knows how to draw.
 * Anything else (an unknown status, a card without lines, a clip without
 * words) is treated like a failed call, so the page never shows a blank
 * answer or crashes on a missing field.
 */
export function isAnswer(data) {
  if (!data || typeof data !== "object" || !ANSWER_STATUSES.has(data.status)) return false;
  if (data.status === "card") {
    const card = data.card;
    return Boolean(card) && Array.isArray(card.lines) && Array.isArray(card.links);
  }
  if (data.status === "play") {
    const clip = data.clip;
    return (
      Boolean(clip) &&
      typeof clip.id === "string" &&
      typeof clip.video_id === "string" &&
      Array.isArray(clip.words) &&
      Array.isArray(clip.word_times)
    );
  }
  return true;
}
