package com.stephensookra.heard

// No Android imports -- runs as a plain JVM test.

object Consent {
    const val PREF_KEY = "heard.agreed.v1"

    val title = "Before you ask"

    val paragraphs: List<String> = listOf(
        "Heard plays real patients from FDA's public meetings. It is not medical advice. Talk to your own care team before you change anything.",
        "Your question goes to Heard's server, and to IBM Granite run by OpenRouter on CoreWeave with zero data retention. Heard does not save it.",
        "Clips play in YouTube's own player. By playing a clip you agree to the YouTube Terms of Service.",
        "Heard uses YouTube API Services."
    )

    // label to URL, in iPhone order: Privacy and terms, YouTube Terms of Service,
    // Google Privacy Policy, then emergency links
    val links: List<Pair<String, String>> = listOf(
        Pair("Privacy and terms", "https://heard-voices.vercel.app/privacy"),
        Pair("YouTube Terms of Service", "https://www.youtube.com/t/terms"),
        Pair("Google Privacy Policy", "https://policies.google.com/privacy"),
        Pair("In an emergency, dial 911.", "tel:911"),
        Pair("Call 988", "tel:988"),
        Pair("Text 988", "sms:988")
    )

    val notAffiliated = "Not affiliated with or endorsed by FDA."

    val agree = "Agree and continue"
}
