package nl.nlalert.tv.data

import java.io.Serializable

/**
 * A single alert to show on the TV, as the integration hands it over, including
 * the monitored location so the map can centre on home.
 */
data class Alert(
    val id: String?,
    val message: String,
    val type: String?,
    val scope: String?,
    val startAt: String?,
    val stopAt: String?,
    val latitude: Double?,
    val longitude: Double?,
    /** Never play the alarm, whatever the TV's own sound setting says. */
    val silent: Boolean = false,
    /** Close after this many seconds, without asking Home Assistant again. */
    val seconds: Long? = null,
) : Serializable {

    /** `local`, `national` and `test` decide how urgent the banner reads. */
    val isTest: Boolean get() = type.equals("test", ignoreCase = true)
    val isLocal: Boolean get() = scope.equals("local", ignoreCase = true)

    companion object {
        const val EXTRA = "nl.nlalert.tv.ALERT"
        const val PREVIEW_ID = "preview"
    }
}
