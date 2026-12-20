package nl.nlalert.tv.net

import android.net.Uri
import android.os.Handler
import android.os.Looper
import nl.nlalert.tv.data.Prefs
import okhttp3.Call
import okhttp3.Callback
import okhttp3.FormBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import org.json.JSONObject
import java.io.IOException
import java.util.concurrent.TimeUnit

/**
 * Home Assistant OAuth2 (IndieAuth) flow for a device with no browser of its
 * own. The phone does the login against HA; HA redirects to a tiny server that
 * runs on the TV ([PairingServer]), which hands us the authorization code. We
 * exchange it here for a long-lived refresh token plus short access tokens, so
 * the TV never stores a hand-typed token.
 */
class HaOAuth(private val prefs: Prefs) {

    private val http = OkHttpClient.Builder()
        .connectTimeout(10, TimeUnit.SECONDS)
        .readTimeout(10, TimeUnit.SECONDS)
        .build()

    private val main = Handler(Looper.getMainLooper())

    /** Exchange the authorization code for tokens; persists them on success. */
    fun exchangeCode(code: String, clientId: String, cb: (ok: Boolean) -> Unit) {
        val body = FormBody.Builder()
            .add("grant_type", "authorization_code")
            .add("code", code)
            .add("client_id", clientId)
            .build()
        post("/auth/token", body) { json, _ ->
            val access = json?.optStringOrNull("access_token")
            val refresh = json?.optStringOrNull("refresh_token")
            if (access != null && refresh != null) {
                prefs.clientId = clientId
                prefs.saveTokens(access, refresh, json.optLong("expires_in", 1800L))
                main.post { cb(true) }
            } else {
                main.post { cb(false) }
            }
        }
    }

    /**
     * Return a valid access token, refreshing first when the current one is
     * stale. The stored pairing is dropped **only** when Home Assistant actually
     * rejects the refresh token (it was revoked). A transient failure (HA down,
     * network hiccup, timeout, 5xx) keeps the tokens and just returns `null`, so
     * the pairing survives and the next attempt can succeed.
     */
    fun withAccessToken(cb: (token: String?) -> Unit) {
        val fresh = prefs.accessToken.isNotBlank() &&
            System.currentTimeMillis() < prefs.accessExpiry - 60_000L
        if (fresh) {
            cb(prefs.accessToken); return
        }
        if (prefs.refreshToken.isBlank() || prefs.clientId.isBlank()) {
            cb(null); return
        }
        val body = FormBody.Builder()
            .add("grant_type", "refresh_token")
            .add("refresh_token", prefs.refreshToken)
            .add("client_id", prefs.clientId)
            .build()
        post("/auth/token", body) { json, rejected ->
            val access = json?.optStringOrNull("access_token")
            if (access != null) {
                prefs.saveTokens(access, null, json.optLong("expires_in", 1800L))
                cb(access)
            } else {
                // Only forget the pairing when HA truly revoked the token; keep it
                // on a transient failure so one network hiccup never un-pairs the TV.
                if (rejected) prefs.clearTokens()
                cb(null)
            }
        }
    }

    private fun post(path: String, body: FormBody, cb: (json: JSONObject?, rejected: Boolean) -> Unit) {
        val base = prefs.baseUrl
        if (base.isBlank()) {
            cb(null, false); return
        }
        val request = Request.Builder().url("$base$path").post(body).build()
        http.newCall(request).enqueue(object : Callback {
            override fun onFailure(call: Call, e: IOException) = cb(null, false)
            override fun onResponse(call: Call, response: Response) {
                val code: Int
                val text: String?
                response.use {
                    code = it.code
                    text = it.body?.string()
                }
                val json = text?.let { runCatching { JSONObject(it) }.getOrNull() }
                when {
                    code in 200..299 && json != null -> cb(json, false)
                    isAuthRejection(code, json) -> cb(null, true)
                    else -> cb(null, false) // transient: keep the pairing, retry later
                }
            }
        })
    }

    /** True only when HA definitively rejects the credential, not for 5xx/timeouts. */
    private fun isAuthRejection(code: Int, json: JSONObject?): Boolean {
        if (code == 401 || code == 403) return true
        if (code == 400) {
            val err = json?.optString("error").orEmpty()
            return err in setOf("invalid_grant", "invalid_client", "unauthorized_client", "access_denied")
        }
        return false
    }

    private fun JSONObject.optStringOrNull(key: String): String? =
        if (isNull(key)) null else optString(key).ifBlank { null }

    companion object {
        /** Build the HA authorize URL the QR encodes. */
        fun authorizeUrl(baseUrl: String, clientId: String, redirectUri: String, state: String): String =
            Uri.parse("$baseUrl/auth/authorize").buildUpon()
                .appendQueryParameter("response_type", "code")
                .appendQueryParameter("client_id", clientId)
                .appendQueryParameter("redirect_uri", redirectUri)
                .appendQueryParameter("state", state)
                .build()
                .toString()
    }
}
