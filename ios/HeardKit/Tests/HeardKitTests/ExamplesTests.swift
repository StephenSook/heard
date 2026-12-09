import XCTest
@testable import HeardKit

final class ExamplesTests: XCTestCase {

    // MARK: - questions

    func testThreeQuestions() {
        XCTAssertEqual(Examples.questions.count, 3)
    }

    func testQuestionsNonEmpty() {
        for q in Examples.questions {
            XCTAssertFalse(q.isEmpty, "question must not be empty")
        }
    }

    func testQuestionsEndInQuestionMark() {
        for q in Examples.questions {
            XCTAssertTrue(q.hasSuffix("?"), "question must end in '?': \(q)")
        }
    }

    func testQuestionsAreASCII() {
        for q in Examples.questions {
            XCTAssertTrue(
                q.unicodeScalars.allSatisfy { $0.value < 128 },
                "question must be ASCII: \(q)"
            )
        }
    }

    // MARK: - shareClipURL

    func testShareClipURLValidID() {
        // A well-formed id returns the share URL.
        let url = Examples.shareClipURL(clipID: "C26-1-2-3")
        XCTAssertNotNil(url)
        XCTAssertEqual(url?.absoluteString, "https://heard-voices.vercel.app/m/C26-1-2-3")
    }

    func testShareClipURLPathTraversal() {
        // "../x" must not produce a URL.
        XCTAssertNil(Examples.shareClipURL(clipID: "../x"))
    }

    func testShareClipURLTwoGroupsOnly() {
        // "C26-1" has only one dash group -- not three.
        XCTAssertNil(Examples.shareClipURL(clipID: "C26-1"))
    }

    func testShareClipURLTrailingNewline() {
        // A trailing newline must not be accepted.
        XCTAssertNil(Examples.shareClipURL(clipID: "C26-1-1-0\n"))
    }

    func testShareClipURLNonASCIIDigit() {
        // A non-ASCII digit in the id must be rejected.
        // U+FF10 is the fullwidth digit zero.
        let id = "C26-\u{FF10}-1-0"
        XCTAssertNil(Examples.shareClipURL(clipID: id))
    }

    // MARK: - removeClipURL

    func testRemoveClipURLStructure() {
        let url = Examples.removeClipURL(clipID: "C26-0012")
        XCTAssertNotNil(url)
        guard let url = url else { return }
        let components = URLComponents(url: url, resolvingAgainstBaseURL: false)
        XCTAssertEqual(components?.host, "github.com")
        XCTAssertEqual(components?.path, "/StephenSook/heard/issues/new")
        let items = components?.queryItems ?? []
        let template = items.first(where: { $0.name == "template" })?.value
        let title = items.first(where: { $0.name == "title" })?.value
        let clip = items.first(where: { $0.name == "clip" })?.value
        XCTAssertEqual(template, "remove-clip.yml")
        XCTAssertEqual(title, "Remove clip C26-0012")
        XCTAssertEqual(clip, "C26-0012")
    }

    func testRemoveClipURLSpaceInID() {
        // A space in the id must stay inside its own query item (percent-encoded).
        let url = Examples.removeClipURL(clipID: "C26 0012")
        XCTAssertNotNil(url)
        guard let url = url else { return }
        let components = URLComponents(url: url, resolvingAgainstBaseURL: false)
        let clip = components?.queryItems?.first(where: { $0.name == "clip" })?.value
        XCTAssertEqual(clip, "C26 0012")
        // The raw URL string must percent-encode the space (not leak as "&").
        let raw = url.absoluteString
        XCTAssertFalse(raw.contains("C26 0012"), "space must be percent-encoded in raw URL")
    }

    func testRemoveClipURLAmpersandInID() {
        // An "&" in the id must stay inside its own query item (percent-encoded).
        let url = Examples.removeClipURL(clipID: "C26&0012")
        XCTAssertNotNil(url)
        guard let url = url else { return }
        let components = URLComponents(url: url, resolvingAgainstBaseURL: false)
        let clip = components?.queryItems?.first(where: { $0.name == "clip" })?.value
        XCTAssertEqual(clip, "C26&0012")
        // The raw URL string must percent-encode the ampersand.
        let raw = url.absoluteString
        XCTAssertFalse(raw.contains("clip=C26&"), "ampersand must be percent-encoded in raw URL")
    }
}
