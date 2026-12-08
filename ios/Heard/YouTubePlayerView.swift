import SwiftUI
import WebKit

// MARK: - YouTubePlayerView

private let validVideoIDRegex = try! NSRegularExpression(pattern: "^[A-Za-z0-9_-]{11}$")

struct YouTubePlayerView: UIViewRepresentable {
    let videoID: String
    let startSecond: Double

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
        let seekTo = max(0, startSecond - 0.7)
        let html = makeHTML(videoID: videoID, seekTo: seekTo)
        webView.loadHTMLString(html, baseURL: URL(string: "https://com.stephensookra.heard"))
    }

    static func dismantleUIView(_ webView: WKWebView, coordinator: Coordinator) {
        webView.configuration.userContentController.removeScriptMessageHandler(forName: "ytHandler")
    }

    // MARK: - HTML

    private func makeHTML(videoID: String, seekTo: Double) -> String {
        """
        <!DOCTYPE html>
        <html>
        <head>
        <meta name="viewport" content="width=device-width, initial-scale=1, shrink-to-fit=no">
        <style>
        * { margin:0; padding:0; box-sizing:border-box; }
        html, body { width:100%; height:100%; background:#000; }
        #player { width:100%; height:100%; }
        </style>
        </head>
        <body>
        <div id="player"></div>
        <script>
        var tag = document.createElement('script');
        tag.src = 'https://www.youtube.com/iframe_api';
        document.head.appendChild(tag);
        var player;
        function onYouTubeIframeAPIReady() {
            player = new YT.Player('player', {
                playerVars: {
                    controls: 1,
                    playsinline: 1,
                    rel: 0,
                    origin: 'https://com.stephensookra.heard'
                },
                events: {
                    onReady: function(e) {
                        player.cueVideoById({ videoId: '\(videoID)' });
                        player.seekTo(\(seekTo), true);
                        player.playVideo();
                    },
                    onError: function(e) {
                        window.webkit.messageHandlers.ytHandler.postMessage({ type: 'error', code: e.data });
                    }
                }
            });
        }
        </script>
        </body>
        </html>
        """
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
