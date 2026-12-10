package com.stephensookra.heard

// Shown above an UNAVAILABLE card, so a normal question that got crisis lines
// says why. Same words as web/lib/outage.mjs (a Python test keeps them equal).
const val OUTAGE_HEADING =
    "Heard can't check questions right now, so it isn't playing any clips. If you need help now:"

/** The heading shown above a card, or null. Only the UNAVAILABLE card gets one. */
fun cardHeading(label: String): String? = if (label == "UNAVAILABLE") OUTAGE_HEADING else null
