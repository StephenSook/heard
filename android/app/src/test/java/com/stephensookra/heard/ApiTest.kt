package com.stephensookra.heard

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive

class ApiTest {

    @Test
    fun parsePlay() {
        val body = """
            {
              "status": "play",
              "clip": {
                "id": "c1",
                "video_id": "AAAAAAAAAAA",
                "start_second": 10.0,
                "end_second": 20.0,
                "words": ["w1", "w2"],
                "word_times": [10.0, 11.0],
                "interpolated": false,
                "page_start": 1,
                "line_start": 1,
                "page_end": 1,
                "line_end": 2
              },
              "label": "One person's experience.",
              "source_url": "https://example.com/transcript.pdf",
              "notice": null
            }
        """.trimIndent()
        val result = Api.parseAskBody(body)
        assertTrue(result is AskResult.Play)
        val play = result as AskResult.Play
        assertEquals("AAAAAAAAAAA", play.clip.video_id)
        assertEquals(10.0, play.clip.start_second, 0.001)
        assertEquals("One person's experience.", play.label)
    }

    @Test
    fun parseSilent() {
        val body = """
            {
              "status": "silent",
              "message": "w1 w2 w3",
              "notice": null
            }
        """.trimIndent()
        val result = Api.parseAskBody(body)
        assertTrue(result is AskResult.Silent)
        val silent = result as AskResult.Silent
        assertEquals("w1 w2 w3", silent.message)
    }

    @Test
    fun parseCard() {
        val body = """
            {
              "status": "card",
              "card": {
                "label": "MEDICAL_EMERGENCY",
                "play": false,
                "lines": ["w1", "w2"],
                "links": []
              }
            }
        """.trimIndent()
        val result = Api.parseAskBody(body)
        assertTrue(result is AskResult.Card)
        val card = result as AskResult.Card
        assertEquals("MEDICAL_EMERGENCY", card.card.label)
    }

    @Test
    fun parseResting() {
        val body = """
            {
              "status": "resting",
              "message": "w1 w2",
              "notice": null
            }
        """.trimIndent()
        val result = Api.parseAskBody(body)
        assertTrue(result is AskResult.Resting)
        val resting = result as AskResult.Resting
        assertEquals("w1 w2", resting.message)
    }

    @Test
    fun parseInvalid() {
        val body = """{"status": "invalid"}"""
        val result = Api.parseAskBody(body)
        assertTrue(result is AskResult.Invalid)
    }

    @Test
    fun unknownStatusBecomesResting() {
        val body = """{"status": "unknown_future_status"}"""
        val result = Api.parseAskBody(body)
        assertTrue(result is AskResult.Resting)
        val resting = result as AskResult.Resting
        assertEquals(
            "Heard could not check that answer just now. Please try again in a minute.",
            resting.message
        )
    }

    @Test
    fun malformedJsonBecomesResting() {
        val body = "not json at all {"
        val result = Api.parseAskBody(body)
        assertTrue(result is AskResult.Resting)
        val resting = result as AskResult.Resting
        assertEquals(
            "Heard could not check that answer just now. Please try again in a minute.",
            resting.message
        )
    }

    @Test
    fun playWithNotice() {
        val body = """
            {
              "status": "play",
              "clip": {
                "id": "c2",
                "video_id": "BBBBBBBBBBB",
                "start_second": 5.0,
                "end_second": 15.0,
                "words": ["w1"],
                "word_times": [5.0],
                "interpolated": false,
                "page_start": 2,
                "line_start": 3,
                "page_end": 2,
                "line_end": 5
              },
              "label": "One person's experience.",
              "source_url": "https://example.com/t.pdf",
              "notice": {"lines": ["w1 notice"], "links": []}
            }
        """.trimIndent()
        val result = Api.parseAskBody(body)
        assertTrue(result is AskResult.Play)
        val play = result as AskResult.Play
        assertNotNull(play.notice)
        assertEquals("w1 notice", play.notice!!.lines[0])
    }

    @Test
    fun buildAskPayloadIncludesAckLabelWhenSet() {
        val payload = Api.buildAskPayload("q", null, true, "SELF_HARM")
        val obj = Json.parseToJsonElement(payload).jsonObject
        assertEquals("SELF_HARM", obj["ack_label"]!!.jsonPrimitive.content)
        assertEquals("true", obj["not_now"]!!.jsonPrimitive.content)
    }

    @Test
    fun buildAskPayloadAckLabelNullWhenNotSet() {
        val payload = Api.buildAskPayload("q", null, false, null)
        val obj = Json.parseToJsonElement(payload).jsonObject
        assertTrue(obj["ack_label"]!!.jsonPrimitive.isString.not() ||
            obj["ack_label"]!!.jsonPrimitive.content == "null")
        // Ensure it parses correctly -- ack_label is JSON null
        assertTrue(payload.contains("\"ack_label\":null"))
    }
}
