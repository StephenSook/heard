/**
 * Returns the index of the last word whose time is not null and is <= t,
 * or -1 when no such word exists.
 * @param {(number|null)[]} wordTimes
 * @param {number} t
 * @returns {number}
 */
export function activeWordIndex(wordTimes, t) {
  let result = -1;
  for (let i = 0; i < wordTimes.length; i++) {
    const wt = wordTimes[i];
    if (wt !== null && wt <= t) {
      result = i;
    }
  }
  return result;
}

/**
 * Merges Notice objects (null/undefined are skipped) into one Notice,
 * deduplicating lines and links in order. Returns null when both lists
 * are empty.
 * @param {...({lines: string[], links: string[]} | null | undefined)} notices
 * @returns {{lines: string[], links: string[]} | null}
 */
export function mergeNotice(...notices) {
  const lines = [];
  const links = [];
  const seenLines = new Set();
  const seenLinks = new Set();
  for (const n of notices) {
    if (n == null) continue;
    for (const line of n.lines) {
      if (!seenLines.has(line)) {
        seenLines.add(line);
        lines.push(line);
      }
    }
    for (const link of n.links) {
      if (!seenLinks.has(link)) {
        seenLinks.add(link);
        links.push(link);
      }
    }
  }
  if (lines.length === 0 && links.length === 0) return null;
  return { lines, links };
}
