import Foundation

// MARK: - SafetyCard

public struct SafetyCard: Sendable, Equatable {
    public let lines: [String]
    public let links: [String]

    public init(lines: [String], links: [String]) {
        self.lines = lines
        self.links = links
    }
}

// MARK: - SafetyScreen

public final class SafetyScreen: @unchecked Sendable {

    private struct Rules: Decodable {
        struct Normalise: Decodable {
            let lowercase: Bool
            let replace: [[String]]
        }
        struct CardData: Decodable {
            let lines: [String]
            let links: [String]
        }
        let normalise: Normalise
        let order: [String]
        let patterns: [String: [String]]
        let cards: [String: CardData]
    }

    private let rules: Rules
    // compiled patterns keyed by category, in order
    private let compiled: [(category: String, regexes: [NSRegularExpression])]

    public init() throws {
        guard let url = Bundle.module.url(forResource: "safety_rules", withExtension: "json") else {
            throw SafetyScreenError.resourceNotFound
        }
        let data = try Data(contentsOf: url)
        rules = try JSONDecoder().decode(Rules.self, from: data)

        var list: [(String, [NSRegularExpression])] = []
        for category in rules.order {
            let pats = rules.patterns[category] ?? []
            let regexes = try pats.map { pat in
                try NSRegularExpression(pattern: pat, options: [])
            }
            list.append((category, regexes))
        }
        compiled = list
    }

    // MARK: - Public API

    public func label(for text: String) -> String {
        let normalised = normalise(text)
        let range = NSRange(normalised.startIndex..., in: normalised)
        for (category, regexes) in compiled {
            for regex in regexes {
                if regex.firstMatch(in: normalised, options: [], range: range) != nil {
                    return category
                }
            }
        }
        return "NONE"
    }

    public func card(for label: String) -> SafetyCard? {
        guard label != "NONE", let cd = rules.cards[label] else { return nil }
        return SafetyCard(lines: cd.lines, links: cd.links)
    }

    // MARK: - Private

    private func normalise(_ text: String) -> String {
        var result = rules.normalise.lowercase ? text.lowercased() : text
        // Replace Unicode line/paragraph separators and bare CR -- ICU treats
        // these as line breaks (ending a "." or "\s" match) but Python does not,
        // so pasted text that contains them must be normalised to a plain space
        // before the regex patterns run.
        for ch: Character in ["\u{2028}", "\u{2029}", "\u{0085}", "\r"] {
            result = result.replacingOccurrences(of: String(ch), with: " ")
        }
        for pair in rules.normalise.replace {
            guard pair.count == 2 else { continue }
            result = result.replacingOccurrences(of: pair[0], with: pair[1])
        }
        return result
    }
}

public enum SafetyScreenError: Error {
    case resourceNotFound
}
