/**
 * Tape-deck layout math. Plain JavaScript, no imports.
 */

/**
 * Wraps index i into the range [0, n). Returns 0 when n is 0.
 * @param {number} i
 * @param {number} n
 * @returns {number}
 */
export function wrapIndex(i, n) {
  if (n === 0) return 0;
  return ((i % n) + n) % n;
}

/**
 * Signed distance from center to i the short way round a loop of length n.
 * center may be a fraction.
 * @param {number} i
 * @param {number} center
 * @param {number} n
 * @returns {number}
 */
export function loopOffset(i, center, n) {
  const d = wrapIndex(i - center, n);
  return d > n / 2 ? d - n : d;
}

/**
 * The number equal to idx modulo n that is closest to prev.
 * Equivalent to prev + loopOffset(idx, prev, n).
 * @param {number} prev  current (possibly unwrapped) target
 * @param {number} idx   logical index (will be wrapped)
 * @param {number} n     number of tapes
 * @returns {number}
 */
export function nearestTarget(prev, idx, n) {
  return prev + loopOffset(idx, prev, n);
}

/**
 * Compute the CSS pose of a tape card at a given offset from the centre slot.
 * R = 4 * spacing is the arc radius.
 * @param {number} offset  signed distance in px from the centre slot
 * @param {number} spacing px between adjacent slots
 * @returns {{ x: number, drop: number, rotate: number, hidden: boolean }}
 */
export function tapePose(offset, spacing) {
  const R = 4 * spacing;
  const theta = offset / R;
  return {
    x: R * Math.sin(theta),
    drop: R * (1 - Math.cos(theta)),
    rotate: -theta,
    hidden: Math.abs(theta) > 1.2,
  };
}
