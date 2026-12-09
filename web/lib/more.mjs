/**
 * Helpers for the "Hear more patients" chorus feature.
 */

/**
 * Returns "Patient N of total" label for a clip at the given index.
 * @param {number} index  0-based position in the clips array
 * @param {number} total  total number of clips
 * @returns {string}
 */
export function nextLabel(index, total) {
  return "Patient " + (index + 1) + " of " + total;
}

/**
 * Returns the meeting identifier portion of a clip id.
 * A clip id is formatted as "<meeting_id>-<rest>"; this returns the part
 * before the first hyphen.
 * @param {string} clipId
 * @returns {string}
 */
export function meetingOf(clipId) {
  return clipId.split("-")[0];
}
