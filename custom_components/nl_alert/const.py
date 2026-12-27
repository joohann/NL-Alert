"""Constants for the NL-Alert integration.

Changelog:
  0.3.0 (2026-08-09): Panel release. New option keys for the custom panel
                      (show_in_sidebar), for the rebuilt TTS pipeline
                      (tts_entity — needed because chime_tts.say silently
                      does nothing without a tts_platform, and tts.speak
                      needs a target tts.* entity), and for the national
                      map card (map_zoom). Alert-type constants added so
                      the panel can colour/filter by type.
  0.33.0:             Removed the old Chromecast "Naar de TV" beta (casting a
                      Lovelace view to a Chromecast). The Android TV app,
                      installed and launched over ADB from the "TV's" panel
                      tab, replaces it. Dropped the beta_features/cast_* option
                      keys, the cast test, and the make-dashboard helper.
  0.33.1:             TV onboarding robustness: an ADB handshake time-out now
                      reports a readable hint (enable network debugging, accept
                      the on-screen prompt) instead of "Unknown error"; an
                      install that hits INSTALL_FAILED_UPDATE_INCOMPATIBLE (a
                      differently-signed copy already on the TV) uninstalls the
                      stale app and retries; and every TV websocket command now
                      has a fallback that turns any unexpected error into a
                      readable message rather than a bare "Unknown error".
  0.34.0:             HDMI-CEC support. Each TV may carry a cec_switch; when an
                      alert fires the integration turns that switch on first, so
                      a set in standby physically powers on over CEC even if ADB
                      or the app fails (the reliability path). Older TVs that
                      cannot run the app can be added as CEC-only (kind="cec"),
                      keyed by their switch entity, with no ADB at all. The
                      ESPHome firmware for the HDMI-CEC ESP is in its own repo,
                      esphome-hdmi-cec-remote.
  0.34.1:             Manifest: loosen the adb-shell requirement from ==0.4.4 to
                      >=0.4.4 so hassfest stops failing (Home Assistant itself
                      depends on adb-shell, and hassfest rejects pinning a
                      package core also ships).
  0.35.0:             The TV app now asks the integration which alert to show
                      (tv_alert.py, tv_view.py) instead of reading entities by
                      a fixed entity_id. Those ids depend on the language and on
                      renames, so on many installs no alert was ever shown.
                      National alerts now reach the TV too. The TV test shows a
                      test alert over that same route, with or without
                      sound, and reports whether the TV fetched it. TVs are launched at the start
                      of an alert, not after the announcement. App 0.3.0.
                      The TVs tab is a plain list; adding a TV is a step by
                      step dialog that shows real progress, and a TV can be
                      changed (tv_edit), such as after a new IP address.
"""
from __future__ import annotations

from datetime import timedelta

DOMAIN = "nl_alert"
MANUFACTURER = "public-warning.app"

API_URL = "https://api.public-warning.app/api/v1/providers/nl-alert/alerts"
API_TIMEOUT = 30  # seconds

DEFAULT_SCAN_INTERVAL = timedelta(minutes=5)

# NL-Alert is always Dutch (sometimes followed by an English translation
# after a ``***`` separator, which we strip before sending to TTS / notify).
TTS_LANGUAGE = "nl"

# Location / polling
CONF_LATITUDE = "latitude"
CONF_LONGITUDE = "longitude"
CONF_USE_HOME_LOCATION = "use_home_location"
CONF_SCAN_INTERVAL_MINUTES = "scan_interval_minutes"

POLLING_CHOICES = [str(n) for n in range(1, 11)]  # "1" … "10"
DEFAULT_POLLING_MINUTES = 5

# How far outside an alert area still counts as "here". The feed draws its
# polygons around the incident, not around addresses, so a fire one street
# past the border is still your fire. 0 keeps the strict behaviour (inside
# the polygon or nothing), which is what every install had before this
# existed — widening what sets off the alarm is the user's call, not a
# silent upgrade.
CONF_ALERT_RADIUS_KM = "alert_radius_km"
DEFAULT_ALERT_RADIUS_KM = 0

# Media player / TTS
CONF_MEDIA_PLAYERS = "media_players"          # list[str]
CONF_ALARM_SOUND_URL = "alarm_sound_url"      # str (optional)
CONF_ALARM_DURATION = "alarm_duration_seconds"
CONF_VOLUME_PCT = "volume_pct"                # int 0..100
CONF_TTS_SERVICE = "tts_service"              # "tts.speak" | "chime_tts.say" | legacy
CONF_TTS_ENTITY = "tts_entity"                # tts.* entity backing the service

# Bilingual announcements. A real NL-Alert is Dutch, then (usually) the same
# warning in English after a ``***`` separator. Before 0.4.0 everything after
# the separator was thrown away; now both halves are spoken, each in its own
# language, and the missing half can be translated on the fly.
CONF_SPEAK_ENGLISH = "speak_english"                    # bool, default True
CONF_ANNOUNCE_LANGUAGE = "announce_language"            # bool, default True
CONF_TRANSLATE_MISSING = "translate_missing_english"    # bool, default True
CONF_TRANSLATE_AGENT = "translate_agent"                # ai_task.* entity

SEPARATOR = "***"

# Spoken before the alert text so a listener knows what they are hearing
# before the actual warning starts — by the time the message begins you have
# already looked up. Editable in the panel; the ellipses read as pauses.
CONF_PREAMBLE = "preamble_enabled"          # bool, default True
CONF_PREAMBLE_TEXT = "preamble_text"        # str
DEFAULT_PREAMBLE = "Attentie... Attentie... Dit is een NL-Alert."

# Spoken before each half when announce_language is on, in that half's own
# language so it stays intelligible.
LANGUAGE_NAMES = {"nl": "Nederlands.", "en": "English."}

# Language codes to try, in order, when handing a segment to a TTS engine.
# Engines disagree: google_translate wants "nl", Nabu Casa Cloud advertises
# "nl-NL". Trying the bare code first and falling back beats hardcoding a
# per-engine table that would rot.
LANGUAGE_CANDIDATES = {
    "nl": ["nl", "nl-NL"],
    "en": ["en", "en-US", "en-GB"],
}

DEFAULT_ALARM_DURATION = 5
DEFAULT_VOLUME_PCT = 70

# Sirens. A speaker is easy to sleep through and easy to have turned down
# from a previous song; a dedicated siren is neither. Runs alongside the
# alarm sound rather than instead of it.
#
# switch.* is accepted next to siren.*: a siren on a smart plug is how most
# people actually have one, and the switch domain is where those land.
CONF_SIREN_ENTITIES = "siren_entities"    # list[str], siren.* or switch.*
CONF_SIREN_DURATION = "siren_duration"    # seconds; 0 = leave it running
DEFAULT_SIREN_DURATION = 15

# Device settings of the linked siren (volume, tone, light, ...), picked up
# from the other entities on the same device and applied right before the
# siren goes off. {entity_id: value}; only what the user set is touched.
CONF_SIREN_SETTINGS = "siren_settings"

# A Zigbee2MQTT siren takes everything as ONE message on <base>/<name>/set
# ({"siren_on": "ON", "alarm_volume_level": "low", ...}); separate service
# calls per setting would arrive as separate messages. The base topic is the
# one from the Zigbee2MQTT configuration, "zigbee2mqtt" unless changed.
CONF_Z2M_BASE_TOPIC = "z2m_base_topic"
DEFAULT_Z2M_BASE_TOPIC = "zigbee2mqtt"

# Let the siren run exactly as long as the alarm sound, so the two stop
# together instead of one trailing the other. Read from the file itself:
# exact for WAV (which is what ships here, 0.7 to 7.0 seconds), estimated
# for MP3. When the length cannot be worked out — a remote URL, an unknown
# container — the fixed number above is used instead.
CONF_SIREN_FOLLOW_SOUND = "siren_follow_sound"   # bool, default True

# SirenEntityFeature.DURATION. When a siren advertises it, the run time goes
# to the device itself, which then keeps its promise even if HA restarts
# halfway through. Without it we schedule the turn_off ourselves.
SIREN_FEATURE_DURATION = 16

# Night mode. A speaker set to 70% is fine in a noisy living room and
# genuinely painful at 03:00. Driven by a plain time window rather than a
# helper entity: this integration runs in other people's setups, and a window
# needs nothing to exist beforehand.
CONF_NIGHT_ENABLED = "night_enabled"                  # bool, default True
CONF_NIGHT_START = "night_start"                      # "HH:MM"
CONF_NIGHT_END = "night_end"                          # "HH:MM"
CONF_NIGHT_VOLUME_PCT = "night_volume_pct"
CONF_NIGHT_ALARM_SOUND_URL = "night_alarm_sound_url"  # optional override

DEFAULT_NIGHT_VOLUME_PCT = 40
DEFAULT_NIGHT_START = "22:30"
DEFAULT_NIGHT_END = "07:00"

# Notification
CONF_NOTIFY_SERVICES = "notify_services"      # list[str]
# Critical delivery. An NL-Alert that arrives silently because the phone is
# on mute defeats the point, so this defaults to on.
CONF_NOTIFY_CRITICAL = "notify_critical"              # bool, default True
# Per-target opt-in for the spoken variant. Deliberately not automatic: it
# changes WHAT the recipient hears (the message read aloud instead of a
# tone), which is not a decision to make on someone's behalf.
CONF_NOTIFY_TTS_TARGETS = "notify_tts_targets"        # list[str]

# Alert scope — what an alert covers, and therefore whether it makes noise.
SCOPE_LOCAL = "local"          # its area contains the monitored location
SCOPE_NATIONAL = "national"    # country-wide (includes the monthly test)
SCOPE_ELSEWHERE = "elsewhere"  # somewhere else in the country

# ── NL-Alert Android TV app (pushed and launched over ADB) ─────────────
# The companion app (its own module in this repo under android-tv/) is a
# fullscreen viewer. Home Assistant installs it on each TV over ADB and opens
# it when an alert fires. The package id is the app's identity; this is the one
# place the integration refers to it, so a rename is a single-line change here.
TV_APP_PACKAGE = "nl.nlalert.tv"
TV_APP_MAIN_ACTIVITY = f"{TV_APP_PACKAGE}/.ui.MainActivity"
TV_ADB_PORT = 5555

# The app version this integration ships with, and where its APK is published.
# Home Assistant downloads this exact asset from the project's GitHub release
# and installs it; a TV running an older versionName is offered the update.
# Bumping the app is a one-line change here (plus the matching release upload).
TV_APP_VERSION = "0.3.0"
TV_APK_URL_TEMPLATE = (
    "https://github.com/joohann/NL-Alert/releases/download/"
    "tv-v{version}/nl-alert-tv-{version}.apk"
)

# Where the app fetches the alert to show, and the launch extras it understands.
# The app has the same names in its AppConfig.kt.
TV_ALERT_URL = f"/api/{DOMAIN}/tv_alert"
TV_EXTRA_FROM_HA = "from_home_assistant"
TV_EXTRA_TEST_ID = "test_id"

# A test alert closes by itself after this long, and the TV has this long to
# fetch it once the app is open.
TV_TEST_SECONDS = 30
TV_TEST_FETCH_TIMEOUT = 25.0

# While adding a TV, someone has to walk through the permission prompt on it.
TV_ADD_AUTH_TIMEOUT = 45.0

# The steps of adding a TV, in order; the panel shows them as they happen.
TV_STEP_DOWNLOAD = "download"
TV_STEP_CONNECT = "connect"
TV_STEP_INSTALL = "install"
TV_STEP_PAIR = "pair"

# entry.options key: list of stored-TV dicts (see tv_store.StoredTv).
CONF_TVS = "tvs"

# TV kinds (StoredTv.kind). "android" runs the app over ADB; "cec" is an older
# set the integration only powers on over HDMI-CEC when an alert fires.
TV_KIND_ANDROID = "android"
TV_KIND_CEC = "cec"

# Auto-pairing: during install Home Assistant mints an OAuth refresh token and
# hands it to the app over ADB, so the TV skips the on-screen QR login. Home
# Assistant ties the refresh token to this client id, and the app must refresh
# with exactly this value, so it is shipped alongside the token. It is an opaque
# stable string (URL-shaped by OAuth convention), not an address that is fetched.
TV_OAUTH_CLIENT_ID = "https://nl-alert-tv.local/"

# Monthly siren test — the Dutch air-raid sirens sound on the first Monday
# of every month at 12:00, and are skipped on public holidays. Reproduced
# locally rather than waited for: the API poll can be a minute late, which
# defeats the point of a test everyone recognises by its timing.
CONF_SIREN_TEST_ENABLED = "siren_test_enabled"   # bool, default False
CONF_SIREN_TEST_LEAD = "siren_test_lead"         # seconds before the sound
CONF_HOLIDAY_ENTITY = "holiday_entity"           # calendar.* from HA's Holiday

DEFAULT_SIREN_TEST_LEAD = 30
SIREN_TEST_HOUR = 12
SIREN_TEST_MINUTE = 0

SIREN_TEST_NOTIFY_TITLE = "NL-Alert — maandelijkse test"
SIREN_TEST_WARNING = (
    "Over 30 seconden klinkt het maandelijkse testalarm. Er is niets aan de hand."
)
# Spoken after the alarm sound. Editable; an empty text silences that language.
CONF_SIREN_TEST_TEXT_NL = "siren_test_text_nl"
CONF_SIREN_TEST_TEXT_EN = "siren_test_text_en"
DEFAULT_SIREN_TEST_TEXT_NL = "Dit is een test voor NL-Alert"
DEFAULT_SIREN_TEST_TEXT_EN = "This is a test for NL-Alert"
SIREN_TEST_MESSAGE = "Maandelijkse test van het luchtalarm (eerste maandag, 12:00)."

# Repair issue raised when the siren test is on but HA has no holiday source.
ISSUE_HOLIDAY_MISSING = "holiday_integration_missing"

# Map tiles. CARTO started watermarking every basemap tile with "API KEY
# REQUIRED" (August 2026), so it needs a key to be usable at all.
#
# OpenStreetMap's own servers are a valid alternative: their tile usage policy
# permits "normal interactive viewing by a human where the client requests
# only the tiles needed for the current viewport", which is exactly what the
# panel does. It does require a Referer header — a request without one gets a
# "blocked" tile back, which is easy to mistake for a blanket ban on apps.
# OSM is the default because it simply looks better. Their servers are
# community-funded, so the panel stays inside what the policy allows: the
# tiles for the view you are looking at, nothing loaded ahead or stored.
# Esri is one click away for anyone who would rather not lean on them.
CONF_MAP_TILE_URL = "map_tile_url"
CONF_MAP_ATTRIBUTION = "map_attribution"
DEFAULT_MAP_TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
DEFAULT_MAP_ATTRIBUTION = "© OpenStreetMap contributors"

# Panel
CONF_SHOW_IN_SIDEBAR = "show_in_sidebar"      # bool, default True
# One-shot welcome screen. Stored on the config entry rather than in the
# browser: the disclaimer is about this installation, so it should not
# reappear because someone opened the panel on the tablet instead of the
# laptop — nor stay dismissed after a reinstall.
CONF_WELCOME_SEEN = "welcome_seen"            # bool, default False
CONF_MAP_SHOW_NATIONAL = "map_show_national"  # bool, default True

# Audio scanning
AUDIO_EXTENSIONS = {".mp3", ".wav", ".ogg", ".flac", ".m4a", ".aac"}
MAX_AUDIO_FILES = 200

# Built-in alarm sounds. Shipped in the integration's own ``sounds/`` folder
# and served at SOUNDS_URL_PATH, so a fresh install has a working alarm out
# of the box instead of pointing at a file from some other integration.
SOUNDS_URL_PATH = "/nl_alert_sounds"

# Pre-rendered speech. The Dutch and English halves are generated up front
# and stitched into one file, so the speaker plays a single uninterrupted
# clip instead of us guessing when the first half has finished.
SPEECH_URL_PATH = "/nl_alert_speech"
SPEECH_CACHE_MAX_AGE = 600  # seconds; rendered clips are cleaned up after this
# Attentietoon: the steady dual tone. Cuts through room noise without being
# as startling as the sirens, which matters most at night — an NL-Alert can
# arrive at 3am and the point is to be heard, not to frighten.
DEFAULT_ALARM_SOUND = f"{SOUNDS_URL_PATH}/attention-tone.wav"

# Filename → label shown in the panel. Anything in sounds/ that isn't listed
# here still shows up, just under its bare filename.
BUILTIN_SOUND_LABELS = {
    "siren-two-tone.wav": "Tweetonige sirene",
    "siren-sweep.wav": "Oplopende sirene",
    "slow-whoop.wav": "Slow whoop (evacuatie)",
    "attention-tone.wav": "Attentietoon",
    "alert-chime.wav": "Aankondigingsklank",
    "alert-pips.wav": "Korte pieptonen",
}

# Services
SERVICE_TEST_ALERT = "test_alert"

# Test kinds accepted by the panel's nl_alert/test websocket command and by
# the button platform. "full" is alarm + TTS + push, i.e. exactly what a real
# alert does.
TEST_ALARM = "alarm"
TEST_ANNOUNCEMENT = "announcement"
TEST_NOTIFY = "notify"
TEST_FULL = "full"

# Default test payload (Dutch first, then English after ***, mirroring real NL-Alerts)
DEFAULT_TEST_MESSAGE = (
    "Dit is een TEST van de Home Assistant NL-Alert integratie. "
    "Er is geen daadwerkelijke waarschuwing. "
    "*** This is a TEST. No real warning is in effect."
)

EVENT_NEW_ALERT = f"{DOMAIN}_new_alert"

PLATFORMS = ["binary_sensor", "button", "sensor"]

# Geographic bounding box of the Netherlands, used by the panel's national
# map to pick a tile window. Slightly padded so alerts on the border (and the
# Wadden islands) stay inside the frame.
NL_BOUNDS = {
    "min_lat": 50.70,
    "max_lat": 53.60,
    "min_lon": 3.20,
    "max_lon": 7.30,
}
