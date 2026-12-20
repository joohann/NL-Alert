package nl.nlalert.tv.net

import android.os.Handler
import android.os.Looper
import nl.nlalert.tv.data.Alert
import nl.nlalert.tv.data.Prefs
import okhttp3.Call
import okhttp3.Callback
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import org.json.JSONObject
import java.io.IOException
import java.util.concurrent.TimeUnit

/**
 * One-shot reads of Home Assistant entity states over the REST API. Home
 * Assistant is the trigger (it wakes the TV and starts the app); the app only
 * reads the current alert to show it. The payload is data, never instructions.
 */
class HaRest(private val prefs: Prefs) {

    private val http = OkHttpClient.Builder()
        .connectTimeout(10, TimeUnit.SECONDS)
        .readTimeout(10, TimeUnit.SECONDS)
        .build()

    private val oauth = HaOAuth(prefs)
    private val main = Handler(Looper.getMainLooper())

    /** Read the alert sensor; build an [Alert] when one is currently active. */
    fun loadCurrentAlert(cb: (Alert?) -> Unit) {
        getState(prefs.binarySensor) { binary ->
            if (binary == null) {
                post(cb, null); return@getState
            }
            val active = binary.optString("state").equals("on", ignoreCase = true)
            if (!active) {
                post(cb, null); return@getState
            }
            val attrs = binary.optJSONObject("attributes") ?: JSONObject()
            val lat = attrs.optDouble("latitude").takeIf { !it.isNaN() }
            val lon = attrs.optDouble("longitude").takeIf { !it.isNaN() }
            val first = attrs.optJSONArray("alerts")?.optJSONObject(0)

            // Upgrade to the full message from the latest-local sensor when it is
            // there; fall back to the binary sensor's own copy.
            getState(prefs.latestSensor) { latest ->
                val latestAttrs = latest?.optJSONObject("attributes")
                val message = latestAttrs?.optStringOrNull("full_message")
                    ?: first?.optStringOrNull("message")
                    ?: "NL-Alert"
                post(cb, Alert(
                    id = first?.optStringOrNull("id") ?: latestAttrs?.optStringOrNull("id"),
                    message = message,
                    type = first?.optStringOrNull("type") ?: latestAttrs?.optStringOrNull("type"),
                    scope = "local",
                    startAt = first?.optStringOrNull("start_at")
                        ?: latestAttrs?.optStringOrNull("start_at"),
                    stopAt = first?.optStringOrNull("stop_at")
                        ?: latestAttrs?.optStringOrNull("stop_at"),
                    latitude = lat,
                    longitude = lon,
                ))
            }
        }
    }

    /** True while the alert sensor is still `on`; used to auto-dismiss. */
    fun isActive(cb: (Boolean) -> Unit) {
        getState(prefs.binarySensor) { binary ->
            post(cb, binary?.optString("state").equals("on", ignoreCase = true))
        }
    }

    private fun getState(entityId: String, cb: (JSONObject?) -> Unit) {
        if (!prefs.isConfigured || entityId.isBlank()) {
            cb(null); return
        }
        oauth.withAccessToken { token ->
            if (token == null) {
                cb(null); return@withAccessToken
            }
            requestState(entityId, token, allowRetry = true, cb)
        }
    }

    private fun requestState(
        entityId: String,
        token: String,
        allowRetry: Boolean,
        cb: (JSONObject?) -> Unit,
    ) {
        val request = Request.Builder()
            .url("${prefs.baseUrl}/api/states/$entityId")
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
                            else requestState(entityId, fresh, allowRetry = false, cb)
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
