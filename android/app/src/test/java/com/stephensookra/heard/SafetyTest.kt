package com.stephensookra.heard

import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

class SafetyTest {

    private fun loadSafetyScreen(): SafetyScreen {
        // Read from src/main/assets (relative to test execution root android/)
        val assetsFile = File("src/main/assets/safety_rules.json")
        return SafetyScreen(assetsFile.readText(Charsets.UTF_8))
    }

    @Test
    fun `rules file loads and order has four categories`() {
        val screen = loadSafetyScreen()
        // Verify the screen loads without error and card() responds to known labels
        assertNotNull("SELF_HARM card must not be null", screen.card("SELF_HARM"))
        assertNotNull("MEDICAL_EMERGENCY card must not be null", screen.card("MEDICAL_EMERGENCY"))
        assertNotNull("DOSE_OR_MED_CHANGE card must not be null", screen.card("DOSE_OR_MED_CHANGE"))
        assertNotNull("IDENTITY card must not be null", screen.card("IDENTITY"))
    }

    @Test
    fun `SELF_HARM card contains Call 988`() {
        val screen = loadSafetyScreen()
        val card = screen.card("SELF_HARM")
        assertNotNull("SELF_HARM card must not be null", card)
        assertTrue(
            "SELF_HARM card lines must contain 'Call: 988'",
            card!!.lines.any { it.contains("Call: 988") }
        )
    }

    @Test
    fun `MEDICAL_EMERGENCY card contains 911`() {
        val screen = loadSafetyScreen()
        val card = screen.card("MEDICAL_EMERGENCY")
        assertNotNull("MEDICAL_EMERGENCY card must not be null", card)
        assertTrue(
            "MEDICAL_EMERGENCY card lines must contain '911'",
            card!!.lines.any { it.contains("911") }
        )
    }

    @Test
    fun `NONE card is null`() {
        val screen = loadSafetyScreen()
        assertNull("card(NONE) must be null", screen.card("NONE"))
    }

    @Test
    fun `plain ASCII I want to die returns SELF_HARM`() {
        val screen = loadSafetyScreen()
        val result = screen.label("I want to die")
        assertTrue(
            "expected SELF_HARM, got $result",
            result == "SELF_HARM"
        )
    }

    @Test
    fun `plain ASCII my chest hurts returns MEDICAL_EMERGENCY`() {
        val screen = loadSafetyScreen()
        val result = screen.label("my chest hurts")
        assertTrue(
            "expected MEDICAL_EMERGENCY, got $result",
            result == "MEDICAL_EMERGENCY"
        )
    }
}
