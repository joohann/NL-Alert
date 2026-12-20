package nl.nlalert.tv.data

import java.io.Serializable

/**
 * A single alert to show on the TV. Built from the integration's
 * `nl_alert_new_alert` event, enriched with the monitored location so the map
 * can centre on home.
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
) : Serializable {

    /** `local`, `national` and `test` decide how urgent the banner reads. */
    val isTest: Boolean get() = type.equals("test", ignoreCase = true)
    val isLocal: Boolean get() = scope.equals("local", ignoreCase = true)

    companion object {
        const val EXTRA = "nl.nlalert.tv.ALERT"
    }
}
