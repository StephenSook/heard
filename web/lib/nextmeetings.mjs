// web/lib/nextmeetings.mjs -- the "try another meeting" buttons after a silence.
// The API's silent reply may carry next_meetings: up to two
// { meeting_id, condition, date }, closest first. Plain ES module.
// ASCII only: no em dashes, no curly quotes, no ellipsis character.

export const MAX_NEXT_MEETINGS = 2;

const MEETING_ID_RE = /^C\d+$/;

function text(value) {
  return typeof value === "string" ? value.trim() : "";
}

/**
 * One button per usable next meeting: { meeting_id, label }, closest first.
 * Entries the page cannot draw, the meeting just searched (searchedId) and
 * repeats are skipped, so a malformed list gives fewer buttons, never an error.
 * @param {unknown} nextMeetings
 * @param {string | null} searchedId
 * @returns {{ meeting_id: string, label: string }[]}
 */
export function nextMeetingButtons(nextMeetings, searchedId) {
  if (!Array.isArray(nextMeetings)) return [];
  const out = [];
  for (const m of nextMeetings) {
    if (!m || typeof m !== "object") continue;
    const id = m.meeting_id;
    const condition = text(m.condition);
    const date = text(m.date);
    if (typeof id !== "string" || !MEETING_ID_RE.test(id) || !condition || !date) continue;
    if (id === searchedId || out.some((b) => b.meeting_id === id)) continue;
    out.push({ meeting_id: id, label: "Try " + condition + ", " + date });
    if (out.length === MAX_NEXT_MEETINGS) break;
  }
  return out;
}

/**
 * The request a next-meeting button sends: the same question, pinned to that
 * meeting, with not_now false and no ack_label, so any safety card shows first.
 * @param {string} question
 * @param {string} meetingId
 */
export function nextMeetingRequest(question, meetingId) {
  return { question, meeting_id: meetingId, not_now: false };
}

/**
 * True when "Search all meetings instead" can lead somewhere new. Searching
 * all meetings goes to the closest one, which is the pinned meeting again or
 * the first next meeting, so it is shown only when there are no buttons.
 * @param {string | null} lastMeetingId the meeting the silent question was pinned to
 * @param {unknown[]} buttons
 */
export function searchAllShown(lastMeetingId, buttons) {
  return lastMeetingId != null && buttons.length === 0;
}
