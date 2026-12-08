package com.stephensookra.heard

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class LatestOnlyTest {

    @Test
    fun firstTicketIsNotLatestAfterSecond() {
        val lo = LatestOnly()
        val first = lo.next()
        lo.next()
        assertFalse("first ticket must not be latest after second is issued", lo.isLatest(first))
    }

    @Test
    fun secondTicketIsLatest() {
        val lo = LatestOnly()
        lo.next()
        val second = lo.next()
        assertTrue("second ticket must be latest", lo.isLatest(second))
    }
}
