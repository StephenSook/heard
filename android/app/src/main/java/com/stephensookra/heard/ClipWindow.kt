package com.stephensookra.heard

fun startAt(startSecond: Double): Float = maxOf(startSecond.toFloat(), 0f)

fun pastEnd(second: Float, endSecond: Double): Boolean = second >= endSecond.toFloat()
