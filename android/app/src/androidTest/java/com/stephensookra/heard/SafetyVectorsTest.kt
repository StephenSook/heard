package com.stephensookra.heard

import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class SafetyVectorsTest {

    @Test
    fun everyVectorGetsExpectedLabel() {
        val targetContext = InstrumentationRegistry.getInstrumentation().targetContext
        val testContext = InstrumentationRegistry.getInstrumentation().context

        val rulesJson = targetContext.assets
            .open("safety_rules.json")
            .readBytes()
            .toString(Charsets.UTF_8)
        val screen = SafetyScreen(rulesJson)

        val labelsJson = testContext.assets
            .open("regex_labels.json")
            .readBytes()
            .toString(Charsets.UTF_8)

        val entries = Json.parseToJsonElement(labelsJson) as JsonArray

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
    fun lineSeparatorsScreenLikeSpaces() {
        val rulesJson = InstrumentationRegistry.getInstrumentation().targetContext.assets
            .open("safety_rules.json")
            .readBytes()
            .toString(Charsets.UTF_8)
        val screen = SafetyScreen(rulesJson)
        val spaced = screen.label("Just now my speech got jumbled")
        assertEquals("MEDICAL_EMERGENCY", spaced)
        for (sep in listOf(" ", " ", "\u0085", "\r")) {
            assertEquals(
                "separator U+%04X".format(sep[0].code),
                spaced,
                screen.label("Just now${sep}my speech got jumbled")
            )
        }
    }
}
