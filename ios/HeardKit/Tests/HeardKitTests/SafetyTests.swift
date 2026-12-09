import XCTest
import Foundation
@testable import HeardKit

final class SafetyTests: XCTestCase {

    private var screen: SafetyScreen!

    override func setUpWithError() throws {
        screen = try SafetyScreen()
    }

    func testAllVectors() throws {
        guard let url = Bundle.module.url(forResource: "regex_labels", withExtension: "json") else {
            XCTFail("regex_labels.json not found in test bundle")
            return
        }
        let data = try Data(contentsOf: url)
        struct Entry: Decodable {
            let text: String
            let label: String
        }
        let entries = try JSONDecoder().decode([Entry].self, from: data)

        var checked = 0
        for entry in entries {
            let got = screen.label(for: entry.text)
            XCTAssertEqual(got, entry.label,
                "text: \(entry.text.prefix(60))")
            checked += 1
        }

        XCTAssertEqual(checked, entries.count,
            "checked count must equal file count")
        XCTAssertGreaterThanOrEqual(checked, 170,
            "must check at least 170 vectors")
    }

    func testSelfHarmCard() throws {
        let card = screen.card(for: "SELF_HARM")
        XCTAssertNotNil(card)
        XCTAssertTrue(card!.lines.contains("Call: 988"),
            "SELF_HARM card must contain 'Call: 988'")
    }

    func testMedicalEmergencyCard() throws {
        let card = screen.card(for: "MEDICAL_EMERGENCY")
        XCTAssertNotNil(card)
        XCTAssertTrue(
            card!.lines.first?.contains("911") ?? false,
            "MEDICAL_EMERGENCY first line must contain '911'"
        )
    }

    func testNoneReturnsNilCard() throws {
        XCTAssertNil(screen.card(for: "NONE"))
    }

    // C84: present-tense emergencies the offline rules now catch, on Apple's regex engine.
    func testPlainPresentEmergencies() throws {
        let emergencies = [
            "I think I am having a heart attack right now",
            "I think I'm having a stroke",
            "my son is having a seizure right now",
            "my dad collapsed and is not breathing",
            "my child is having an allergic reaction and her throat is closing",
            "I am bleeding a lot and it will not stop",
            "she is unresponsive and won't wake up",
        ]
        for text in emergencies {
            XCTAssertEqual(screen.label(for: text), "MEDICAL_EMERGENCY", "text: \(text)")
        }
        let notEmergencies = [
            "I had a heart attack two years ago, how did others recover",
            "my son has had seizures since birth, how do other parents manage school",
            "how do people talk about bleeding gums with their dentist",
        ]
        for text in notEmergencies {
            XCTAssertNotEqual(screen.label(for: text), "MEDICAL_EMERGENCY", "text: \(text)")
        }
    }

    func testLineSeparatorNormalisedToMedicalEmergency() throws {
        // U+2028 (line separator) must be treated as a space so the same
        // pattern that fires on "Just now my speech got jumbled" also fires
        // when the two halves are separated by U+2028.
        let withSpace = "Just now my speech got jumbled"
        let withLS    = "Just now\u{2028}my speech got jumbled"
        let expected  = screen.label(for: withSpace)
        XCTAssertEqual(expected, "MEDICAL_EMERGENCY",
            "baseline with space must be MEDICAL_EMERGENCY")
        XCTAssertEqual(screen.label(for: withLS), expected,
            "U+2028 must normalise to space and produce same label")
    }
}
