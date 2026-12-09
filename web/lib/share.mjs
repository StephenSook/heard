/**
 * Returns the shareable URL for a clip.
 * @param {string} clipId
 * @param {string} origin  e.g. "https://heard.example.com"
 * @returns {string}
 */
export function shareUrl(clipId, origin) {
  return origin + "/m/" + encodeURIComponent(clipId);
}

/** True only for ids matching the pattern C<2 digits>(-<digits>){3} */
export function isClipId(s) {
  return /^C\d{2}(-\d+){3}$/.test(s);
}
