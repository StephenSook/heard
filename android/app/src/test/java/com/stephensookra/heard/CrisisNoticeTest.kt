package com.stephensookra.heard

import org.junit.Assert.assertEquals
import org.junit.Assert.assertSame
import org.junit.Test

class CrisisNoticeTest {

    private val unavailable = CardWire(
        label = "UNAVAILABLE",
        play = false,
        lines = listOf("In an emergency, dial 911.", "Call: 988"),
        links = listOf("https://988lifeline.org/chat/")
    )

    @Test
    fun restingWithNullNoticeGainsCardLines() {
        val resting = AskResult.Resting("trouble", null)
        val result = withCrisisNotice(resting, unavailable)
        result as AskResult.Resting
        val notice = checkNotNull(result.notice) { "notice must not be null" }
        assertEquals(unavailable.lines, notice.lines)
        assertEquals(unavailable.links, notice.links)
    }

    @Test
    fun restingWithExistingNoticeIsUnchanged() {
        val existing = NoticeWire(listOf("existing"), emptyList())
        val resting = AskResult.Resting("trouble", existing)
        val result = withCrisisNotice(resting, unavailable)
        result as AskResult.Resting
        assertSame("notice must not be replaced", existing, result.notice)
    }

    @Test
    fun playResultIsUnchanged() {
        val clip = ClipWire(
            id = "c1", video_id = "AAAAAAAAAAA",
            start_second = 10.0, end_second = 20.0, words = listOf("w")
        )
        val play = AskResult.Play(clip, "label", "https://example.com", null)
        val result = withCrisisNotice(play, unavailable)
        assertSame("play result must not be altered", play, result)
    }
}
