import XCTest
@testable import HeardKit

final class LatestOnlyTests: XCTestCase {

    func testFirstTicketIsLatest() {
        let lo = LatestOnly()
        let t = lo.next()
        XCTAssertTrue(lo.isLatest(t))
    }

    func testAfterTwoNextOnlySecondIsLatest() {
        let lo = LatestOnly()
        let first = lo.next()
        let second = lo.next()
        XCTAssertFalse(lo.isLatest(first), "first ticket must be stale after second next()")
        XCTAssertTrue(lo.isLatest(second), "second ticket must be latest")
    }

    func testThirdTicketStalePrevious() {
        let lo = LatestOnly()
        let t1 = lo.next()
        let t2 = lo.next()
        let t3 = lo.next()
        XCTAssertFalse(lo.isLatest(t1))
        XCTAssertFalse(lo.isLatest(t2))
        XCTAssertTrue(lo.isLatest(t3))
    }

    func testZeroIsNeverLatest() {
        let lo = LatestOnly()
        _ = lo.next()
        // ticket 0 was never issued; counter starts at 1 after first next()
        XCTAssertFalse(lo.isLatest(0))
    }
}
