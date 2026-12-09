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

// The cards the page knows: the four safety cards in data/safety_rules.json
// and the outage card.
export const CARD_LABELS = Object.freeze([
  "SELF_HARM",
  "MEDICAL_EMERGENCY",
  "DOSE_OR_MED_CHANGE",
  "IDENTITY",
  "UNAVAILABLE",
]);

function isTextList(list) {
  return Array.isArray(list) && list.every((x) => typeof x === "string");
}

// A notice (help lines above an answer) is optional; when present the page
// draws every line and link.
function noticeOk(notice) {
  if (notice === undefined || notice === null) return true;
  return typeof notice === "object" && isTextList(notice.lines) && isTextList(notice.links);
}

function cardOk(card) {
  return (
    Boolean(card) &&
    typeof card === "object" &&
    CARD_LABELS.includes(card.label) &&
    isTextList(card.lines) &&
    card.lines.length > 0 &&
    card.lines.every((line) => line.trim().length > 0) &&
    isTextList(card.links)
  );
}

function clipOk(clip) {
  return (
    Boolean(clip) &&
    typeof clip === "object" &&
    typeof clip.id === "string" &&
    typeof clip.video_id === "string" &&
    typeof clip.start_second === "number" &&
    typeof clip.end_second === "number" &&
    isTextList(clip.words) &&
    Array.isArray(clip.word_times) &&
    clip.word_times.every((t) => t === null || typeof t === "number")
  );
}

/**
 * True when an /api/ask or /api/clip reply is one the page knows how to draw.
 * Anything else is treated like a failed call and gets the outage card
 * (911 and 988), so the page never shows a blank answer, a safety card with
 * no lines, or crashes on a field it cannot draw:
 * - card: a known label, at least one non-empty text line, text links;
 * - play: the clip fields the page draws, a text label and source link;
 * - silent and resting: a text message;
 * - any notice: text lines and links.
 */
export function isAnswer(data) {
  if (!data || typeof data !== "object" || !ANSWER_STATUSES.has(data.status)) return false;
  if (data.status === "card") return cardOk(data.card);
  if (data.status === "play") {
    return (
      clipOk(data.clip) &&
      typeof data.label === "string" &&
      typeof data.source_url === "string" &&
      noticeOk(data.notice)
    );
  }
  if (data.status === "silent" || data.status === "resting") {
    return typeof data.message === "string" && noticeOk(data.notice);
  }
  return true;
}
