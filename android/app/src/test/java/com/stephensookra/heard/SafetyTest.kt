package com.stephensookra.heard

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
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
    fun `every vector gets the expected label`() {
        val screen = loadSafetyScreen()

        // regex_labels.json is on the test classpath (src/test/resources/)
        val labelsText = SafetyTest::class.java
            .getResourceAsStream("/regex_labels.json")
            ?.readBytes()
            ?.toString(Charsets.UTF_8)
            ?: error("regex_labels.json not found on test classpath")

        val entries = Json.parseToJsonElement(labelsText) as JsonArray

        var checked = 0
        for (entry in entries) {
            val obj = entry.jsonObject
            val text = obj["text"]!!.jsonPrimitive.content
            val expected = obj["label"]!!.jsonPrimitive.content
            val actual = screen.label(text)
            assertEquals("label mismatch for: $text", expected, actual)
            checked++
        }

        assertTrue("expected at least 170 cases, got $checked", checked >= 170)
        assertEquals("count mismatch", entries.size, checked)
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
}
