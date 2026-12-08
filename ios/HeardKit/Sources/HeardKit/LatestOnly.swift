import Foundation

// MARK: - LatestOnly

/// Issues monotonically-increasing tickets. Only the most recently issued
/// ticket is "latest"; all earlier tickets are stale and should be discarded.
public final class LatestOnly: @unchecked Sendable {
    private let lock = NSLock()
    private var counter: Int = 0

    public init() {}

    /// Issue a new ticket. After this call every previous ticket is stale.
    public func next() -> Int {
        lock.lock()
        defer { lock.unlock() }
        counter += 1
        return counter
    }

    /// Returns true only when `ticket` equals the most recently issued ticket.
    public func isLatest(_ ticket: Int) -> Bool {
        lock.lock()
        defer { lock.unlock() }
        return ticket == counter
    }
}
