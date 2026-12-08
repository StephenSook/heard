package com.stephensookra.heard

import java.util.concurrent.atomic.AtomicInteger

/** Issues monotonically-increasing tickets. Only the most recently issued
 *  ticket is "latest", so a reply carrying an older ticket is stale. */
class LatestOnly {
    private val counter = AtomicInteger(0)

    /** Advance the counter and return the new ticket number. */
    fun next(): Int = counter.incrementAndGet()

    /** Return true only if [n] equals the current (latest) ticket. */
    fun isLatest(n: Int): Boolean = counter.get() == n
}
