import Foundation

// MARK: - Response types

public struct MeetingInfo: Decodable, Sendable {
    public let meeting_id: String
    public let condition: String
    public let date: String
}

public struct MeetingsResponse: Decodable, Sendable {
    public let meetings: [MeetingInfo]
}

public struct ClipData: Decodable, Sendable {
    public let id: String
    public let video_id: String
    public let start_second: Double
    public let end_second: Double
    public let words: [String]
    public let word_times: [Double?]
    public let interpolated: Bool
    public let page_start: Int
    public let line_start: Int
    public let page_end: Int
    public let line_end: Int
}

public struct NoticeData: Decodable, Sendable, Equatable {
    public let lines: [String]
    public let links: [String]

    public init(lines: [String], links: [String]) {
        self.lines = lines
        self.links = links
    }
}

public struct CardData: Decodable, Sendable {
    public let label: String
    public let play: Bool
    public let lines: [String]
    public let links: [String]

    public init(label: String, play: Bool, lines: [String], links: [String]) {
        self.label = label
        self.play = play
        self.lines = lines
        self.links = links
    }
}

// MARK: - AskResult

public enum AskResult: Sendable {
    case play(clip: ClipData, label: String, source_url: String, notice: NoticeData?)
    case silent(message: String, notice: NoticeData?)
    case card(card: CardData)
    case resting(message: String, notice: NoticeData?)
    case invalid
}

// MARK: - withCrisisNotice

/// For a resting result with no notice, fills the notice from `unavailable`.
/// A resting result that already has a notice, and any non-resting result,
/// are returned unchanged. This is a pure function with no side effects.
public func withCrisisNotice(_ result: AskResult, unavailable: CardData) -> AskResult {
    guard case .resting(let msg, let notice) = result, notice == nil else {
        return result
    }
    let filled = NoticeData(lines: unavailable.lines, links: unavailable.links)
    return .resting(message: msg, notice: filled)
}

// MARK: - Decoding

private let restingFallbackMessage = "Heard could not check that answer just now. Please try again in a minute."

private struct AskRaw: Decodable {
    let status: String
    let message: String?
    let notice: NoticeData?
    let clip: ClipData?
    let label: String?
    let source_url: String?
    let card: CardData?
}

extension AskResult {
    fileprivate static func from(_ raw: AskRaw) -> AskResult {
        switch raw.status {
        case "play":
            if let clip = raw.clip, let label = raw.label, let src = raw.source_url {
                return .play(clip: clip, label: label, source_url: src, notice: raw.notice)
            }
            return .resting(message: restingFallbackMessage, notice: nil)
        case "silent":
            return .silent(message: raw.message ?? "", notice: raw.notice)
        case "card":
            if let card = raw.card {
                return .card(card: card)
            }
            return .resting(message: restingFallbackMessage, notice: nil)
        case "resting":
            return .resting(message: raw.message ?? restingFallbackMessage, notice: raw.notice)
        case "invalid":
            return .invalid
        default:
            return .resting(message: restingFallbackMessage, notice: nil)
        }
    }
}

// MARK: - HeardAPI

public struct HeardAPI: Sendable {
    public let baseURL: URL

    public init(baseURL: URL = URL(string: "https://heard-voices.vercel.app")!) {
        self.baseURL = baseURL
    }

    public func meetings() async -> [MeetingInfo] {
        let url = baseURL.appendingPathComponent("api/meetings")
        do {
            let (data, _) = try await session().data(from: url)
            let decoded = try JSONDecoder().decode(MeetingsResponse.self, from: data)
            return decoded.meetings
        } catch {
            return []
        }
    }

    public func ask(question: String, meetingID: String?, notNow: Bool = false, ackLabel: String? = nil) async -> AskResult {
        let url = baseURL.appendingPathComponent("api/ask")
        var req = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 30)
        req.httpMethod = "POST"
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        var body: [String: Any] = ["question": question, "not_now": notNow]
        if let mid = meetingID {
            body["meeting_id"] = mid
        } else {
            body["meeting_id"] = NSNull()
        }
        if let lbl = ackLabel {
            body["ack_label"] = lbl
        } else {
            body["ack_label"] = NSNull()
        }
        do {
            req.httpBody = try JSONSerialization.data(withJSONObject: body)
            let (data, _) = try await session().data(for: req)
            let raw = try JSONDecoder().decode(AskRaw.self, from: data)
            return AskResult.from(raw)
        } catch {
            return .resting(message: restingFallbackMessage, notice: nil)
        }
    }

    private func session() -> URLSession {
        let config = URLSessionConfiguration.default
        config.timeoutIntervalForRequest = 30
        config.timeoutIntervalForResource = 30
        return URLSession(configuration: config)
    }
}
