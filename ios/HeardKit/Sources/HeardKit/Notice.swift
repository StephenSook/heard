import Foundation

// MARK: - mergeNotices

/// Merges NoticeData values (nil entries are skipped) into one NoticeData,
/// deduplicating lines and links in order. Returns nil when both lists
/// end empty. Mirrors mergeNotice in web/lib/highlight.mjs.
public func mergeNotices(_ notices: [NoticeData?]) -> NoticeData? {
    var lines: [String] = []
    var links: [String] = []
    var seenLines: Set<String> = []
    var seenLinks: Set<String> = []
    for n in notices {
        guard let n = n else { continue }
        for line in n.lines {
            if !seenLines.contains(line) {
                seenLines.insert(line)
                lines.append(line)
            }
        }
        for link in n.links {
            if !seenLinks.contains(link) {
                seenLinks.insert(link)
                links.append(link)
            }
        }
    }
    if lines.isEmpty && links.isEmpty { return nil }
    return NoticeData(lines: lines, links: links)
}
