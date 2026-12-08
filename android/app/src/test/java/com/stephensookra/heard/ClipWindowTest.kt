package com.stephensookra.heard

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ClipWindowTest {

    @Test
    fun startAt_positive() {
        assertEquals(12.5f, startAt(12.5), 0.0001f)
    }

    @Test
    fun startAt_negative_clamps_to_zero() {
        assertEquals(0f, startAt(-1.0), 0.0001f)
    }

    @Test
    fun pastEnd_before() {
        assertFalse(pastEnd(29.9f, 30.0))
    }

    @Test
    fun pastEnd_exact() {
        assertTrue(pastEnd(30.0f, 30.0))
    }

    @Test
    fun pastEnd_after() {
        assertTrue(pastEnd(31f, 30.0))
    }
}
