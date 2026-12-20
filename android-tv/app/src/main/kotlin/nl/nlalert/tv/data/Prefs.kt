package nl.nlalert.tv.data

import android.content.Context
import androidx.core.content.edit
import nl.nlalert.tv.config.AppConfig

/**
 * Thin typed wrapper over SharedPreferences. The app pairs with Home Assistant
 * over OAuth (the TV never stores a hand-typed long-lived token): we keep the
 * discovered base URL, the OAuth client id used at pairing, and the refresh plus
 * short-lived access token.
 */
class Prefs(context: Context) {

    private val sp = context.applicationContext
        .getSharedPreferences("nl_alert_tv", Context.MODE_PRIVATE)

    /** Base URL of the Home Assistant instance, e.g. http://192.168.0.200. */
    var baseUrl: String
        get() = sp.getString(KEY_BASE_URL, "").orEmpty()
        set(v) = sp.edit { putString(KEY_BASE_URL, v.trim().trimEnd('/')) }

    /** Friendly instance name from the mDNS record, for display only. */
    var serverName: String
        get() = sp.getString(KEY_SERVER_NAME, "").orEmpty()
        set(v) = sp.edit { putString(KEY_SERVER_NAME, v.trim()) }

    /** OAuth client id (the local callback origin) used at pairing time. HA ties
     *  the refresh token to it, so refreshing must reuse exactly this value. */
    var clientId: String
        get() = sp.getString(KEY_CLIENT_ID, "").orEmpty()
        set(v) = sp.edit { putString(KEY_CLIENT_ID, v.trim()) }

    var accessToken: String
        get() = sp.getString(KEY_ACCESS, "").orEmpty()
        set(v) = sp.edit { putString(KEY_ACCESS, v.trim()) }

    var refreshToken: String
        get() = sp.getString(KEY_REFRESH, "").orEmpty()
        set(v) = sp.edit { putString(KEY_REFRESH, v.trim()) }

    /** Epoch millis after which the access token must be refreshed. */
    var accessExpiry: Long
        get() = sp.getLong(KEY_EXPIRY, 0L)
        set(v) = sp.edit { putLong(KEY_EXPIRY, v) }

    var binarySensor: String
        get() = sp.getString(KEY_BINARY_SENSOR, AppConfig.DEFAULT_BINARY_SENSOR)
            ?.ifBlank { AppConfig.DEFAULT_BINARY_SENSOR } ?: AppConfig.DEFAULT_BINARY_SENSOR
        set(v) = sp.edit { putString(KEY_BINARY_SENSOR, v.trim()) }

    var latestSensor: String
        get() = sp.getString(KEY_LATEST_SENSOR, AppConfig.DEFAULT_LATEST_SENSOR)
            ?.ifBlank { AppConfig.DEFAULT_LATEST_SENSOR } ?: AppConfig.DEFAULT_LATEST_SENSOR
        set(v) = sp.edit { putString(KEY_LATEST_SENSOR, v.trim()) }

    /** Play an alarm sound through the TV while an alert is on screen. */
    var soundEnabled: Boolean
        get() = sp.getBoolean(KEY_SOUND, true)
        set(v) = sp.edit { putBoolean(KEY_SOUND, v) }

    /** Show a live OpenStreetMap of the monitored location on the alert screen. */
    var mapEnabled: Boolean
        get() = sp.getBoolean(KEY_MAP, true)
        set(v) = sp.edit { putBoolean(KEY_MAP, v) }

    /** Whether the user has acknowledged the disclaimer; shown once before the
     *  first pairing, and re-readable from settings. */
    var disclaimerAccepted: Boolean
        get() = sp.getBoolean(KEY_DISCLAIMER, false)
        set(v) = sp.edit { putBoolean(KEY_DISCLAIMER, v) }

    /** Paired once we have a base URL and a refresh token to mint access tokens. */
    val isConfigured: Boolean
        get() = baseUrl.isNotBlank() && refreshToken.isNotBlank()

    /** Store the tokens from a successful OAuth exchange or refresh. */
    fun saveTokens(access: String, refresh: String?, expiresInSeconds: Long) {
        sp.edit {
            putString(KEY_ACCESS, access.trim())
            if (!refresh.isNullOrBlank()) putString(KEY_REFRESH, refresh.trim())
            putLong(KEY_EXPIRY, System.currentTimeMillis() + expiresInSeconds * 1000L)
        }
    }

    /** Drop all auth state (failed refresh, or user unpaired). */
    fun clearTokens() = sp.edit {
        remove(KEY_ACCESS); remove(KEY_REFRESH); remove(KEY_EXPIRY); remove(KEY_CLIENT_ID)
    }

    companion object {
        private const val KEY_BASE_URL = "base_url"
        private const val KEY_SERVER_NAME = "server_name"
        private const val KEY_CLIENT_ID = "client_id"
        private const val KEY_ACCESS = "access_token"
        private const val KEY_REFRESH = "refresh_token"
        private const val KEY_EXPIRY = "access_expiry"
        private const val KEY_BINARY_SENSOR = "binary_sensor"
        private const val KEY_LATEST_SENSOR = "latest_sensor"
        private const val KEY_SOUND = "sound_enabled"
        private const val KEY_MAP = "map_enabled"
        private const val KEY_DISCLAIMER = "disclaimer_accepted"
    }
}
