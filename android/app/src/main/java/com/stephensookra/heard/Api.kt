package com.stephensookra.heard

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonPrimitive
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.URL

private val json = Json { ignoreUnknownKeys = true }

private const val BASE_URL = "https://heard-voices.vercel.app"
private const val RESTING_MESSAGE =
    "Heard could not check that answer just now. Please try again in a minute."

// ---------------------------------------------------------------------------
// Wire types
// ---------------------------------------------------------------------------

@Serializable
data class MeetingInfo(
    val meeting_id: String,
    val condition: String,
    val date: String
)

@Serializable
data class MeetingsResponse(
    val meetings: List<MeetingInfo>
)

@Serializable
data class NoticeWire(
    val lines: List<String>,
    val links: List<String>
)

@Serializable
data class ClipWire(
    val id: String,
    val video_id: String,
    val start_second: Double,
    val end_second: Double,
    val words: List<String>,
    val word_times: List<Double?> = emptyList(),
    val interpolated: Boolean = false,
    val page_start: Int = 0,
    val line_start: Int = 0,
    val page_end: Int = 0,
    val line_end: Int = 0
)

@Serializable
data class CardWire(
    val label: String,
    val play: Boolean = false,
    val lines: List<String>,
    val links: List<String>
)

// ---------------------------------------------------------------------------
// Sealed result
// ---------------------------------------------------------------------------

sealed class AskResult {
    data class Play(
        val clip: ClipWire,
        val label: String,
        val source_url: String,
        val notice: NoticeWire?
    ) : AskResult()

    data class Silent(
        val message: String,
        val notice: NoticeWire?
    ) : AskResult()

    data class Card(
        val card: CardWire
    ) : AskResult()

    data class Resting(
        val message: String,
        val notice: NoticeWire?
    ) : AskResult()

    object Invalid : AskResult()
}

// ---------------------------------------------------------------------------
// Crisis notice helper
// ---------------------------------------------------------------------------

/**
 * If [result] is a [AskResult.Resting] with a null notice, return a copy with
 * the UNAVAILABLE card's lines and links as its notice.
 * All other results (or a resting result that already has a notice) are
 * returned unchanged.
 */
fun withCrisisNotice(result: AskResult, unavailable: CardWire): AskResult {
    if (result !is AskResult.Resting) return result
    if (result.notice != null) return result
    return result.copy(notice = NoticeWire(unavailable.lines, unavailable.links))
}

// ---------------------------------------------------------------------------
// API client
// ---------------------------------------------------------------------------

object Api {

    suspend fun fetchMeetings(): List<MeetingInfo> = withContext(Dispatchers.IO) {
        try {
            val conn = openGet("$BASE_URL/api/meetings")
            val body = conn.inputStream.bufferedReader().readText()
            conn.disconnect()
            json.decodeFromString<MeetingsResponse>(body).meetings
        } catch (_: Exception) {
            emptyList()
        }
    }

    internal fun buildAskPayload(
        question: String,
        meetingId: String?,
        notNow: Boolean,
        ackLabel: String?
    ): String = buildString {
        append("{")
        append("\"question\":${jsonString(question)}")
        append(",\"meeting_id\":")
        if (meetingId == null) append("null") else append(jsonString(meetingId))
        append(",\"not_now\":$notNow")
        append(",\"ack_label\":")
        if (ackLabel == null) append("null") else append(jsonString(ackLabel))
        append("}")
    }

    suspend fun ask(
        question: String,
        meetingId: String?,
        notNow: Boolean = false,
        ackLabel: String? = null
    ): AskResult = withContext(Dispatchers.IO) {
        try {
            val payload = buildAskPayload(question, meetingId, notNow, ackLabel)

            val conn = openPost("$BASE_URL/api/ask", payload)
            val statusCode = conn.responseCode
            val body = if (statusCode < 400) {
                conn.inputStream.bufferedReader().readText()
            } else {
                conn.errorStream?.bufferedReader()?.readText() ?: ""
            }
            conn.disconnect()

            parseAskBody(body)
        } catch (_: Exception) {
            AskResult.Resting(RESTING_MESSAGE, null)
        }
    }

    internal fun parseAskBody(body: String): AskResult {
        return try {
            val obj = json.decodeFromString<JsonObject>(body)
            when (obj["status"]?.jsonPrimitive?.content) {
                "play" -> json.decodeFromString<PlayResponse>(body).let {
                    AskResult.Play(it.clip, it.label, it.source_url, it.notice)
                }
                "silent" -> json.decodeFromString<SilentResponse>(body).let {
                    AskResult.Silent(it.message, it.notice)
                }
                "card" -> json.decodeFromString<CardResponse>(body).let {
                    AskResult.Card(it.card)
                }
                "resting" -> json.decodeFromString<RestingResponse>(body).let {
                    AskResult.Resting(it.message, it.notice)
                }
                "invalid" -> AskResult.Invalid
                else -> AskResult.Resting(RESTING_MESSAGE, null)
            }
        } catch (_: Exception) {
            AskResult.Resting(RESTING_MESSAGE, null)
        }
    }

    private fun openGet(url: String): HttpURLConnection {
        val conn = URL(url).openConnection() as HttpURLConnection
        conn.connectTimeout = 30_000
        conn.readTimeout = 30_000
        conn.requestMethod = "GET"
        return conn
    }

    private fun openPost(url: String, body: String): HttpURLConnection {
        val conn = URL(url).openConnection() as HttpURLConnection
        conn.connectTimeout = 30_000
        conn.readTimeout = 30_000
        conn.requestMethod = "POST"
        conn.doOutput = true
        conn.setRequestProperty("Content-Type", "application/json; charset=utf-8")
        OutputStreamWriter(conn.outputStream, Charsets.UTF_8).use { it.write(body) }
        return conn
    }

    private fun jsonString(s: String): String =
        "\"" + s.replace("\\", "\\\\").replace("\"", "\\\"")
            .replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t") + "\""
}

// ---------------------------------------------------------------------------
// Private response wrappers
// ---------------------------------------------------------------------------

@Serializable
private data class PlayResponse(
    val clip: ClipWire,
    val label: String,
    val source_url: String,
    val notice: NoticeWire? = null
)

@Serializable
private data class SilentResponse(
    val message: String,
    val notice: NoticeWire? = null
)

@Serializable
private data class CardResponse(
    val card: CardWire
)

@Serializable
private data class RestingResponse(
    val message: String,
    val notice: NoticeWire? = null
)
