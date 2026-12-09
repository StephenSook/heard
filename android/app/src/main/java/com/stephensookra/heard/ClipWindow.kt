package com.stephensookra.heard

private val VIDEO_ID_RE = Regex("^[A-Za-z0-9_-]{11}$")

fun clipOk(clip: ClipWire): Boolean =
    VIDEO_ID_RE.matches(clip.video_id) &&
        clip.start_second.isFinite() &&
        clip.end_second.isFinite() &&
        clip.start_second >= 0.0 &&
        clip.start_second < clip.end_second &&
        clip.end_second <= 86400.0

fun startAt(startSecond: Double): Float = maxOf(startSecond.toFloat(), 0f)

fun pastEnd(second: Float, endSecond: Double): Boolean = second >= endSecond.toFloat()
