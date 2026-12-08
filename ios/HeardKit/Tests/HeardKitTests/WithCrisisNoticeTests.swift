import XCTest
@testable import HeardKit

final class WithCrisisNoticeTests: XCTestCase {

    private let unavailable = CardData(
        label: "UNAVAILABLE",
        play: false,
        lines: ["Call: 988", "Emergency line"],
        links: ["https://988lifeline.org/chat/"]
    )

    // resting with nil notice gains the crisis lines
    func testRestingNilNoticeGainsCrisisLines() {
        let result = AskResult.resting(message: "Try again.", notice: nil)
        let updated = withCrisisNotice(result, unavailable: unavailable)
        guard case .resting(let msg, let notice) = updated else {
            XCTFail("expected resting")
            return
        }
        XCTAssertEqual(msg, "Try again.")
        XCTAssertEqual(notice?.lines, ["Call: 988", "Emergency line"])
        XCTAssertEqual(notice?.links, ["https://988lifeline.org/chat/"])
    }

    // resting with an existing notice is unchanged
    func testRestingWithNoticeIsUnchanged() {
        let existing = NoticeData(lines: ["Keep this"], links: [])
        let result = AskResult.resting(message: "Try again.", notice: existing)
        let updated = withCrisisNotice(result, unavailable: unavailable)
        guard case .resting(_, let notice) = updated else {
            XCTFail("expected resting")
            return
        }
        XCTAssertEqual(notice?.lines, ["Keep this"])
    }

    // play result is unchanged
    func testPlayIsUnchanged() {
        let clip = ClipData(
            id: "c1", video_id: "AAAAAAAAAAA",
            start_second: 1.0, end_second: 5.0,
            words: ["hello"], word_times: [1.0],
            interpolated: false,
            page_start: 1, line_start: 1,
            page_end: 1, line_end: 1
        )
        let result = AskResult.play(clip: clip, label: "lbl", source_url: "https://x.com", notice: nil)
        let updated = withCrisisNotice(result, unavailable: unavailable)
        guard case .play = updated else {
            XCTFail("play should be returned unchanged")
            return
        }
    }
}
