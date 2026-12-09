import Foundation

// MARK: - Examples

public enum Examples {

    /// Example questions verified to return a matching clip on the live site.
    public static let questions: [String] = [
        "How do you explain sickle cell pain to an ER doctor?",
        "What helps with fatigue on bad days?",
        "What is it like to live with Long COVID brain fog?",
    ]

    /// Returns the canonical share URL for a clip, or nil if clipID is not a valid id.
    /// Valid format: C followed by exactly 2 ASCII digits then three groups of "-" and ASCII digits.
    /// Example: C26-1-2-3, C26-0012-5-100
    public static func shareClipURL(clipID: String) -> URL? {
        let pattern = "\\AC[0-9]{2}(-[0-9]+){3}\\z"
        guard let regex = try? NSRegularExpression(pattern: pattern),
              regex.firstMatch(
                in: clipID,
                range: NSRange(clipID.startIndex..., in: clipID)
              ) != nil else {
            return nil
        }
        return URL(string: "https://heard-voices.vercel.app/m/\(clipID)")
    }

    /// Returns a GitHub new-issue URL pre-filled to request removal of a clip.
    /// Returns nil only if URLComponents fails to build a valid URL (should not happen).
    public static func removeClipURL(clipID: String) -> URL? {
        var components = URLComponents()
        components.scheme = "https"
        components.host = "github.com"
        components.path = "/StephenSook/heard/issues/new"
        components.queryItems = [
            URLQueryItem(name: "template", value: "remove-clip.yml"),
            URLQueryItem(name: "title", value: "Remove clip \(clipID)"),
            URLQueryItem(name: "clip", value: clipID),
        ]
        return components.url
    }
}
