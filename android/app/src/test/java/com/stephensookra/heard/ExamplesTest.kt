package com.stephensookra.heard

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ExamplesTest {

    @Test
    fun threeQuestions() {
        assertEquals(3, Examples.questions.size)
    }

    @Test
    fun questionsEndWithQuestionMark() {
        for (q in Examples.questions) {
            assertTrue("Question does not end with '?': $q", q.endsWith("?"))
        }
    }

    @Test
    fun questionsAreAscii() {
        for (q in Examples.questions) {
            assertTrue("Non-ASCII in question: $q", q.all { it.code < 128 })
        }
    }

    @Test
    fun questionsMatchSwift() {
        assertEquals("How do you explain sickle cell pain to an ER doctor?", Examples.questions[0])
        assertEquals("What helps with fatigue on bad days?", Examples.questions[1])
        assertEquals("What is it like to live with Long COVID brain fog?", Examples.questions[2])
    }

    // MARK: shareClipUrl

    @Test
    fun shareClipUrlValidId() {
        val url = Examples.shareClipUrl("C26-1-2-3")
        assertNotNull(url)
        assertEquals("https://heard-voices.vercel.app/m/C26-1-2-3", url)
    }

    @Test
    fun shareClipUrlPathTraversal() {
        assertNull(Examples.shareClipUrl("../x"))
    }

    @Test
    fun shareClipUrlTwoGroupsOnly() {
        // "C26-1" has only one dash group -- not three.
        assertNull(Examples.shareClipUrl("C26-1"))
    }

    @Test
    fun shareClipUrlTrailingNewline() {
        assertNull(Examples.shareClipUrl("C26-1-1-0\n"))
    }

    @Test
    fun shareClipUrlNonAsciiDigit() {
        // U+FF10 is the fullwidth digit zero -- must be rejected.
        assertNull(Examples.shareClipUrl("C26-\uFF10-1-0"))
    }

    @Test
    fun removeClipUrlContainsTitleParam() {
        val url = Examples.removeClipUrl("C26-0012")
        assertTrue(url.contains("title=Remove%20clip%20C26-0012"))
    }

    @Test
    fun removeClipUrlContainsClipParam() {
        val url = Examples.removeClipUrl("C26-0012")
        assertTrue(url.contains("clip=C26-0012"))
    }

    @Test
    fun removeClipUrlEncodesAmpersand() {
        val url = Examples.removeClipUrl("C26&0012")
        // The clip param value must have & encoded, not raw
        val clipParam = url.substringAfter("&clip=")
        assertTrue("Raw & in clip param", !clipParam.contains("&"))
        assertTrue("Encoded & in clip param", clipParam.contains("%26"))
    }

    @Test
    fun removeClipUrlEncodesSpace() {
        val url = Examples.removeClipUrl("C26 0012")
        val clipParam = url.substringAfter("&clip=")
        assertTrue("Raw space in clip param", !clipParam.contains(" "))
        assertTrue("Encoded space in clip param", clipParam.contains("%20"))
    }

    @Test
    fun removeClipUrlTitleEncodesAmpersand() {
        val url = Examples.removeClipUrl("C26&0012")
        val titleParam = url.substringAfter("title=").substringBefore("&clip=")
        assertTrue("Raw & in title param", !titleParam.contains("&"))
        assertTrue("Encoded & in title param", titleParam.contains("%26"))
    }

    @Test
    fun removeClipUrlTitleEncodesSpace() {
        val url = Examples.removeClipUrl("C26 0012")
        val titleParam = url.substringAfter("title=").substringBefore("&clip=")
        assertTrue("Raw space in title param", !titleParam.contains(" "))
        assertTrue("Encoded space in title param", titleParam.contains("%20"))
    }
}
