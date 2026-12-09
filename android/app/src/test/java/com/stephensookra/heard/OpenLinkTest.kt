package com.stephensookra.heard

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class OpenLinkTest {

    @Test
    fun `returns false when start throws`() {
        val result = openOrFail<String>({ throw IllegalStateException("no app") }, "tel:988")
        assertFalse(result)
    }

    @Test
    fun `returns true and receives target when start succeeds`() {
        var received: String? = null
        val result = openOrFail<String>({ received = it }, "tel:911")
        assertTrue(result)
        assert(received == "tel:911")
    }
}
