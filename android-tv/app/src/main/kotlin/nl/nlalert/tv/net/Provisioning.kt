package nl.nlalert.tv.net

import android.content.Context
import nl.nlalert.tv.data.Prefs
import org.json.JSONObject
import java.io.File

/**
 * Pair the TV with Home Assistant without the on-screen QR flow.
 *
 * During install Home Assistant already has an authorised ADB shell to the TV,
 * so it drops a `provision.json` straight into the app's private files dir
 * (via `run-as`, reachable only from that shell on a debuggable build, so no
 * exported component is ever open to other apps). On the next launch we import
 * it and delete it. The QR onboarding in [nl.nlalert.tv.ui.OnboardActivity]
 * stays as the manual fallback.
 *
 * The file holds the base URL, the OAuth client id the refresh token is tied to,
 * and the tokens themselves -- nothing the QR flow would not also store. The
 * disclaimer is still acknowledged once on the TV (see MainActivity); importing
 * tokens does not acknowledge it.
 */
object Provisioning {

    const val FILE_NAME = "provision.json"

    /**
     * Import a dropped provisioning file when present. Returns true when it
     * configured (or re-configured) the pairing. The file is always removed,
     * so a half-written or malformed drop never lingers.
     */
    fun importIfPresent(context: Context, prefs: Prefs): Boolean {
        val file = File(context.filesDir, FILE_NAME)
        if (!file.exists()) return false
        val imported = runCatching {
            val json = JSONObject(file.readText())
            val baseUrl = json.optString("base_url").trim().trimEnd('/')
            val clientId = json.optString("client_id").trim()
            val refresh = json.optString("refresh_token").trim()
            if (baseUrl.isBlank() || clientId.isBlank() || refresh.isBlank()) {
                return@runCatching false
            }
            prefs.baseUrl = baseUrl
            prefs.clientId = clientId
            prefs.serverName = json.optString("server_name").trim()
            val access = json.optString("access_token").trim()
            if (access.isNotBlank()) {
                prefs.saveTokens(access, refresh, json.optLong("expires_in", 1800L))
            } else {
                // No access token supplied: store the refresh token so the app
                // mints its own access token on first use.
                prefs.refreshToken = refresh
            }
            true
        }.getOrDefault(false)
        file.delete()
        return imported
    }
}
