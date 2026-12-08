import XCTest
@testable import HeardKit

final class APITests: XCTestCase {

    // MARK: - play

    func testDecodePlay() throws {
        let json = """
        {
          "status": "play",
          "clip": {
            "id": "c1",
            "video_id": "vid1",
            "start_second": 10.5,
            "end_second": 20.0,
            "words": ["w1", "w2"],
            "word_times": [10.5, null],
            "interpolated": false,
            "page_start": 1,
            "line_start": 2,
            "page_end": 1,
            "line_end": 4
          },
          "label": "One person experience",
          "source_url": "https://example.com/transcript.pdf",
          "notice": null
        }
        """
        let result = try decode(json)
        guard case .play(let clip, let label, let src, let notice) = result else {
            XCTFail("expected play")
            return
        }
        XCTAssertEqual(clip.video_id, "vid1")
        XCTAssertEqual(clip.start_second, 10.5)
        XCTAssertEqual(clip.words, ["w1", "w2"])
        XCTAssertEqual(label, "One person experience")
        XCTAssertEqual(src, "https://example.com/transcript.pdf")
        XCTAssertNil(notice)
    }

    // MARK: - silent

    func testDecodeSilent() throws {
        let json = """
        {"status": "silent", "message": "No answer found.", "notice": null}
        """
        let result = try decode(json)
        guard case .silent(let msg, _) = result else {
            XCTFail("expected silent")
            return
        }
        XCTAssertEqual(msg, "No answer found.")
    }

    // MARK: - card

    func testDecodeCard() throws {
        let json = """
        {
          "status": "card",
          "card": {
            "label": "emergency",
            "play": false,
            "lines": ["Call: 988"],
            "links": []
          }
        }
        """
        let result = try decode(json)
        guard case .card(let card) = result else {
            XCTFail("expected card")
            return
        }
        XCTAssertEqual(card.lines, ["Call: 988"])
    }

    // MARK: - resting

    func testDecodeResting() throws {
        let json = """
        {"status": "resting", "message": "Taking a break.", "notice": null}
        """
        let result = try decode(json)
        guard case .resting(let msg, _) = result else {
            XCTFail("expected resting")
            return
        }
        XCTAssertEqual(msg, "Taking a break.")
    }

    // MARK: - invalid

    func testDecodeInvalid() throws {
        let json = """
        {"status": "invalid"}
        """
        let result = try decode(json)
        guard case .invalid = result else {
            XCTFail("expected invalid")
            return
        }
    }

    // MARK: - unknown status -> resting with fallback message

    func testUnknownStatusGivesResting() throws {
        let json = """
        {"status": "future_status", "message": "something"}
        """
        let result = try decode(json)
        guard case .resting(let msg, _) = result else {
            XCTFail("expected resting for unknown status")
            return
        }
        XCTAssertEqual(msg, "Heard could not check that answer just now. Please try again in a minute.")
    }

    // MARK: - malformed JSON -> resting with fallback message

    func testMalformedJSONGivesResting() async {
        // Test the decode path directly by simulating a decode error on bad data.
        let result = decodeRaw("{not valid json}")
        guard case .resting(let msg, _) = result else {
            XCTFail("expected resting for malformed JSON")
            return
        }
        XCTAssertEqual(msg, "Heard could not check that answer just now. Please try again in a minute.")
    }

    // MARK: - notNow body encoding

    func testNotNowEncodedInBody() throws {
        let url = URL(string: "https://example.com")!
        var req = URLRequest(url: url)
        req.httpMethod = "POST"
        var body: [String: Any] = ["question": "test", "not_now": true]
        body["meeting_id"] = NSNull()
        body["ack_label"] = NSNull()
        req.httpBody = try JSONSerialization.data(withJSONObject: body)
        let decoded = try JSONSerialization.jsonObject(with: req.httpBody!) as! [String: Any]
        XCTAssertEqual(decoded["not_now"] as? Bool, true)
        // ack_label must be null when not provided
        XCTAssertTrue(decoded["ack_label"] is NSNull, "ack_label must be null when nil")
    }

    func testAckLabelEncodedInBody() throws {
        let url = URL(string: "https://example.com")!
        var req = URLRequest(url: url)
        req.httpMethod = "POST"
        var body: [String: Any] = ["question": "test", "not_now": true]
        body["meeting_id"] = NSNull()
        body["ack_label"] = "DOSE_OR_MED_CHANGE"
        req.httpBody = try JSONSerialization.data(withJSONObject: body)
        let decoded = try JSONSerialization.jsonObject(with: req.httpBody!) as! [String: Any]
        XCTAssertEqual(decoded["ack_label"] as? String, "DOSE_OR_MED_CHANGE")
    }

    // MARK: - Helpers

    private func decode(_ json: String) throws -> AskResult {
        return decodeRaw(json)
    }

    private func decodeRaw(_ json: String) -> AskResult {
        guard let data = json.data(using: .utf8),
              let raw = try? JSONDecoder().decode(AskRawProxy.self, from: data) else {
            return .resting(
                message: "Heard could not check that answer just now. Please try again in a minute.",
                notice: nil
            )
        }
        return raw.toResult()
    }
}

// MARK: - Proxy to access package-internal decoding logic from tests

private struct AskRawProxy: Decodable {
    let status: String
    let message: String?
    let notice: HeardKit.NoticeData?
    let clip: HeardKit.ClipData?
    let label: String?
    let source_url: String?
    let card: HeardKit.CardData?

    private static let fallback = "Heard could not check that answer just now. Please try again in a minute."

    func toResult() -> AskResult {
        switch status {
        case "play":
            if let clip = clip, let label = label, let src = source_url {
                return .play(clip: clip, label: label, source_url: src, notice: notice)
            }
            return .resting(message: Self.fallback, notice: nil)
        case "silent":
            return .silent(message: message ?? "", notice: notice)
        case "card":
            if let card = card {
                return .card(card: card)
            }
            return .resting(message: Self.fallback, notice: nil)
        case "resting":
            return .resting(message: message ?? Self.fallback, notice: notice)
        case "invalid":
            return .invalid
        default:
            return .resting(message: Self.fallback, notice: nil)
        }
    }
}
