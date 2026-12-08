/**
 * channel.mjs -- channel-change colours and luminance helpers.
 * No imports. Plain JavaScript.
 */

/**
 * relativeLuminance(hex) -- WCAG relative luminance for a "#rrggbb" string.
 * Returns a value in [0, 1].
 */
export function relativeLuminance(hex) {
  const r8 = parseInt(hex.slice(1, 3), 16);
  const g8 = parseInt(hex.slice(3, 5), 16);
  const b8 = parseInt(hex.slice(5, 7), 16);
  function linearise(c8) {
    const c = c8 / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  }
  return 0.2126 * linearise(r8) + 0.7152 * linearise(g8) + 0.0722 * linearise(b8);
}

/**
 * CHANNEL_FRAMES -- ordered list of solid background colours for the
 * channel-change animation. Each entry is a "#rrggbb" string. Steps between
 * neighbouring frames (and from "#111111" to the first frame) change luminance
 * by less than 0.10. No frame has a red channel larger than both its green and
 * blue channels.
 */
export const CHANNEL_FRAMES = ["#111111", "#0b1a3a", "#111111"];
