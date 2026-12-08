/**
 * formatTimecode(seconds) -- format a duration as HH:MM:SS.
 * Returns "--:--:--" for null, undefined, NaN, Infinity, or negative values.
 */
export function formatTimecode(seconds) {
  if (seconds == null || !isFinite(seconds) || seconds < 0) {
    return "--:--:--";
  }
  const total = Math.floor(seconds);
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  const pad = (n) => String(n).padStart(2, "0");
  return pad(h) + ":" + pad(m) + ":" + pad(s);
}
