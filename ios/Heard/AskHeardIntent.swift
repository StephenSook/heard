import AppIntents
import SwiftUI

// MARK: - Shared pending question

@MainActor
final class PendingQuestion: ObservableObject {
    static let shared = PendingQuestion()
    @Published var text: String? = nil
    private init() {}
}

// MARK: - App intent

struct AskHeardIntent: AppIntent {
    static let title: LocalizedStringResource = "Ask Heard"
    static let openAppWhenRun: Bool = true

    @Parameter(title: "Question", requestValueDialog: "What do you want to ask?")
    var question: String

    @MainActor
    func perform() async throws -> some IntentResult {
        PendingQuestion.shared.text = question
        return .result()
    }
}

// MARK: - App shortcuts

struct HeardShortcuts: AppShortcutsProvider {
    static var appShortcuts: [AppShortcut] {
        AppShortcut(
            intent: AskHeardIntent(),
            phrases: [
                "Ask \(.applicationName)",
                "Ask \(.applicationName) a question"
            ],
            shortTitle: "Ask",
            systemImageName: "waveform"
        )
    }
}
