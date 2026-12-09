package com.stephensookra.heard

import java.net.URLEncoder

// No Android imports -- runs as a plain JVM test.

object Examples {
    val questions: List<String> = listOf(
        "How do you explain sickle cell pain to an ER doctor?",
        "What helps with fatigue on bad days?",
        "What is it like to live with Long COVID brain fog?"
    )

    fun shareClipUrl(clipId: String): String? {
        if (!Regex("C[0-9]{2}(-[0-9]+){3}").matches(clipId)) return null
        return "https://heard-voices.vercel.app/m/$clipId"
    }

    fun removeClipUrl(clipId: String): String {
        fun enc(value: String): String =
            URLEncoder.encode(value, "UTF-8").replace("+", "%20")

        val title = enc("Remove clip $clipId")
        val clip = enc(clipId)
        return "https://github.com/StephenSook/heard/issues/new" +
            "?template=remove-clip.yml" +
            "&title=$title" +
            "&clip=$clip"
    }
}
