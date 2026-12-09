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
 * A loader for a script that announces itself through a global callback
 * (the YouTube IFrame API calls window.onYouTubeIframeAPIReady).
 *
 * inject(fail) adds the script tag and must call fail(err) if the tag fails
 * to load. Call ready() from the global callback.
 *
 * load() resolves once the script is ready. If the script fails, every
 * waiting load() rejects and the loader goes back to idle, so the next
 * load() (the next answer) adds the script again instead of waiting forever.
 * @param {(fail: (err?: unknown) => void) => void} inject
 */
export function makeScriptLoader(inject) {
  /** @type {"idle" | "loading" | "ready"} */
  let state = "idle";
  let attempt = 0;
  /** @type {{ resolve: () => void, reject: (err: Error) => void }[]} */
  let waiters = [];

  function ready() {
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
      const fail = (err) => {
        // Only the attempt still in progress may fail the waiters.
        if (mine !== attempt || state !== "loading") return;
        state = "idle";
        const e = err instanceof Error ? err : new Error("The script did not load.");
        for (const w of waiters.splice(0)) w.reject(e);
      };
      try {
        inject(fail);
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
