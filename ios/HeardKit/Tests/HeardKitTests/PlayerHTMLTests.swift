import XCTest
@testable import HeardKit

final class PlayerHTMLTests: XCTestCase {
    func testLoadVideoById() {
        let html = PlayerHTML.make(videoID: "dQw4w9WgXcQ", startSecond: 12.5, endSecond: 30.25)
        XCTAssertTrue(html.contains("videoId: 'dQw4w9WgXcQ'"), "must contain videoId")
        XCTAssertTrue(html.contains("startSeconds: 12.5"), "must contain startSeconds")
        XCTAssertTrue(html.contains("endSeconds: 30.25"), "must contain endSeconds")
        XCTAssertTrue(html.contains("loadVideoById"), "must use loadVideoById")
        XCTAssertFalse(html.contains("seekTo"), "must not use seekTo")
    }
}
