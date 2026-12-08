// prefill.mjs -- parse URL search params to prefill the Home form.
// Never submits the form; the person still presses Ask.

const Q_MAX = 500;

/**
 * @param {string} search  - location.search string (e.g. "?q=...&m=C26")
 * @param {string[]} meetingIds - array of known meeting ids
 * @returns {{ question: string, meetingId: string | null }}
 */
export function prefillFrom(search, meetingIds) {
  const params = new URLSearchParams(search);

  const raw = params.get("q") ?? "";
  const question = raw.trim().slice(0, Q_MAX);

  const m = params.get("m");
  const meetingId = m !== null && meetingIds.includes(m) ? m : null;

  return { question, meetingId };
}
