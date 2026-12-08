package com.stephensookra.heard

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import java.util.Locale
import java.util.regex.Pattern

@Serializable
data class SafetyCard(
    val lines: List<String>,
    val links: List<String>
)

@Serializable
private data class NormaliseRules(
    val lowercase: Boolean = false,
    val replace: List<List<String>> = emptyList()
)

@Serializable
private data class SafetyRules(
    val normalise: NormaliseRules,
    val order: List<String>,
    val patterns: Map<String, List<String>>,
    val cards: Map<String, SafetyCard>
)

class SafetyScreen(json: String) {
    private val rules: SafetyRules = Json { ignoreUnknownKeys = true }.decodeFromString(json)

    // Pre-compile each pattern once, no flags.
    private val compiled: Map<String, List<Pattern>> = rules.patterns.mapValues { (_, pats) ->
        pats.map { Pattern.compile(it) }
    }

    private fun normalise(text: String): String {
        var t = if (rules.normalise.lowercase) text.lowercase(Locale.ROOT) else text
        // Replace Unicode line/paragraph separators and bare CR with space so
        // Android regex (.  and \s) treats them the same as Python does.
        t = t.replace('\u2028', ' ')   // LINE SEPARATOR
        t = t.replace('\u2029', ' ')   // PARAGRAPH SEPARATOR
        t = t.replace('\u0085', ' ')   // NEXT LINE
        t = t.replace('\r', ' ')       // CARRIAGE RETURN
        for (pair in rules.normalise.replace) {
            if (pair.size == 2) t = t.replace(pair[0], pair[1])
        }
        return t
    }

    fun label(text: String): String {
        val t = normalise(text)
        for (cat in rules.order) {
            val patterns = compiled[cat] ?: continue
            for (pat in patterns) {
                if (pat.matcher(t).find()) return cat
            }
        }
        return "NONE"
    }

    fun card(label: String): SafetyCard? {
        if (label == "NONE") return null
        return rules.cards[label]
    }
}
