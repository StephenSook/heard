/**
 * meetingIdOf(clipId) -- return the part of a clip id before the first "-".
 * "C01-23-13-0" -> "C01"; "" -> ""
 */
export function meetingIdOf(clipId) {
  if (!clipId) return "";
  const idx = clipId.indexOf("-");
  return idx === -1 ? clipId : clipId.slice(0, idx);
}

/**
 * yearOf(date) -- return the last four characters if they are four digits, else "".
 * "August 25, 2026" -> "2026"; "" -> ""; "soon" -> ""
 */
export function yearOf(date) {
  if (!date || date.length < 4) return "";
  const last4 = date.slice(-4);
  return /^\d{4}$/.test(last4) ? last4 : "";
}
