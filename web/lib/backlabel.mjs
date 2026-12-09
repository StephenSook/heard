/**
 * formatLength(seconds) -- human-readable video length.
 * Under an hour: "52 min". An hour or more: "5 h 14 min".
 * null or 0 returns "".
 */
export function formatLength(seconds) {
  if (!seconds) return "";
  const total = Math.floor(seconds);
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  if (h === 0) return m + " min";
  return h + " h " + m + " min";
}

/**
 * reportLink(meeting) -- link data for the FDA report, or null.
 * Returns null when meeting.report_url is falsy.
 * Otherwise returns {href, text} where text includes " (Internet Archive copy)"
 * when meeting.report_source is "archive".
 */
export function reportLink(meeting) {
  if (!meeting || !meeting.report_url) return null;
  const base = "FDA Voice of the Patient report";
  const text = meeting.report_source === "archive"
    ? base + " (Internet Archive copy)"
    : base;
  return { href: meeting.report_url, text };
}

/**
 * archiveLine(archive) -- summary string for the whole archive.
 * archive must have {meetings, hours, passages}. null gives "".
 * Example: "20 FDA meetings, 93.8 hours, 7,042 passages"
 */
export function archiveLine(archive) {
  if (!archive) return "";
  const p = archive.passages.toLocaleString("en-US");
  return archive.meetings + " FDA meetings, " + archive.hours + " hours, " + p + " passages";
}
