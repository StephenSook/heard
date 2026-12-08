/**
 * Returns true when the clip is not actively playing and the full quote
 * should be shown (no rolling-window clipping).
 *
 * playerState values (YouTube IFrame API):
 *   -1  unstarted
 *    0  ended
 *    1  playing
 *    2  paused
 *    3  buffering
 *    5  cued
 *
 * @param {{ failed: boolean, tapToPlay: boolean, playerState: number | null }} opts
 * @returns {boolean}
 */
export function quoteIsFull({ failed, tapToPlay, playerState }) {
  if (failed) return true;
  if (tapToPlay) return true;
  if (playerState === 0 || playerState === 2) return true;
  return false;
}
