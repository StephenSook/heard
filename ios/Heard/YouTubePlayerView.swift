import SwiftUI
import WebKit
import HeardKit

// MARK: - YouTubePlayerView

private let validVideoIDRegex = try! NSRegularExpression(pattern: "^[A-Za-z0-9_-]{11}$")

struct YouTubePlayerView: UIViewRepresentable {
    let videoID: String
    let startSecond: Double
    let endSecond: Double

    // Called when the player reports an error (onError callback).
    var onError: (() -> Void)?

    func makeCoordinator() -> Coordinator {
        Coordinator(onError: onError)
    }

    func makeUIView(context: Context) -> WKWebView {
        let range = NSRange(videoID.startIndex..., in: videoID)
        guard validVideoIDRegex.firstMatch(in: videoID, options: [], range: range) != nil else {
            // Invalid video ID -- return a plain web view that shows the fallback.
            let webView = WKWebView(frame: .zero)
            webView.backgroundColor = .black
            webView.isOpaque = true
            return webView
        }

        let config = WKWebViewConfiguration()
        config.allowsInlineMediaPlayback = true
        config.mediaTypesRequiringUserActionForPlayback = []

        let controller = WKUserContentController()
        controller.add(context.coordinator, name: "ytHandler")
        config.userContentController = controller

        let webView = WKWebView(frame: .zero, configuration: config)
        webView.scrollView.isScrollEnabled = false
        webView.backgroundColor = .black
        webView.isOpaque = true
        return webView
    }

    func updateUIView(_ webView: WKWebView, context: Context) {
        context.coordinator.onError = onError
        let range = NSRange(videoID.startIndex..., in: videoID)
        guard validVideoIDRegex.firstMatch(in: videoID, options: [], range: range) != nil else {
            // Invalid video ID -- fire onError so the caller shows the fallback.
            DispatchQueue.main.async { onError?() }
            return
        }
        // Load once; ignore subsequent SwiftUI updates so the player keeps playing.
        guard !context.coordinator.hasLoaded else { return }
        context.coordinator.hasLoaded = true
        let html = PlayerHTML.make(videoID: videoID, startSecond: startSecond, endSecond: endSecond)
        webView.loadHTMLString(html, baseURL: URL(string: "https://com.stephensookra.heard"))
    }

    static func dismantleUIView(_ webView: WKWebView, coordinator: Coordinator) {
        webView.configuration.userContentController.removeScriptMessageHandler(forName: "ytHandler")
    }

    // MARK: - Coordinator

    final class Coordinator: NSObject, WKScriptMessageHandler {
        var onError: (() -> Void)?
        var hasLoaded = false

        init(onError: (() -> Void)?) {
            self.onError = onError
        }

        func userContentController(
            _ userContentController: WKUserContentController,
            didReceive message: WKScriptMessage
        ) {
            guard let body = message.body as? [String: Any],
                  let type = body["type"] as? String,
                  type == "error" else { return }
            DispatchQueue.main.async { [weak self] in
                self?.onError?()
            }
        }
    }
}
