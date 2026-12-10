import Foundation

// MARK: - Sources (App Review guideline 1.4.1: citations easy to find)

/// One FDA Patient-Focused Drug Development public meeting that Heard's clips come from.
public struct MeetingSource: Sendable, Equatable, Identifiable {
    public let id: String
    public let condition: String
    public let date: String
    public let transcriptURL: String
    public let videoIDs: [String]

    public init(id: String, condition: String, date: String, transcriptURL: String, videoIDs: [String]) {
        self.id = id
        self.condition = condition
        self.date = date
        self.transcriptURL = transcriptURL
        self.videoIDs = videoIDs
    }

    /// True when FDA's transcript is linked through an Internet Archive copy of the fda.gov file.
    public var transcriptIsArchivedCopy: Bool {
        transcriptURL.hasPrefix("https://web.archive.org/")
    }

    /// FDA's own video of the meeting on FDA's YouTube channel.
    public var videoURLs: [URL] {
        videoIDs.compactMap { URL(string: "https://www.youtube.com/watch?v=\($0)") }
    }
}

public enum MeetingSources {
    /// FDA's page that lists its Patient-Focused Drug Development public meetings.
    public static let programURL = URL(string: "https://www.fda.gov/industry/prescription-drug-user-fee-amendments/fda-led-patient-focused-drug-development-pfdd-public-meetings")!

    /// FDA's website policy: FDA content is in the public domain.
    public static let fdaPolicyURL = URL(string: "https://www.fda.gov/about-fda/about-website/website-policies")!

    /// FDA's official YouTube channel, where every meeting video in Heard is published.
    public static let fdaChannelURL = URL(string: "https://www.youtube.com/@US_FDA")!

    /// The 988 Suicide & Crisis Lifeline, the source for the crisis numbers Heard shows.
    public static let lifelineURL = URL(string: "https://988lifeline.org")!

    /// The meeting a clip comes from. Clip ids start with the meeting id, as in C26-73-3-76.
    public static func source(forClipID clipID: String) -> MeetingSource? {
        guard let meeting = clipID.split(separator: "-").first else { return nil }
        return all.first { $0.id == String(meeting) }
    }
}
