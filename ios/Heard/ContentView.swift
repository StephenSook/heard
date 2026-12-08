import SwiftUI
import HeardKit

private enum SafetyLoad {
    case ok(SafetyScreen)
    case failed
}

private func loadSafety() -> SafetyLoad {
    do {
        return .ok(try SafetyScreen())
    } catch {
        return .failed
    }
}

struct ContentView: View {
    private let loaded: SafetyLoad = loadSafety()

    @State private var question = ""
    @State private var safetyLabel = "NONE"
    @State private var safetyCard: SafetyCard? = nil

    var body: some View {
        switch loaded {
        case .failed:
            VStack {
                Text("Heard could not load its safety rules.")
            }
        case .ok(let safety):
            mainContent(safety: safety)
        }
    }

    private func mainContent(safety: SafetyScreen) -> some View {
        VStack(alignment: .leading, spacing: 16) {
            TextField("Your question", text: $question)
                .textFieldStyle(.roundedBorder)
                .submitLabel(.done)

            Button("Ask") {
                let label = safety.label(for: question)
                safetyLabel = label
                safetyCard = safety.card(for: label)
            }
            .buttonStyle(.borderedProminent)

            if safetyLabel != "NONE", let card = safetyCard {
                VStack(alignment: .leading, spacing: 8) {
                    ForEach(card.lines, id: \.self) { line in
                        cardLine(line)
                    }
                }
                .padding(.top, 8)
            } else {
                Text("Online answers come in the next step.")
                    .font(.title3)
            }

            Spacer()

            Text("Not affiliated with or endorsed by FDA.")
                .font(.footnote)
        }
        .padding()
    }

    @ViewBuilder
    private func cardLine(_ line: String) -> some View {
        if line == "Call: 988" {
            Link(line, destination: URL(string: "tel:988")!)
                .font(.title3)
        } else if line == "Text: 988" {
            Link(line, destination: URL(string: "sms:988")!)
                .font(.title3)
        } else if line == "Chat" {
            Link(line, destination: URL(string: "https://988lifeline.org/chat/")!)
                .font(.title3)
        } else if line.contains("911") {
            Link(line, destination: URL(string: "tel:911")!)
                .font(.title3)
        } else {
            Text(line)
                .font(.title3)
        }
    }
}
