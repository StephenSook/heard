/**
 * progress.mjs -- chase animation and target helpers for the loading bar.
 * Plain JavaScript, no imports.
 */

/**
 * Advance the displayed percentage toward the goal.
 *
 * @param {number} shown  - current displayed value (0-100)
 * @param {number} target - real progress target (0-100)
 * @param {number} dt     - elapsed seconds since last frame
 * @param {boolean} ready - all jobs complete
 * @returns {number} next displayed value
 */
export function chase(shown, target, dt, ready) {
  const cappedDt = Math.min(dt, 0.25);
  const goal = ready ? 100 : Math.min(target, 99);
  const next = shown + (goal - shown) * (1 - Math.exp(-5 * cappedDt));
  if (ready && next > 99.5) return 100;
  if (next < shown) return shown;
  if (next > 100) return 100;
  return next;
}

/**
 * Convert done/total job counts to a 0-100 target.
 *
 * @param {number} done
 * @param {number} total
 * @returns {number}
 */
export function targetOf(done, total) {
  if (total === 0) return 0;
  return 100 * done / total;
}
