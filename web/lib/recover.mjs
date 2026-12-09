// web/lib/recover.mjs -- how the page gets unstuck when Ask out loud or the
// YouTube player script does not load. Plain ES module.
// ASCII only: no em dashes, no curly quotes, no ellipsis character.

// How long Ask out loud waits for the speech engine and model to load.
export const ASR_LOAD_LIMIT_MS = 90000;

// Shown when that wait runs out. Focus then moves to the text box.
export const ASR_SLOW_NOTE = "Ask out loud could not load here. Type your question instead.";

/**
 * The Ask button is off while a question is being searched, and while
 * dictation is still listening: it would send half-heard words while the
 * box keeps changing. Pressing Stop turns listening off, so Ask comes back.
 * @param {{ waiting: boolean, listening: boolean }} s
 * @returns {boolean}
 */
export function askDisabled({ waiting, listening }) {
  return Boolean(waiting) || Boolean(listening);
}

/**
 * Wraps a wait so the page can stop waiting without stopping the work.
 * cancel() rejects `promise` with an Error named "Cancelled"; the wrapped
 * work keeps running (a later tap can reuse the same speech-model load).
 * Used so that a typed question cancels an Ask out loud attempt: its 90 s
 * timer is cleared and it can no longer move focus or start dictation.
 * @template T
 * @param {Promise<T>} work
 * @returns {{ promise: Promise<T>, cancel: () => void }}
 */
export function cancellable(work) {
  let cancel = () => {};
  const stop = new Promise((_resolve, reject) => {
    cancel = () => {
      const err = new Error("Cancelled");
      err.name = "Cancelled";
      reject(err);
    };
  });
  return { promise: Promise.race([work, stop]), cancel };
}

export function isCancelled(err) {
  return Boolean(err) && err.name === "Cancelled";
}

/**
 * The full-screen startup overlay (Loader) is drawn only while the page is
 * starting up AND no answer exists yet. A shared clip can arrive before the
 * meeting list; the overlay must then go at once, because nothing may be
 * drawn over the YouTube player (and a safety card must be seen).
 * @param {{ loaderGone: boolean, result: unknown }} s
 * @returns {boolean}
 */
export function startupOverlayShown({ loaderGone, result }) {
  return !loaderGone && (result === null || result === undefined);
}

/**
 * "Copy link to this clip". writeText(url) copies; isCurrent() says whether
 * the clip the copy was for is still the one on screen. A late answer for an
 * older clip does nothing: no "Link copied" (and no reset timer) and no
 * fallback box with the old clip's link under a newer clip. A missing
 * clipboard (writeText throws) shows the fallback box, like a refusal.
 * @param {string} url
 * @param {(url: string) => Promise<unknown>} writeText
 * @param {() => boolean} isCurrent
 * @param {{ copied: () => void, fallback: (url: string) => void }} on
 * @returns {Promise<void>}
 */
export function copyShareLink(url, writeText, isCurrent, on) {
  return Promise.resolve()
    .then(() => writeText(url))
    .then(
      () => {
        if (isCurrent()) on.copied();
      },
      () => {
        if (isCurrent()) on.fallback(url);
      }
    );
}

// How long one attempt at the YouTube IFrame API may take before the loader
// gives up on it (the same as the player's own 10 s fallback timer).
export const YT_SCRIPT_LIMIT_MS = 10000;

/**
 * The YouTube IFrame API URL for one attempt. A retry gets a URL of its own:
 * after an attempt hangs, the browser can join a new tag with the same URL
 * to the request still pending, so the retry would hang with it.
 * @param {number} attempt  1 for the first attempt
 * @returns {string}
 */
export function ytScriptUrl(attempt) {
  const base = "https://www.youtube.com/iframe_api";
  return attempt > 1 ? base + "?attempt=" + attempt : base;
}

/**
 * True only when the YouTube IFrame API can make a player. A late
 * onYouTubeIframeAPIReady with no YT.Player does not count.
 * @param {any} win  the window
 * @returns {boolean}
 */
export function ytApiReady(win) {
  return Boolean(win && win.YT) && typeof win.YT.Player === "function";
}

/**
 * Undo a half-finished YouTube bootstrap after a failed or timed-out attempt.
 * iframe_api sets YT.loading = 1, inserts #www-widgetapi-script and never
 * clears YT.loading; the widget script defines YT.Player and calls
 * onYouTubeIframeAPIReady. If that widget script hung or failed, a retried
 * iframe_api would see YT.loading and insert nothing. So when YT exists but
 * is not loaded: remove the widget tag and set YT.loading = 0, and the next
 * iframe_api run inserts a fresh widget script. YT itself is kept: a global
 * `var YT` cannot be deleted. A loaded API is left alone.
 * @param {any} win  the window
 * @param {{ getElementById(id: string): { remove(): void } | null }} doc
 */
export function resetYtBootstrap(win, doc) {
  const yt = win && win.YT;
  if (!yt || typeof yt !== "object" || yt.loaded === 1) return;
  const tag = doc.getElementById("www-widgetapi-script");
  if (tag) tag.remove();
  yt.loading = 0;
}

/**
 * A loader for a script that announces itself through a global callback
 * (the YouTube IFrame API calls window.onYouTubeIframeAPIReady).
 *
 * inject(fail, attempt) adds the script tag and must call fail(err) if the
 * tag fails to load; attempt counts from 1. It may return a cleanup function
 * (remove the tag); the loader calls it when the attempt fails. Call ready()
 * from the global callback.
 *
 * load() resolves once the script is ready. If the attempt fails, or with
 * options.timeoutMs has neither loaded nor failed after that long, every
 * waiting load() rejects, the tag is cleaned up and the loader goes back to
 * idle, so the next load() (the next answer) adds a fresh script instead of
 * waiting forever. A late ready() still counts.
 * @param {(fail: (err?: unknown) => void, attempt: number) => (void | (() => void))} inject
 * @param {{ timeoutMs?: number }} [options]
 */
export function makeScriptLoader(inject, options) {
  const timeoutMs = options && options.timeoutMs;
  /** @type {"idle" | "loading" | "ready"} */
  let state = "idle";
  let attempt = 0;
  /** @type {ReturnType<typeof setTimeout> | null} */
  let timer = null;
  /** @type {{ resolve: () => void, reject: (err: Error) => void }[]} */
  let waiters = [];

  function clearAttemptTimer() {
    if (timer !== null) {
      clearTimeout(timer);
      timer = null;
    }
  }

  function ready() {
    clearAttemptTimer();
    state = "ready";
    for (const w of waiters.splice(0)) w.resolve();
  }

  /** @returns {Promise<void>} */
  function load() {
    if (state === "ready") return Promise.resolve();
    const p = new Promise((resolve, reject) => {
      waiters.push({ resolve, reject });
    });
    if (state === "idle") {
      state = "loading";
      const mine = ++attempt;
      let cleanup = null;
      let failed = false;
      const fail = (err) => {
        // Only the attempt still in progress may fail the waiters.
        if (mine !== attempt || state !== "loading") return;
        failed = true;
        clearAttemptTimer();
        state = "idle";
        if (cleanup) {
          try {
            cleanup();
          } catch (_) {
            // the waiters still get the failure below
          }
        }
        const e = err instanceof Error ? err : new Error("The script did not load.");
        for (const w of waiters.splice(0)) w.reject(e);
      };
      if (timeoutMs) {
        timer = setTimeout(() => fail(new Error("The script did not load in time.")), timeoutMs);
      }
      try {
        const c = inject(fail, mine);
        if (typeof c === "function") {
          if (failed) c();
          else cleanup = c;
        }
      } catch (err) {
        fail(err);
      }
    }
    return p;
  }

  return {
    load,
    ready,
    /** @returns {"idle" | "loading" | "ready"} */
    state: () => state,
  };
}
