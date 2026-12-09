package com.stephensookra.heard

const val NO_APP_MESSAGE =
    "No app on this phone can open that. Dial 911 or 988 from any phone."

/**
 * Calls start(target). Returns true on success, false if a RuntimeException
 * is thrown (covers ActivityNotFoundException and SecurityException).
 * No android imports -- runs as a plain JVM test.
 */
fun <T> openOrFail(start: (T) -> Unit, target: T): Boolean {
    return try {
        start(target)
        true
    } catch (e: RuntimeException) {
        false
    }
}
