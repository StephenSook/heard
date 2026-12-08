/**
 * effects.mjs -- reduce-effects preference helpers.
 * No imports. Plain JavaScript.
 */

/** localStorage key for the user's reduce-effects preference. */
export const STORAGE_KEY = "heard-reduce-effects";

/**
 * reduceEffectsFrom(stored, prefersReducedMotion)
 *
 * Returns true if effects should be reduced:
 *   "1"       -> true  (explicit opt-in)
 *   "0"       -> false (explicit opt-out, overrides system preference)
 *   otherwise -> prefersReducedMotion (as a boolean)
 */
export function reduceEffectsFrom(stored, prefersReducedMotion) {
  if (stored === "1") return true;
  if (stored === "0") return false;
  return Boolean(prefersReducedMotion);
}
