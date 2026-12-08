/**
 * scrollTopFor -- compute the scrollTop that places the active word on the
 * middle of three visible lines.
 *
 * @param {number|null} markTop  - offsetTop of the active <mark> element
 * @param {number}      lineHeight - computed line height in px
 * @returns {number}
 */
export function scrollTopFor(markTop, lineHeight) {
  if (markTop === null || markTop < 0) return 0;
  return Math.max(0, markTop - lineHeight);
}
