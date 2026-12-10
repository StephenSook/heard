import SwiftUI
import HeardKit

/// Where every clip in Heard comes from (App Review guideline 1.4.1).
/// Each meeting links to FDA's own transcript and FDA's own video.
struct SourcesView: View {
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            List {
                Section {
                    Text("Every clip in Heard is a patient or caregiver speaking at a public FDA Patient-Focused Drug Development meeting. FDA recorded each meeting, published the video on its YouTube channel and posted the transcript on fda.gov. Heard plays the clip with YouTube's own player and shows the speaker's exact words with a link to FDA's transcript.")
                        .font(.callout)
                    Link("FDA: Patient-Focused Drug Development public meetings", destination: MeetingSources.programURL)
                    Link("FDA's YouTube channel", destination: MeetingSources.fdaChannelURL)
                    Link("FDA website policy: FDA content is in the public domain", destination: MeetingSources.fdaPolicyURL)
                } header: {
                    Text("Where the voices come from")
                }

                Section {
                    ForEach(MeetingSources.all) { meeting in
                        VStack(alignment: .leading, spacing: 4) {
                            Text(meeting.condition)
                                .font(.headline)
                            Text("FDA public meeting, \(meeting.date)")
                                .font(.subheadline)
                                .foregroundStyle(.secondary)
                            if let transcript = URL(string: meeting.transcriptURL) {
                                Link(meeting.transcriptIsArchivedCopy ? "FDA transcript (archived copy)" : "FDA transcript", destination: transcript)
                                    .font(.callout)
                            }
                            ForEach(Array(meeting.videoURLs.enumerated()), id: \.offset) { index, video in
                                Link(meeting.videoURLs.count > 1 ? "FDA video, part \(index + 1)" : "FDA video", destination: video)
                                    .font(.callout)
                            }
                        }
                        .padding(.vertical, 2)
                    }
                } header: {
                    Text("Meetings (\(MeetingSources.all.count))")
                }

                Section {
                    Link("988 Suicide & Crisis Lifeline (988lifeline.org)", destination: MeetingSources.lifelineURL)
                    Text("Heard shows 988 and 911 when a question sounds like a crisis. Call 911 in an emergency.")
                        .font(.callout)
                } header: {
                    Text("Crisis numbers")
                }

                Section {
                    Text("Heard is not affiliated with or endorsed by FDA. The clips are people's own experiences, not medical advice. Talk to your own care team before you change anything.")
                        .font(.footnote)
                        .foregroundStyle(.secondary)
                }
            }
            .navigationTitle("Sources")
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button("Done") { dismiss() }
                }
            }
        }
    }
}
