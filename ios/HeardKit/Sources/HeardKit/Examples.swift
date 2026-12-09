import Foundation

// MARK: - Examples

public enum Examples {

    /// Example questions verified to return a matching clip on the live site.
    public static let questions: [String] = [
        "How do you explain sickle cell pain to an ER doctor?",
        "What helps with fatigue on bad days?",
        "What is it like to live with Long COVID brain fog?",
    ]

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
