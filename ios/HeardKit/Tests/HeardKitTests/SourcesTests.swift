import XCTest
@testable import HeardKit

final class SourcesTests: XCTestCase {
    func testEveryMeetingCitesFDA() {
        XCTAssertEqual(MeetingSources.all.count, 29)
        for meeting in MeetingSources.all {
            // FDA's file on fda.gov, or an Internet Archive copy of that same fda.gov file.
            XCTAssertTrue(meeting.transcriptURL.hasPrefix("https://www.fda.gov/")
                || (meeting.transcriptIsArchivedCopy && meeting.transcriptURL.contains("/https://www.fda.gov/")), meeting.id)
            XCTAssertFalse(meeting.videoIDs.isEmpty, meeting.id)
            XCTAssertEqual(meeting.videoURLs.count, meeting.videoIDs.count, meeting.id)
        }
    }

    func testArchivedCopiesAreLabelled() {
        XCTAssertEqual(MeetingSources.all.filter(\.transcriptIsArchivedCopy).map(\.id), ["C27", "C28", "C29"])
    }

    func testMeetingIdsAreUnique() {
        XCTAssertEqual(Set(MeetingSources.all.map(\.id)).count, MeetingSources.all.count)
    }

    func testClipMapsToItsMeeting() {
        XCTAssertEqual(MeetingSources.source(forClipID: "C26-73-3-76")?.id, "C26")
        XCTAssertEqual(MeetingSources.source(forClipID: "C02-1-2-3")?.condition, "Long COVID")
        XCTAssertNil(MeetingSources.source(forClipID: "C99-1-2-3"))
        XCTAssertNil(MeetingSources.source(forClipID: ""))
    }
}
