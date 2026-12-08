import XCTest
@testable import HeardKit

final class NoticeTests: XCTestCase {

    // nil + nil -> nil
    func testBothNilGivesNil() {
        XCTAssertNil(mergeNotices([nil, nil]))
    }

    // nil alone -> nil
    func testSingleNilGivesNil() {
        XCTAssertNil(mergeNotices([nil]))
    }

    // empty array -> nil
    func testEmptyArrayGivesNil() {
        XCTAssertNil(mergeNotices([]))
    }

    // repeated line appears once, order is kept
    func testRepeatedLineAppearsOnce() {
        let a = NoticeData(lines: ["A", "B"], links: [])
        let b = NoticeData(lines: ["B", "C"], links: [])
        let result = mergeNotices([a, b])
        XCTAssertEqual(result?.lines, ["A", "B", "C"])
    }

    // repeated link appears once, order is kept
    func testRepeatedLinkAppearsOnce() {
        let a = NoticeData(lines: [], links: ["http://x.com", "http://y.com"])
        let b = NoticeData(lines: [], links: ["http://y.com", "http://z.com"])
        let result = mergeNotices([a, b])
        XCTAssertEqual(result?.links, ["http://x.com", "http://y.com", "http://z.com"])
    }

    // nil entries are skipped; non-nil entries contribute normally
    func testNilSkipped() {
        let a = NoticeData(lines: ["X"], links: ["http://a.com"])
        let result = mergeNotices([nil, a, nil])
        XCTAssertEqual(result?.lines, ["X"])
        XCTAssertEqual(result?.links, ["http://a.com"])
    }

    // order is kept across both lists
    func testOrderKept() {
        let a = NoticeData(lines: ["first", "second"], links: ["http://1.com"])
        let b = NoticeData(lines: ["third"], links: ["http://2.com", "http://1.com"])
        let result = mergeNotices([a, b])
        XCTAssertEqual(result?.lines, ["first", "second", "third"])
        XCTAssertEqual(result?.links, ["http://1.com", "http://2.com"])
    }
}
