package com.stephensookra.heard

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class OutageTest {

    @Test
    fun unavailableCardGetsTheOutageHeading() {
        assertEquals(OUTAGE_HEADING, cardHeading("UNAVAILABLE"))
    }

    @Test
    fun crisisAndOtherCardsGetNoHeading() {
        for (label in listOf("SELF_HARM", "MEDICAL_EMERGENCY", "DOSE_OR_MED_CHANGE", "IDENTITY", "NONE")) {
            assertNull(label, cardHeading(label))
        }
    }

    @Test
    fun headingIsAsciiOnly() {
        assert(OUTAGE_HEADING.all { it.code in 32..126 }) { OUTAGE_HEADING }
    }
}
