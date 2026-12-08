/**
 * watchUrlAt(videoId, startSecond) -- build a YouTube watch URL with a start time.
 * Returns a plain https://www.youtube.com/watch?v=... URL.
 */
export function watchUrlAt(videoId, startSecond) {
  return (
    "https://www.youtube.com/watch?v=" +
    encodeURIComponent(videoId) +
    "&t=" +
    Math.max(0, Math.floor(startSecond)) +
    "s"
  );
}
