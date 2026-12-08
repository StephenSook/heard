import XCTest
@testable import HeardKit

final class ClipValidationTests: XCTestCase {

    // MARK: - Helpers

    private func makeClip(videoID: String = "dQw4w9WgXcQ",
                          start: Double = 10,
                          end: Double = 20) -> ClipData {
        ClipData(
            id: "test",
            video_id: videoID,
            start_second: start,
            end_second: end,
            words: [],
            word_times: [],
            interpolated: false,
            page_start: 1,
            line_start: 1,
            page_end: 1,
            line_end: 2
        )
    }

    // MARK: - Good clip

    func testGoodClipIsPlayable() {
        XCTAssertTrue(clipIsPlayable(makeClip()))
    }

    // MARK: - Bad video_id

    func testBadVideoIDTooShort() {
        XCTAssertFalse(clipIsPlayable(makeClip(videoID: "dQw4w9WgXc")))
    }

    func testBadVideoIDTooLong() {
        XCTAssertFalse(clipIsPlayable(makeClip(videoID: "dQw4w9WgXcQQ")))
    }

    func testBadVideoIDInvalidChar() {
        // Space is not a valid base64url character
        XCTAssertFalse(clipIsPlayable(makeClip(videoID: "dQw4w9WgX Q")))
    }

    // MARK: - Bad timing

    func testNaNStart() {
        XCTAssertFalse(clipIsPlayable(makeClip(start: .nan)))
    }

    func testInfiniteEnd() {
        XCTAssertFalse(clipIsPlayable(makeClip(end: .infinity)))
    }

    func testNegativeStart() {
        XCTAssertFalse(clipIsPlayable(makeClip(start: -1, end: 10)))
    }

    func testEndEqualToStart() {
        XCTAssertFalse(clipIsPlayable(makeClip(start: 10, end: 10)))
    }

    func testEndOverLimit() {
        XCTAssertFalse(clipIsPlayable(makeClip(start: 0, end: 86401)))
    }

    // MARK: - Boundary

    func testEndExactlyAtLimit() {
        XCTAssertTrue(clipIsPlayable(makeClip(start: 0, end: 86400)))
    }
}
