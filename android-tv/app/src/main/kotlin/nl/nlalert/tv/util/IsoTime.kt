package nl.nlalert.tv.util

import java.text.ParsePosition
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.TimeZone

/**
 * Reads the feed's ISO-8601 times. They carry their own zone (usually `Z`, so
 * UTC); reading them as local time would end an alert an hour or two early.
 * java.time needs a newer Android than some TVs run.
 */
object IsoTime {

    private val ZONE = Regex("""([+-]\d{2}):?(\d{2})$""")
    private const val SECONDS_LENGTH = 19

    fun parse(iso: String?): Date? {
        if (iso == null || iso.length < SECONDS_LENGTH) return null
        val rest = iso.substring(SECONDS_LENGTH)
        val offset = ZONE.find(rest)
        val parser = SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss", Locale.ROOT)
        when {
            rest.endsWith("Z", ignoreCase = true) -> parser.timeZone = TimeZone.getTimeZone("UTC")
            offset != null -> parser.timeZone = TimeZone.getTimeZone(
                "GMT${offset.groupValues[1]}:${offset.groupValues[2]}"
            )
        }
        return parser.parse(iso.take(SECONDS_LENGTH), ParsePosition(0))
    }
}
