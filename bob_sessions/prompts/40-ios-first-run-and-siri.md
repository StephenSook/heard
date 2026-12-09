Agent mode. The iPhone app's first-run screen and "Ask Heard" in Siri. Touch only files under ios/Heard/ (new files allowed), the generated ios/Heard.xcodeproj if xcodegen changes it, and bob_sessions/tasks.json. Add no packages. Be brief: read only ios/Heard/ContentView.swift, ios/Heard/HeardApp.swift and ios/project.yml.

This task is B40. Its prompt is already at bob_sessions/prompts/40-ios-first-run-and-siri.md. Add B40 to bob_sessions/tasks.json (receipt slug 40-ios-first-run-and-siri, plan step "Step 9 (native apps)", prompt 40-ios-first-run-and-siri.md, mode "Agent") in its own commit, first. Never create, edit or delete files in bob_sessions/receipts/. Commit each item as soon as its checks pass; never end the session with uncommitted work. Run git status --short before each commit; stage named paths only, never anything under build/, .build/ or DerivedData.

One commit per item. Subject "<type>: <what changed>", at most 72 characters; the body ends with "Bob-Task: B40". No Co-authored-by line. No push. ASCII only: straight quotes and apostrophes, no dashes between words. Pipe build output through tail -20, but check xcodebuild's own exit code.

Build check for each item: cd ios && xcodegen generate && xcodebuild -project Heard.xcodeproj -scheme Heard -sdk iphonesimulator -destination 'generic/platform=iOS Simulator' -derivedDataPath build/dd build (exit 0).

1. First-run screen. New ios/Heard/FirstRunView.swift, shown instead of the ask screen until the user taps "Agree and continue" (store true under the UserDefaults key "heard.agreed.v1"; once stored, never show it again). Scrolling, large readable text, exactly these lines in order:
- Title: "Before you ask"
- "Heard plays real patients from FDA's public meetings. It is not medical advice. Talk to your own care team before you change anything."
- "Your question goes to Heard's server, and to IBM Granite run by OpenRouter on CoreWeave with zero data retention. Heard does not save it."
- "Clips play in YouTube's own player. By playing a clip you agree to the YouTube Terms of Service."
- Links: "Privacy and terms" -> https://heard-voices.vercel.app/privacy ; "YouTube Terms of Service" -> https://www.youtube.com/t/terms ; "Google Privacy Policy" -> https://policies.google.com/privacy
- "Not affiliated with or endorsed by FDA."
- Crisis links that work before agreeing: "In an emergency, dial 911." -> tel:911 ; "Call 988" -> tel:988 ; "Text 988" -> sms:988
- A prominent button "Agree and continue".
In ContentView: add a "Privacy and terms" link to https://heard-voices.vercel.app/privacy next to the FDA line at the bottom, and hide the keyboard when Ask is tapped (a @FocusState on the question field set to false). Build check. Commit.

2. "Ask Heard" in Siri. New ios/Heard/AskHeardIntent.swift: an AppIntent titled "Ask Heard" with @Parameter(title: "Question", requestValueDialog: "What do you want to ask?") var question: String, that opens the app in the foreground (supportedModes = [.foreground(.immediate)]; if that does not compile, use [.foreground(.deferred)] as the research spike did) and hands the question to the app through a @MainActor shared object (for example PendingQuestion.shared, an ObservableObject with @Published var text: String?). An AppShortcutsProvider with phrases "Ask \(.applicationName)" and "Ask \(.applicationName) a question", shortTitle "Ask", systemImageName "waveform". In ContentView, when PendingQuestion has text and the user has agreed, put it in the question field and run exactly the same ask path as the Ask button (the offline safety screen runs first), then clear it; if the user has not agreed yet, keep it until they agree. Build check. Commit.

Before the last commit run .venv/bin/python -m pytest -q at the repo root. Everything must pass except test_guarded_commits_have_bob_task_receipt and test_bob_ledger_is_current, which fail until the runner adds the receipt and regenerates docs/BOB-LEDGER.md; never edit docs/ yourself. Reply with the commit list and the check results.

Resume note: items 1 and 2 are committed (88a5f40 and 7d47272). One fix only: in ios/Heard/ContentView.swift line 115, .onChange(of: pending.text) does not fire for a value that was already set when the view appears, so a question Siri hands over before ContentView exists (a cold launch, or before the user agrees) is never asked. Change that line to .onChange(of: pending.text, initial: true) { _, newText in and change nothing else. Read only ContentView.swift lines 110 to 123. Run the build check, then commit ios/Heard/ContentView.swift alone with subject "fix: ask a Siri question that arrived before the view" and the Bob-Task: B40 body line. Run no other checks.

Resume note 2: fd1dbaa is committed. One more fix: on the simulator, tapping "Agree and continue" stores heard.agreed.v1 = true but the screen stays on FirstRunView until the app restarts, because the @AppStorage switch lives in the App struct, which does not re-render WindowGroup content. Replace the whole of ios/Heard/HeardApp.swift with exactly this (four-space indents), and change no other file:

import SwiftUI

@main
struct HeardApp: App {
    var body: some Scene {
        WindowGroup {
            RootView()
        }
    }
}

struct RootView: View {
    @AppStorage("heard.agreed.v1") private var agreed = false

    var body: some View {
        if agreed {
            ContentView()
        } else {
            FirstRunView(agreed: $agreed)
        }
    }
}

Read nothing else. Run the build check, then commit ios/Heard/HeardApp.swift alone with subject "fix: switch to the ask screen as soon as the user agrees" and the Bob-Task: B40 body line. Run no other checks.
