package com.stephensookra.heard

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ClipWindowTest {

    private fun clip(
        videoId: String = "dQw4w9WgXcQ",
        start: Double = 10.0,
        end: Double = 20.0
    ) = ClipWire(id = "x", video_id = videoId, start_second = start, end_second = end, words = emptyList())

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

    // clipOk tests

    @Test
    fun clipOk_good() {
        assertTrue(clipOk(clip()))
    }

    @Test
    fun clipOk_bad_video_id() {
        assertFalse(clipOk(clip(videoId = "short")))
    }

    @Test
    fun clipOk_nan_start() {
        assertFalse(clipOk(clip(start = Double.NaN)))
    }

    @Test
    fun clipOk_infinite_end() {
        assertFalse(clipOk(clip(end = Double.POSITIVE_INFINITY)))
    }

    @Test
    fun clipOk_negative_start() {
        assertFalse(clipOk(clip(start = -1.0, end = 10.0)))
    }

    @Test
    fun clipOk_start_equal_to_end() {
        assertFalse(clipOk(clip(start = 10.0, end = 10.0)))
    }

    @Test
    fun clipOk_start_after_end() {
        assertFalse(clipOk(clip(start = 20.0, end = 10.0)))
    }

    @Test
    fun clipOk_end_above_86400() {
        assertFalse(clipOk(clip(start = 10.0, end = 86401.0)))
    }
}
