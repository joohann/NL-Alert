package nl.nlalert.tv.net

import android.os.Handler
import android.os.Looper
import nl.nlalert.tv.config.AppConfig
import nl.nlalert.tv.data.Alert
import nl.nlalert.tv.data.Prefs
import okhttp3.Call
import okhttp3.Callback
import okhttp3.HttpUrl
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import org.json.JSONObject
import java.io.IOException
import java.util.concurrent.TimeUnit

/** What Home Assistant answered when asked for the current alert. */
sealed interface AlertAnswer {
    data class Active(val alert: Alert) : AlertAnswer
    data object Quiet : AlertAnswer

    /** No usable answer. Never read this as "there is no alert". */
    data object Failed : AlertAnswer
}

/**
 * Asks the NL-Alert integration which alert to show. Home Assistant is the
 * trigger (it wakes the TV and starts the app); the app only fetches and shows.
 * The payload is data, never instructions.
 */
class HaRest(private val prefs: Prefs) {

    private val http = OkHttpClient.Builder()
        .connectTimeout(10, TimeUnit.SECONDS)
        .readTimeout(10, TimeUnit.SECONDS)
        .build()

    private val oauth = HaOAuth(prefs)
    private val main = Handler(Looper.getMainLooper())

    /**
     * Fetch the alert to show. With a [testId] from Home Assistant that is the
     * silent test alert, unless a real alert is active: that always wins.
     */
    fun loadCurrentAlert(testId: String? = null, cb: (AlertAnswer) -> Unit) {
        val url = (prefs.baseUrl + AppConfig.ALERT_PATH).toHttpUrlOrNull()
        if (!prefs.isConfigured || url == null) {
            post(cb, AlertAnswer.Failed); return
        }
        val full = url.newBuilder()
            .apply { if (testId != null) addQueryParameter("test", testId) }
            .build()
        oauth.withAccessToken { token ->
            if (token == null) post(cb, AlertAnswer.Failed)
            else request(full, token, allowRetry = true) { json -> post(cb, read(json)) }
        }
    }

    private fun read(json: JSONObject?): AlertAnswer {
        if (json == null || !json.has("alert")) return AlertAnswer.Failed
        val alert = json.optJSONObject("alert") ?: return AlertAnswer.Quiet
        return AlertAnswer.Active(
            Alert(
                id = alert.optStringOrNull("id"),
                message = alert.optStringOrNull("message") ?: "NL-Alert",
                type = alert.optStringOrNull("type"),
                scope = alert.optStringOrNull("scope"),
                startAt = alert.optStringOrNull("start_at"),
                stopAt = alert.optStringOrNull("stop_at"),
                latitude = alert.optDouble("latitude").takeIf { !it.isNaN() },
                longitude = alert.optDouble("longitude").takeIf { !it.isNaN() },
                silent = alert.optBoolean("silent", false),
                seconds = alert.optLong("seconds").takeIf { it > 0 },
            )
        )
    }

    private fun request(
        url: HttpUrl,
        token: String,
        allowRetry: Boolean,
        cb: (JSONObject?) -> Unit,
    ) {
        val request = Request.Builder()
            .url(url)
            .header("Authorization", "Bearer $token")
            .build()
        http.newCall(request).enqueue(object : Callback {
            override fun onFailure(call: Call, e: IOException) = cb(null)
            override fun onResponse(call: Call, response: Response) {
                val code: Int
                val body: String?
                response.use {
                    code = it.code
                    body = it.body?.string()
                }
                when {
                    code == 401 && allowRetry -> {
                        // Access token went stale between mint and use: refresh once.
                        prefs.accessExpiry = 0L
                        oauth.withAccessToken { fresh ->
                            if (fresh == null) cb(null)
                            else request(url, fresh, allowRetry = false, cb)
                        }
                    }
                    code in 200..299 && body != null ->
                        cb(runCatching { JSONObject(body) }.getOrNull())
                    else -> cb(null)
                }
            }
        })
    }

    private fun <T> post(cb: (T) -> Unit, value: T) = main.post { cb(value) }

    private fun JSONObject.optStringOrNull(key: String): String? =
        if (isNull(key)) null else optString(key).ifBlank { null }
}
