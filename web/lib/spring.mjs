/**
 * Critically damped spring step. Plain JavaScript, no imports.
 *
 * @param {number} x      current position
 * @param {number} v      current velocity
 * @param {number} target target position
 * @param {number} dt     time delta in seconds (capped at 0.05)
 * @param {number} omega  angular frequency (default 7)
 * @returns {[number, number]} [new x, new v]
 */
export function springStep(x, v, target, dt, omega = 7) {
  dt = Math.min(dt, 0.05);
  const d = x - target;
  const e = Math.exp(-omega * dt);
  const t = (v + omega * d) * dt;
  return [target + (d + t) * e, (v - omega * t) * e];
}
