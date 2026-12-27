package nl.nlalert.tv.util

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import java.util.TimeZone

class IsoTimeTest {

    private val noonUtc = 1_798_372_800_000L // 2026-12-27T12:00:00Z

    @Test
    fun `reads the zone in the text, not the zone of the tv`() {
        val before = TimeZone.getDefault()
        TimeZone.setDefault(TimeZone.getTimeZone("Europe/Amsterdam"))
        try {
            assertEquals(noonUtc, IsoTime.parse("2026-12-27T12:00:00Z")?.time)
            assertEquals(noonUtc, IsoTime.parse("2026-12-27T12:00:00.000Z")?.time)
            assertEquals(noonUtc, IsoTime.parse("2026-12-27T13:00:00+01:00")?.time)
            assertEquals(noonUtc, IsoTime.parse("2026-12-27T13:00:00")?.time)
        } finally {
            TimeZone.setDefault(before)
        }
    }

    @Test
    fun `gives nothing for text that is no time`() {
        assertNull(IsoTime.parse(null))
        assertNull(IsoTime.parse(""))
        assertNull(IsoTime.parse("this is certainly not a time"))
    }
}
