package nl.nlalert.tv.config

/**
 * One place for the integration-side defaults. The visible app name lives in
 * the `app_name` string resource and the package id in build.gradle.kts, so a
 * rename stays a one-file change per layer.
 */
object AppConfig {

    /** Where the integration answers which alert to show (TV_ALERT_URL there). */
    const val ALERT_PATH = "/api/nl_alert/tv_alert"

    /** Launch extras Home Assistant passes (TV_EXTRA_... in the integration). */
    const val EXTRA_FROM_HA = "from_home_assistant"
    const val EXTRA_TEST_ID = "test_id"

    /** A TV fresh out of standby may not reach Home Assistant right away. */
    const val FETCH_ATTEMPTS = 5
    const val FETCH_RETRY_MS = 3_000L

    /** How long the fullscreen alert stays up when the feed gives no stop time. */
    const val FALLBACK_ALERT_MINUTES = 15L

    // --- Alert sound ---------------------------------------------------------
    // The attention signal is the internationally used two-tone alert (not an
    // NL-Alert asset); we synthesise it ourselves so no external file is needed.

    /** The two sine frequencies of the international attention signal, in Hz. */
    const val ATTENTION_TONE_HZ_LOW = 853.0
    const val ATTENTION_TONE_HZ_HIGH = 960.0

    /** Length of one attention-tone burst, in milliseconds. */
    const val ATTENTION_TONE_BURST_MS = 1_600L

    /** Silent gap between the bursts, in milliseconds. */
    const val ATTENTION_TONE_GAP_MS = 700L

    /** How many times the attention tone sounds, at most. */
    const val ATTENTION_TONE_REPEATS = 2

    /** Alarm-stream volume to use while an alert sounds, as a fraction (0..1). */
    const val ALERT_VOLUME_FRACTION = 0.70
}
