import SwiftUI
import HeardKit

// MARK: - Safety bootstrap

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

// MARK: - Ask state

private enum AskState {
    case idle
    case loading
    case play(clip: ClipData, label: String, sourceURL: String, notice: NoticeData?)
    case silent(message: String, notice: NoticeData?)
    case card(card: CardData)
    case resting(message: String, notice: NoticeData?)
    case invalid
}

// MARK: - ContentView

struct ContentView: View {
    private let loaded: SafetyLoad = loadSafety()
    private let api = HeardAPI()

    @State private var question = ""
    @State private var meetings: [MeetingInfo] = []
    @State private var selectedMeetingID: String? = nil
    @State private var askState: AskState = .idle
    @State private var showSources = false
    @FocusState private var questionFocused: Bool
    @ObservedObject private var pending = PendingQuestion.shared

    // Last request -- used by "Try again"
    @State private var lastQuestion = ""
    @State private var lastMeetingID: String? = nil

    // Ticket gating: only the most recent request's reply is applied
    private let latestOnly = LatestOnly()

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

    // MARK: - Main content

    private func mainContent(safety: SafetyScreen) -> some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {

                // App header
                Text("Heard")
                    .font(.largeTitle.bold())
                Text("Ask a health question. Hear a patient who answered it at an FDA meeting.")
                    .foregroundStyle(.secondary)

                // Citations (App Review 1.4.1): every clip's source is one tap away
                Button {
                    showSources = true
                } label: {
                    Label("Sources: every clip comes from a public FDA meeting", systemImage: "doc.text.magnifyingglass")
                }
                .font(.callout)
                .accessibilityIdentifier("sourcesButton")

                // Meeting picker
                Picker("Meeting", selection: $selectedMeetingID) {
                    Text("All meetings").tag(String?.none)
                    ForEach(meetings, id: \.meeting_id) { m in
                        Text("\(m.condition) -- \(m.date)").tag(Optional(m.meeting_id))
                    }
                }
                .pickerStyle(.menu)

                // Question field
                TextField("Your question", text: $question)
                    .textFieldStyle(.roundedBorder)
                    .submitLabel(.done)
                    .focused($questionFocused)
                    .onSubmit {
                        guard !question.trimmingCharacters(in: .whitespaces).isEmpty else { return }
                        questionFocused = false
                        runAsk(safety: safety)
                    }

                // Ask button
                Button("Ask") {
                    questionFocused = false
                    runAsk(safety: safety)
                }
                .buttonStyle(.borderedProminent)
                // Ask stays enabled whenever the field is non-empty so a
                // crisis question typed while a request is pending is never
                // blocked. Each tap cancels the previous in-flight reply.
                .disabled(question.trimmingCharacters(in: .whitespaces).isEmpty)

                // Example questions -- shown only while no result is displaying
                if case .idle = askState {
                    VStack(alignment: .leading, spacing: 8) {
                        Text("Try one:")
                            .font(.footnote)
                            .foregroundStyle(.secondary)
                        ForEach(Examples.questions, id: \.self) { example in
                            Button(example) {
                                question = example
                                questionFocused = false
                                runAsk(safety: safety)
                            }
                            .buttonStyle(.bordered)
                        }
                    }
                }

                // Result area
                resultView(safety: safety)

                Spacer(minLength: 32)

                // Persistent footer
                HStack(spacing: 8) {
                    Text("Not affiliated with or endorsed by FDA.")
                        .font(.footnote)
                        .foregroundStyle(.secondary)
                    if let url = URL(string: "https://heard-voices.vercel.app/privacy") {
                        Link("Privacy and terms", destination: url)
                            .font(.footnote)
                    }
                    Button("Withdraw consent") {
                        UserDefaults.standard.set(false, forKey: "heard.agreed.v1")
                    }
                    .font(.footnote)
                }
            }
            .padding()
        }
        .task {
            meetings = await api.meetings()
        }
        .sheet(isPresented: $showSources) {
            SourcesView()
        }
        .onChange(of: pending.text, initial: true) { _, newText in
            guard let q = newText, !q.isEmpty else { return }
            question = q
            pending.text = nil
            if case .ok(let safety) = loaded {
                runAsk(safety: safety)
            }
        }
    }

    // MARK: - Result view

    @ViewBuilder
    private func resultView(safety: SafetyScreen) -> some View {
        switch askState {
        case .idle:
            EmptyView()

        case .loading:
            ProgressView("Asking...")
                .padding(.top, 8)

        case .play(let clip, let label, let sourceURL, let notice):
            VStack(alignment: .leading, spacing: 12) {
                noticeView(notice)
                playView(clip: clip, label: label, sourceURL: sourceURL)
            }

        case .silent(let message, let notice):
            VStack(alignment: .leading, spacing: 8) {
                noticeView(notice)
                Text(message)
                    .font(.body)
            }
            .padding(.top, 8)

        case .card(let card):
            VStack(alignment: .leading, spacing: 8) {
                ForEach(card.lines, id: \.self) { line in
                    noticeLine(line)
                }
                ForEach(card.links, id: \.self) { link in
                    if let url = URL(string: link) {
                        Link(link, destination: url)
                            .font(.body)
                    }
                }
                crisisSourceLine(card.lines)
                cardButton(card: card, safety: safety)
            }
            .padding(.top, 8)

        case .resting(let message, let notice):
            VStack(alignment: .leading, spacing: 12) {
                noticeView(notice)
                Text(message)
                    .font(.body)
                Button("Try again") {
                    runAskRaw(
                        q: lastQuestion,
                        meetingID: lastMeetingID,
                        notNow: false,
                        ackLabel: nil,
                        cardNotice: nil,
                        safety: safety
                    )
                }
                .buttonStyle(.bordered)
            }
            .padding(.top, 8)

        case .invalid:
            Text("Please type a question.")
                .font(.body)
                .padding(.top, 8)
        }
    }

    // MARK: - Card button

    @ViewBuilder
    private func cardButton(card: CardData, safety: SafetyScreen) -> some View {
        let lbl = card.label
        switch lbl {
        case "UNAVAILABLE":
            Button("Try again") {
                runAskRaw(
                    q: lastQuestion,
                    meetingID: lastMeetingID,
                    notNow: false,
                    ackLabel: nil,
                    cardNotice: nil,
                    safety: safety
                )
            }
            .buttonStyle(.bordered)
            .padding(.top, 4)

        case "DOSE_OR_MED_CHANGE", "IDENTITY":
            Button("Search the meetings anyway.") {
                runAskRaw(
                    q: lastQuestion,
                    meetingID: lastMeetingID,
                    notNow: true,
                    ackLabel: card.label,
                    cardNotice: NoticeData(lines: card.lines, links: card.links),
                    safety: safety
                )
            }
            .buttonStyle(.bordered)
            .padding(.top, 4)

        case "SELF_HARM", "MEDICAL_EMERGENCY":
            Button("This isn't happening right now. Search the meetings anyway.") {
                runAskRaw(
                    q: lastQuestion,
                    meetingID: lastMeetingID,
                    notNow: true,
                    ackLabel: card.label,
                    cardNotice: NoticeData(lines: card.lines, links: card.links),
                    safety: safety
                )
            }
            .buttonStyle(.bordered)
            .padding(.top, 4)

        default:
            EmptyView()
        }
    }

    // MARK: - Notice view

    @ViewBuilder
    private func noticeView(_ notice: NoticeData?) -> some View {
        if let notice = notice, !(notice.lines.isEmpty && notice.links.isEmpty) {
            VStack(alignment: .leading, spacing: 6) {
                ForEach(notice.lines, id: \.self) { line in
                    noticeLine(line)
                }
                ForEach(notice.links, id: \.self) { link in
                    if let url = URL(string: link) {
                        Link(link, destination: url)
                            .font(.body)
                    }
                }
                crisisSourceLine(notice.lines)
            }
            .padding(.bottom, 4)
        }
    }

    // MARK: - Crisis source line (App Review 1.4.1)

    @ViewBuilder
    private func crisisSourceLine(_ lines: [String]) -> some View {
        if lines.contains(where: { $0.contains("988") }) {
            Link("Source: 988 Suicide & Crisis Lifeline (988lifeline.org)", destination: MeetingSources.lifelineURL)
                .font(.footnote)
        }
    }

    // MARK: - Notice line helper (shared by card and notice view)

    @ViewBuilder
    private func noticeLine(_ line: String) -> some View {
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

    // MARK: - Play view

    @State private var playerError = false
    @State private var playerAppeared = false

    @ViewBuilder
    private func playView(clip: ClipData, label: String, sourceURL: String) -> some View {
        // A clip with a bad video_id or out-of-range timing is treated the
        // same as a player error: show the full quote but no embedded player
        // and no YouTube link (the URL cannot be trusted).
        let unsafeClip = !clipIsPlayable(clip)
        VStack(alignment: .leading, spacing: 12) {

            if playerError || unsafeClip {
                // Fallback: show message and, only for safe clips, a YouTube link
                VStack(alignment: .leading, spacing: 8) {
                    Text("The video did not load here.")
                        .font(.body)
                    if !unsafeClip {
                        let ytURL = "https://www.youtube.com/watch?v=\(clip.video_id)&t=\(Int(clip.start_second))s"
                        if let url = URL(string: ytURL) {
                            Link("Open on YouTube at this second",
                                 destination: url)
                                .font(.body)
                        }
                    }
                }
                .padding(.bottom, 4)
            } else {
                // Loading indicator -- hidden once the player view appears on screen
                if !playerAppeared {
                    ProgressView("Loading the clip...")
                }
                // 16:9 player, at least 200 pt tall
                GeometryReader { geo in
                    YouTubePlayerView(
                        videoID: clip.video_id,
                        startSecond: clip.start_second,
                        endSecond: clip.end_second,
                        onError: { playerError = true }
                    )
                    .frame(width: geo.size.width, height: max(200, geo.size.width * 9 / 16))
                }
                .aspectRatio(16 / 9, contentMode: .fit)
                .frame(minHeight: 200)
                .onAppear { playerAppeared = true }
            }

            // Words
            Text(clip.words.joined(separator: " "))
                .font(.body)

            // Source (App Review 1.4.1): who said it, where, and FDA's own record
            VStack(alignment: .leading, spacing: 6) {
                Text("Source")
                    .font(.headline)
                Text(label)
                    .font(.callout)
                Text("From a U.S. Food and Drug Administration (FDA) Patient-Focused Drug Development public meeting. FDA recorded the meeting and published the video.")
                    .font(.callout)
                    .foregroundStyle(.secondary)
                if let url = URL(string: sourceURL) {
                    Link(sourceURL.hasPrefix("https://web.archive.org/") ? "Read FDA's transcript of this meeting (archived copy)" : "Read FDA's transcript of this meeting", destination: url)
                        .font(.callout)
                }
                if let meeting = MeetingSources.source(forClipID: clip.id),
                   let video = meeting.videoURLs.first {
                    Link("Watch FDA's full video of this meeting", destination: video)
                        .font(.callout)
                }
                Button("All sources") { showSources = true }
                    .font(.callout)
            }
            .padding(12)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(.thinMaterial, in: RoundedRectangle(cornerRadius: 12))
            .accessibilityIdentifier("clipSource")

            // Remove clip link
            if let removeURL = Examples.removeClipURL(clipID: clip.id) {
                Link("Ask to remove this clip", destination: removeURL)
                    .font(.caption)
            }

            // Share this clip
            if !unsafeClip, let shareURL = Examples.shareClipURL(clipID: clip.id) {
                ShareLink("Share this clip", item: shareURL, message: Text(label))
                    .font(.caption)
            }

            // Medical advice disclaimer
            Text("Not medical advice. Talk to your own care team before you change anything.")
                .font(.caption)
                .foregroundStyle(.secondary)

            // YouTube link -- only when clip passed validation
            if !unsafeClip {
                let ytURL = "https://www.youtube.com/watch?v=\(clip.video_id)&t=\(Int(clip.start_second))s"
                if let url = URL(string: ytURL) {
                    Link("Open on YouTube at this second", destination: url)
                        .font(.caption)
                }
            }
        }
        .padding(.top, 8)
    }

    // MARK: - Ask logic

    private func runAsk(safety: SafetyScreen) {
        let q = question.trimmingCharacters(in: .whitespaces)
        guard !q.isEmpty else { return }

        lastQuestion = q
        lastMeetingID = selectedMeetingID

        // Offline safety screen first
        let safetyLabel = safety.label(for: q)
        if safetyLabel != "NONE" {
            if let card = safety.card(for: safetyLabel) {
                // Each offline card answer still takes a ticket so that any
                // in-flight network reply becomes stale.
                _ = latestOnly.next()
                askState = .card(card: CardData(
                    label: safetyLabel,
                    play: false,
                    lines: card.lines,
                    links: card.links
                ))
            }
            return
        }

        // Network ask -- take a ticket before launching the Task
        let ticket = latestOnly.next()
        askState = .loading
        playerError = false
        playerAppeared = false

        Task {
            let result = await api.ask(question: q, meetingID: selectedMeetingID)
            await MainActor.run {
                guard latestOnly.isLatest(ticket) else { return }
                applyResult(result, cardNotice: nil, safety: safety)
            }
        }
    }

    /// Re-send a saved request (from "Try again" or "Search anyway").
    private func runAskRaw(q: String, meetingID: String?, notNow: Bool, ackLabel: String?, cardNotice: NoticeData?, safety: SafetyScreen) {
        guard !q.isEmpty else { return }

        let ticket = latestOnly.next()
        askState = .loading
        playerError = false
        playerAppeared = false

        Task {
            let result = await api.ask(question: q, meetingID: meetingID, notNow: notNow, ackLabel: ackLabel)
            await MainActor.run {
                guard latestOnly.isLatest(ticket) else { return }
                applyResult(result, cardNotice: cardNotice, safety: safety)
            }
        }
    }

    /// Apply an AskResult, merging any card notice and filling crisis lines
    /// on a bare resting result so emergency lines are always visible on failure.
    private func applyResult(_ result: AskResult, cardNotice: NoticeData?, safety: SafetyScreen) {
        // Build the UNAVAILABLE CardData for crisis notice injection
        let unavailable: CardData? = {
            guard let sc = safety.card(for: "UNAVAILABLE") else { return nil }
            return CardData(label: "UNAVAILABLE", play: false, lines: sc.lines, links: sc.links)
        }()

        // Inject crisis lines on a resting result with no notice
        let enriched: AskResult
        if let u = unavailable {
            enriched = withCrisisNotice(result, unavailable: u)
        } else {
            enriched = result
        }

        switch enriched {
        case .play(let clip, let label, let src, let notice):
            let merged = mergeNotices([cardNotice, notice])
            askState = .play(clip: clip, label: label, sourceURL: src, notice: merged)
        case .silent(let msg, let notice):
            let merged = mergeNotices([cardNotice, notice])
            askState = .silent(message: msg, notice: merged)
        case .card(let card):
            askState = .card(card: card)
        case .resting(let msg, let notice):
            let merged = mergeNotices([cardNotice, notice])
            askState = .resting(message: msg, notice: merged)
        case .invalid:
            askState = .invalid
        }
    }
}

// MARK: - AskState Equatable (for disabled check)

extension AskState: Equatable {
    static func == (lhs: AskState, rhs: AskState) -> Bool {
        switch (lhs, rhs) {
        case (.loading, .loading): return true
        default: return false
        }
    }
}
