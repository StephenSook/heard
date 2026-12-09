package com.stephensookra.heard

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ConsentTest {

    @Test
    fun prefKeyIsAscii() {
        assertTrue(Consent.PREF_KEY.all { it.code < 128 })
    }

    @Test
    fun titleIsAscii() {
        assertTrue(Consent.title.all { it.code < 128 })
    }

    @Test
    fun paragraphsAreAscii() {
        for (p in Consent.paragraphs) {
            assertTrue("Non-ASCII in paragraph: $p", p.all { it.code < 128 })
        }
    }

    @Test
    fun paragraphsMentionNotMedicalAdvice() {
        val combined = Consent.paragraphs.joinToString(" ")
        assertTrue(combined.contains("not medical advice"))
    }

    @Test
    fun paragraphsMentionZeroDataRetention() {
        val combined = Consent.paragraphs.joinToString(" ")
        assertTrue(combined.contains("zero data retention"))
    }

    @Test
    fun paragraphsMentionYouTubeTermsOfService() {
        val combined = Consent.paragraphs.joinToString(" ")
        assertTrue(combined.contains("YouTube Terms of Service"))
    }

    @Test
    fun linksHoldExactlySixTargets() {
        assertEquals(6, Consent.links.size)
    }

    @Test
    fun linksContainPrivacy() {
        assertTrue(Consent.links.any { it.second == "https://heard-voices.vercel.app/privacy" })
    }

    @Test
    fun linksContainYouTubeTerms() {
        assertTrue(Consent.links.any { it.second == "https://www.youtube.com/t/terms" })
    }

    @Test
    fun linksContainGooglePrivacy() {
        assertTrue(Consent.links.any { it.second == "https://policies.google.com/privacy" })
    }

    @Test
    fun linksContainTel911() {
        assertTrue(Consent.links.any { it.second == "tel:911" })
    }

    @Test
    fun linksContainTel988() {
        assertTrue(Consent.links.any { it.second == "tel:988" })
    }

    @Test
    fun linksContainSms988() {
        assertTrue(Consent.links.any { it.second == "sms:988" })
    }

    @Test
    fun linksAreInIPhoneOrder() {
        val urls = Consent.links.map { it.second }
        assertEquals("https://heard-voices.vercel.app/privacy", urls[0])
        assertEquals("https://www.youtube.com/t/terms", urls[1])
        assertEquals("https://policies.google.com/privacy", urls[2])
        assertEquals("tel:911", urls[3])
        assertEquals("tel:988", urls[4])
        assertEquals("sms:988", urls[5])
    }

    @Test
    fun notAffiliatedIsAscii() {
        assertTrue(Consent.notAffiliated.all { it.code < 128 })
    }

    @Test
    fun agreeIsAscii() {
        assertTrue(Consent.agree.all { it.code < 128 })
    }
}
