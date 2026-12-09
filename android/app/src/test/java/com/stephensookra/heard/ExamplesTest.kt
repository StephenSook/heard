package com.stephensookra.heard

import org.junit.Assert.assertEquals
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
