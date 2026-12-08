// MARK: - PlayerHTML

public enum PlayerHTML {
    /// Returns the HTML string for a YouTube iframe player that plays only
    /// the clip from startSecond to endSecond using loadVideoById.
    public static func make(videoID: String, startSecond: Double, endSecond: Double) -> String {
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
                videoId: '\(videoID)',
                playerVars: {
                    controls: 1,
                    playsinline: 1,
                    rel: 0,
                    origin: 'https://com.stephensookra.heard'
                },
                events: {
                    onReady: function(e) {
                        player.loadVideoById({ videoId: '\(videoID)', startSeconds: \(startSecond), endSeconds: \(endSecond) });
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
}
