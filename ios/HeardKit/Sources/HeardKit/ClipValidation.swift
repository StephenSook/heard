import Foundation

// MARK: - Clip validation

private let videoIDRegex: NSRegularExpression = {
    // YouTube video IDs are exactly 11 URL-safe base64 characters.
    try! NSRegularExpression(pattern: "^[A-Za-z0-9_-]{11}$")
}()

/// Returns true only when the clip is safe to hand to a player.
///
/// Checks:
/// - `video_id` matches `^[A-Za-z0-9_-]{11}$`
/// - `start_second` and `end_second` are both finite
/// - `0 <= start_second < end_second <= 86400`
public func clipIsPlayable(_ clip: ClipData) -> Bool {
    // video_id must be exactly 11 URL-safe base64 characters
    let idRange = NSRange(clip.video_id.startIndex..., in: clip.video_id)
    guard videoIDRegex.firstMatch(in: clip.video_id, range: idRange) != nil else {
        return false
    }

    let start = clip.start_second
    let end   = clip.end_second

    // Both must be finite (excludes NaN and +/-Inf)
    guard start.isFinite, end.isFinite else { return false }

    // 0 <= start < end <= 86400
    return start >= 0 && start < end && end <= 86400
}
