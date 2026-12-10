import SwiftUI

struct FirstRunView: View {
    @Binding var agreed: Bool

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {

                Text("Before you ask")
                    .font(.largeTitle)
                    .bold()

                Text("Heard plays real patients from FDA's public meetings. It is not medical advice. Talk to your own care team before you change anything.")
                    .font(.body)

                Text("Your question goes to Heard's server, and to IBM Granite run by OpenRouter on CoreWeave with zero data retention. Heard does not save it.")
                    .font(.body)

                Text("Clips play in YouTube's own player. By playing a clip you agree to the YouTube Terms of Service.")
                    .font(.body)

                Text("Heard uses YouTube API Services.")
                    .font(.body)

                VStack(alignment: .leading, spacing: 8) {
                    if let url = URL(string: "https://heard-voices.vercel.app/privacy") {
                        Link("Privacy and terms", destination: url)
                            .font(.body)
                    }
                    if let url = URL(string: "https://www.youtube.com/t/terms") {
                        Link("YouTube Terms of Service", destination: url)
                            .font(.body)
                    }
                    if let url = URL(string: "https://policies.google.com/privacy") {
                        Link("Google Privacy Policy", destination: url)
                            .font(.body)
                    }
                }

                Text("Not affiliated with or endorsed by FDA.")
                    .font(.body)
                    .foregroundStyle(.secondary)

                VStack(alignment: .leading, spacing: 8) {
                    if let url = URL(string: "tel:911") {
                        Link("In an emergency, dial 911.", destination: url)
                            .font(.title3)
                    }
                    if let url = URL(string: "tel:988") {
                        Link("Call 988", destination: url)
                            .font(.title3)
                    }
                    if let url = URL(string: "sms:988") {
                        Link("Text 988", destination: url)
                            .font(.title3)
                    }
                    if let url = URL(string: "https://988lifeline.org") {
                        Link("Source: 988 Suicide & Crisis Lifeline (988lifeline.org)", destination: url)
                            .font(.footnote)
                    }
                }

                Button("Agree and continue") {
                    UserDefaults.standard.set(true, forKey: "heard.agreed.v1")
                    agreed = true
                }
                .buttonStyle(.borderedProminent)
                .padding(.top, 8)

                Spacer(minLength: 32)
            }
            .padding()
        }
    }
}
