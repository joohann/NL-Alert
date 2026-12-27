"""Offline checks for the pure logic in this integration.

Home Assistant itself is not importable outside its container, so the
modules under test are loaded into a synthetic package with the handful of
``homeassistant.*`` names they touch stubbed out. Everything exercised here
is deliberately side-effect free: URL building, message splitting, geometry,
time windows, notification payload shapes and the siren-test calendar maths.

Anything that needs a live hass (playing audio, launching TVs, storing history) is
out of scope — that is what the panel's test buttons are for.

Run it straight:

    python3 custom_components/nl_alert/tests/offline_checks.py

It lives in the repo rather than a scratch directory because the previous
copy sat in /tmp and was wiped by the OS, taking 73 checks with it.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
import importlib.util
import os
import sys
import types

COMPONENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ── Stubs ─────────────────────────────────────────────────────────────────────


def stub(name: str, **attrs):
    """Register a fake module so the real import succeeds."""
    module = types.ModuleType(name)
    for key, value in attrs.items():
        setattr(module, key, value)
    sys.modules[name] = module
    return module


class NoURLAvailableError(Exception):
    """Stand-in for helpers.network.NoURLAvailableError."""


async def _no_descriptions(hass):
    """Stand-in for helpers.service.async_get_all_descriptions."""
    return {}


class FakeDt:
    """dt_util stand-in whose clock the tests move around."""

    class Now:
        value: datetime | None = None

    @staticmethod
    def now():
        return FakeDt.Now.value

    @staticmethod
    def utcnow():
        return FakeDt.Now.value or datetime(2026, 8, 9, 12, 0)

    @staticmethod
    def parse_datetime(value):
        try:
            return datetime.fromisoformat(value)
        except (TypeError, ValueError):
            return None


stub("homeassistant").__path__ = []
stub(
    "homeassistant.core",
    HomeAssistant=object,
    callback=lambda f: f,
    CALLBACK_TYPE=object,
)
stub("homeassistant.exceptions", HomeAssistantError=Exception)
stub("homeassistant.config_entries", ConfigEntry=object)
stub("homeassistant.components").__path__ = []
stub("homeassistant.components.tts", async_get_media_source_audio=None).__path__ = []
stub("homeassistant.components.tts.media_source", generate_media_source_id=None)
stub("homeassistant.helpers").__path__ = []
stub("homeassistant.helpers.entity_registry", async_get=lambda hass: None)
stub("homeassistant.helpers.device_registry", async_get=lambda hass: None)
stub("homeassistant.helpers.service", async_get_all_descriptions=_no_descriptions)
stub("homeassistant.helpers.storage", Store=object)
stub(
    "homeassistant.helpers.event",
    async_track_point_in_time=lambda *a, **k: (lambda: None),
    async_call_later=lambda *a, **k: (lambda: None),
)
stub(
    "homeassistant.helpers.network",
    NoURLAvailableError=NoURLAvailableError,
    get_url=lambda hass, **kw: "http://homeassistant.local:8123",
)
stub("homeassistant.util").__path__ = []
sys.modules["homeassistant.util.dt"] = FakeDt
setattr(sys.modules["homeassistant.util"], "dt", FakeDt)


# voluptuous + the websocket_api decorators, so tv_ws imports without a live HA.
# The markers only need to be hashable (they are schema dict keys); the
# decorators are pass-throughs so the command functions stay directly callable.
class _VolMarker:
    def __init__(self, key, *a, **k):
        self.key = key

    def __hash__(self):
        return hash(("vol", str(self.key)))

    def __eq__(self, other):
        return isinstance(other, _VolMarker) and str(other.key) == str(self.key)


stub(
    "voluptuous",
    Required=_VolMarker,
    Optional=_VolMarker,
    All=lambda *a, **k: a,
    Length=lambda *a, **k: object(),
)
stub(
    "homeassistant.components.websocket_api",
    require_admin=lambda func: func,
    async_response=lambda func: func,
    websocket_command=lambda schema: (lambda func: func),
    async_register_command=lambda *a, **k: None,
    ActiveConnection=object,
).__path__ = []


class _FakeView:
    """HomeAssistantView's two reply helpers, returning what they were given."""

    def json(self, result, status_code=200):
        return status_code, result

    def json_message(self, message, status_code=200):
        return int(status_code), {"message": message}


stub("homeassistant.components.http", HomeAssistantView=_FakeView)

package = types.ModuleType("nl_alert_under_test")
package.__path__ = [COMPONENT]
sys.modules["nl_alert_under_test"] = package


def load(name: str):
    """Import one module of the integration as part of the fake package."""
    spec = importlib.util.spec_from_file_location(
        f"nl_alert_under_test.{name}", os.path.join(COMPONENT, f"{name}.py")
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[f"nl_alert_under_test.{name}"] = module
    spec.loader.exec_module(module)
    return module


notifier = load("notifier")
geo = load("geo")
siren = load("siren_test")
audio_scan = load("audio_scan")
history = load("history")


# ── Harness ───────────────────────────────────────────────────────────────────

failures: list[str] = []
passed = 0


def check(label: str, got, want) -> None:
    """Compare and record; prints one line per check."""
    global passed
    if got != want:
        failures.append(f"{label}\n  got:  {got!r}\n  want: {want!r}")
        print(f"FAIL  {label}")
    else:
        passed += 1
        print(f"ok    {label}")


# ── Alarm sound URLs ──────────────────────────────────────────────────────────
# The original bug: a relative, unencoded /local path that no speaker could
# fetch. Both halves of the fix are pinned here.

check(
    "a /local URL with spaces and brackets becomes absolute and encoded",
    notifier.resolve_media_url(None, "/local/sounds/Nadir [jingle] - Warning.mp3"),
    "http://homeassistant.local:8123/local/sounds/Nadir%20%5Bjingle%5D%20-%20Warning.mp3",
)
check(
    "an absolute URL keeps its host",
    notifier.resolve_media_url(None, "http://example.com/a b.mp3"),
    "http://example.com/a%20b.mp3",
)
check(
    "media-source URIs are only encoded, never rewritten",
    notifier.resolve_media_url(None, "media-source://media_source/local/x.mp3"),
    "media-source://media_source/local/x.mp3",
)
check("empty stays empty", notifier.resolve_media_url(None, ""), "")


# ── Step results ──────────────────────────────────────────────────────────────

check(
    "an error anywhere marks the run as failed",
    notifier.has_errors(
        [
            {"step": "a", "status": "ok", "detail": ""},
            {"step": "b", "status": "error", "detail": "boom"},
        ]
    ),
    True,
)
check(
    "the summary quotes only the failures",
    notifier.error_summary(
        [
            {"step": "a", "status": "ok", "detail": "fine"},
            {"step": "b", "status": "error", "detail": "boom"},
        ]
    ),
    "boom",
)


# ── Bilingual messages ────────────────────────────────────────────────────────

BILINGUAL = "Brand in Rotterdam. *** Fire in Rotterdam."

check(
    "the Dutch and English halves split on ***",
    notifier.split_message(BILINGUAL),
    ("Brand in Rotterdam.", "Fire in Rotterdam."),
)
check(
    "a Dutch-only alert has an empty English half",
    notifier.split_message("Alleen Nederlands."),
    ("Alleen Nederlands.", ""),
)
check(
    "a second separator stays inside the English half",
    notifier.split_message("NL *** EN one *** EN two"),
    ("NL", "EN one   EN two"),
)
check("an empty message splits into two empties", notifier.split_message(None), ("", ""))
check(
    "the push notification carries only the Dutch half",
    notifier._dutch_part(BILINGUAL),
    "Brand in Rotterdam.",
)


def segments(message, **options):
    """What actually reaches the TTS engine, per segment."""
    result, _steps = asyncio.run(
        notifier.async_build_segments(None, options, message)
    )
    return result


check(
    "the preamble leads and replaces the redundant Dutch cue",
    segments(BILINGUAL),
    [
        ("nl", "Attentie... Attentie... Dit is een NL-Alert. Brand in Rotterdam."),
        ("en", "English. Fire in Rotterdam."),
    ],
)
check(
    "without a preamble both halves are announced",
    segments(BILINGUAL, preamble_enabled=False),
    [("nl", "Nederlands. Brand in Rotterdam."), ("en", "English. Fire in Rotterdam.")],
)
check(
    "a custom preamble is used verbatim",
    segments(BILINGUAL, preamble_text="Let op."),
    [("nl", "Let op. Brand in Rotterdam."), ("en", "English. Fire in Rotterdam.")],
)
check(
    "Dutch-only with translation off is a single segment",
    segments("Brand in Rotterdam.", translate_missing_english=False),
    [("nl", "Attentie... Attentie... Dit is een NL-Alert. Brand in Rotterdam.")],
)
check(
    "everything off yields the bare text",
    segments(
        BILINGUAL,
        preamble_enabled=False,
        announce_language=False,
        speak_english=False,
    ),
    [("nl", "Brand in Rotterdam.")],
)


# ── Geometry ──────────────────────────────────────────────────────────────────
# A real polygon from the feed (Rotterdam, 2026-08-07).

POLY = (
    "51.77994,4.51627 51.78119,4.50206 51.78314,4.43142 51.87129,4.44305 "
    "51.89732,4.47963 51.82795,4.53129 51.78092,4.54942 51.77994,4.51627"
)
POINTS = geo.parse_polygon(POLY)
NL = {"min_lat": 50.70, "max_lat": 53.60, "min_lon": 3.20, "max_lon": 7.30}
WHOLE_COUNTRY = ["50.80,3.40 53.50,3.40 53.50,7.10 50.80,7.10 50.80,3.40"]

check("the polygon parses to 8 points", len(POINTS), 8)
check("points are (lat, lon)", POINTS[0], (51.77994, 4.51627))
check("a point inside the ring is detected", geo.point_in_polygon(51.83, 4.48, POINTS), True)
check("a point outside is not", geo.point_in_polygon(52.18, 4.99, POINTS), False)
check(
    "the bounding box spans every point",
    tuple(round(v, 3) for v in geo.polygons_bbox([POLY])),
    (51.78, 51.897, 4.431, 4.549),
)
# Radius: distance to the nearest EDGE, so a huge area whose border runs past
# your street is metres away however far its centre is.
check(
    "a point inside the area is zero km away",
    geo.distance_to_area_km(51.83, 4.48, [POLY]),
    0.0,
)
check(
    "just outside the northern edge is about a kilometre",
    round(geo.distance_to_area_km(51.9080, 4.4796, [POLY]), 1),
    1.2,
)
check(
    "Utrecht is tens of kilometres away",
    round(geo.distance_to_area_km(52.09, 5.12, [POLY])),
    49,
)
check(
    "no geometry means no distance",
    geo.distance_to_area_km(52.0, 5.0, []),
    None,
)
check(
    "distance is symmetric about the border, not the centre",
    geo.distance_to_area_km(51.9080, 4.4796, [POLY])
    < geo.distance_to_area_km(52.09, 5.12, [POLY]),
    True,
)

check("an alert with no area counts as national", geo.is_national([], NL), True)
check("a city-sized area does not", geo.is_national([POLY], NL), False)
check("a country-spanning polygon does", geo.is_national(WHOLE_COUNTRY, NL), True)


# ── Night mode ────────────────────────────────────────────────────────────────

NIGHT = {"night_start": "22:30", "night_end": "07:00"}


def at(clock: str, **options):
    """Ask is_night() as if the clock read `clock`."""
    hour, minute = (int(part) for part in clock.split(":"))
    FakeDt.Now.value = datetime(2026, 8, 9, hour, minute)
    return notifier.is_night(None, {**NIGHT, **options})


check("23:00 is inside a window crossing midnight", at("23:00"), True)
check("03:00 is still night", at("03:00"), True)
check("06:59 is the last night minute", at("06:59"), True)
check("07:00 is no longer night", at("07:00"), False)
check("14:00 is daytime", at("14:00"), False)
check("22:29 is just before the window", at("22:29"), False)
check("the toggle disables it entirely", at("03:00", night_enabled=False), False)
check(
    "a same-day window works too",
    at("14:00", night_start="13:00", night_end="15:00"),
    True,
)
check("a malformed time falls back instead of raising", at("03:00", night_start="x"), True)

FakeDt.Now.value = datetime(2026, 8, 9, 3, 0)
check(
    "night volume replaces the day volume",
    notifier.effective_volume(None, {**NIGHT, "volume_pct": 70, "night_volume_pct": 40}),
    40.0,
)
check(
    "the night sound overrides the day sound",
    notifier.effective_alarm_sound(
        None, {**NIGHT, "alarm_sound_url": "/a.wav", "night_alarm_sound_url": "/b.wav"}
    ),
    "/b.wav",
)
FakeDt.Now.value = datetime(2026, 8, 9, 14, 0)
check(
    "by day the normal volume applies",
    notifier.effective_volume(None, {**NIGHT, "volume_pct": 70, "night_volume_pct": 40}),
    70.0,
)
check(
    "and the normal sound",
    notifier.effective_alarm_sound(
        None, {**NIGHT, "alarm_sound_url": "/a.wav", "night_alarm_sound_url": "/b.wav"}
    ),
    "/a.wav",
)


# ── Shared fakes (used by the siren feature checks below) ───────────────────────


class FakeState:
    """Minimal hass state stand-in."""

    def __init__(self, state: str, features: int = 0) -> None:
        self.state = state
        self.attributes = {"supported_features": features}


class FakeHass:
    """Enough of hass for the TURN_ON feature check."""

    def __init__(self, mapping: dict[str, FakeState]) -> None:
        self.states = self
        self._mapping = mapping

    def get(self, entity_id: str):
        return self._mapping.get(entity_id)


# ── Sirens ────────────────────────────────────────────────────────────────────
# The siren runs beside the alarm sound, not inside it: someone can have a
# siren and no speakers at all, and _async_play_alarm_sound gives up early
# when the speaker list is empty.

check("no sirens configured means no targets", notifier.siren_targets({}), [])
check(
    "a single entity is accepted as a string",
    notifier.siren_targets({"siren_entities": "siren.hall"}),
    ["siren.hall"],
)
check(
    "the default run time is 15 seconds",
    notifier.siren_duration({}),
    15,
)
check("0 is honoured, not treated as missing", notifier.siren_duration({"siren_duration": 0}), 0)
check("nonsense falls back to the default", notifier.siren_duration({"siren_duration": "x"}), 15)
check("a negative value is clamped", notifier.siren_duration({"siren_duration": -5}), 0)

SIREN_HASS = FakeHass(
    {
        "siren.timed": FakeState("off", 16),
        "siren.plain": FakeState("off", 0),
        "switch.plug": FakeState("off", 0),
    }
)
check(
    "a siren advertising DURATION times itself",
    notifier._supports_duration(SIREN_HASS, "siren.timed"),
    True,
)
check(
    "one without the bit does not",
    notifier._supports_duration(SIREN_HASS, "siren.plain"),
    False,
)
check(
    "an unknown entity does not",
    notifier._supports_duration(SIREN_HASS, "siren.nope"),
    False,
)


class CallRecorder(FakeHass):
    """FakeHass that records service calls instead of making them."""

    def __init__(self, mapping):
        super().__init__(mapping)
        self.calls = []
        self.services = self

    def has_service(self, domain, service):
        return False

    async def async_call(self, domain, service, data, blocking=False):
        self.calls.append((domain, service, dict(data)))


rec = CallRecorder(
    {
        "siren.timed": FakeState("off", 16),
        "switch.plug": FakeState("off", 0),
    }
)
steps = asyncio.run(
    notifier._async_trigger_sirens(
        rec, {"siren_entities": ["siren.timed", "switch.plug"], "siren_duration": 20}
    )
)
check(
    "both domains get their own turn_on",
    [(d, s) for d, s, _ in rec.calls],
    [("siren", "turn_on"), ("switch", "turn_on")],
)
check(
    "a self-timing siren is handed the duration",
    rec.calls[0][2],
    {"entity_id": "siren.timed", "duration": 20},
)
check(
    "a switch is not, it has nowhere to put it",
    rec.calls[1][2],
    {"entity_id": "switch.plug"},
)
check("one ok step is reported", [s["status"] for s in steps], ["ok"])


# Following the alarm sound. The shipped tones run 0.7 to 7.0 seconds, so a
# fixed 15 would leave the siren howling long after the sound has stopped.

SOUNDS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sounds")
check(
    "a wav is measured exactly from its header",
    round(notifier._wav_seconds(os.path.join(SOUNDS, "attention-tone.wav")), 1),
    4.0,
)
check(
    "the slow whoop is the long one",
    round(notifier._wav_seconds(os.path.join(SOUNDS, "slow-whoop.wav")), 1),
    7.0,
)
check("a missing file measures as nothing", notifier._wav_seconds("/nope.wav"), None)
check(
    "so does a file that is not a wav at all",
    notifier._wav_seconds(os.path.join(SOUNDS, "..", "manifest.json")),
    None,
)


class SoundHass(CallRecorder):
    """CallRecorder that maps a /nl_alert_sounds URL back onto the real file."""

    def async_add_executor_job(self, func, *args):
        async def run():
            return func(*args)

        return run()


sound_hass = SoundHass({"siren.plain": FakeState("off", 0)})
seconds, from_sound = asyncio.run(
    notifier.async_effective_siren_seconds(
        sound_hass,
        {"alarm_sound_url": "/nl_alert_sounds/slow-whoop.wav", "siren_duration": 15},
    )
)
check("following the sound gives the sound's length", (seconds, from_sound), (7, True))

seconds, from_sound = asyncio.run(
    notifier.async_effective_siren_seconds(
        sound_hass,
        {
            "alarm_sound_url": "/nl_alert_sounds/slow-whoop.wav",
            "siren_duration": 15,
            "siren_follow_sound": False,
        },
    )
)
check("switching it off gives the fixed time", (seconds, from_sound), (15, False))

seconds, from_sound = asyncio.run(
    notifier.async_effective_siren_seconds(
        sound_hass,
        {"alarm_sound_url": "https://example.com/x.wav", "siren_duration": 15},
    )
)
check(
    "an unmeasurable sound falls back rather than guessing",
    (seconds, from_sound),
    (15, False),
)

rec2 = CallRecorder({})
steps2 = asyncio.run(
    notifier._async_trigger_sirens(rec2, {"siren_entities": ["siren.gone"]})
)
check("a missing entity is an error, not a crash", steps2[0]["status"], "error")
check("and nothing was called", rec2.calls, [])

rec3 = CallRecorder({"light.hall": FakeState("off", 0)})
steps3 = asyncio.run(
    notifier._async_trigger_sirens(rec3, {"siren_entities": ["light.hall"]})
)
check("a light is refused rather than switched on", rec3.calls, [])
check("and says so", steps3[0]["status"], "error")

check(
    "an unused siren setting adds no step at all",
    asyncio.run(notifier._async_trigger_sirens(rec3, {})),
    [],
)

# The monthly air-raid test sounds the siren too. Not an option: a test of
# the sirens that leaves the one siren in the house quiet tests nothing.
check(
    "the monthly test fires the sirens as well as the speakers",
    "_async_trigger_sirens" in open(
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                     "siren_test.py")
    ).read(),
    True,
)

# ── Notification payloads ─────────────────────────────────────────────────────

critical = notifier.notify_payload(
    {"notify_critical": True}, "notify.mobile_app_x", "Titel", "Bericht"
)
check("critical carries the iOS key", critical["data"]["interruption-level"], "critical")
check("and the Android alarm stream", critical["data"]["channel"], "alarm_stream")
check("with the visible text intact", critical["message"], "Bericht")
check(
    "a normal notification carries no data block",
    "data"
    in notifier.notify_payload(
        {"notify_critical": False}, "notify.mobile_app_x", "Titel", "Bericht"
    ),
    False,
)

spoken = notifier.notify_payload(
    {"notify_critical": True, "notify_tts_targets": ["notify.samsung"]},
    "notify.samsung",
    "Titel",
    "Brand in Rotterdam.",
)
check("the Samsung route sends the TTS marker", spoken["message"], "TTS")
check("with the real text in tts_text", spoken["data"]["tts_text"], "Brand in Rotterdam.")
check("over the alarm stream at max", spoken["data"]["media_stream"], "alarm_stream_max")
check(
    "a target not on that list keeps the normal shape",
    notifier.notify_payload(
        {"notify_critical": True, "notify_tts_targets": ["notify.other"]},
        "notify.mobile_app_x",
        "Titel",
        "Bericht",
    )["message"],
    "Bericht",
)


# ── Monthly siren test ────────────────────────────────────────────────────────

check("Aug 2026 starts on a Saturday, so Monday the 3rd", siren.first_monday(2026, 8), 3)
check("Sep 2026 starts on a Tuesday, so Monday the 7th", siren.first_monday(2026, 9), 7)
check("Jun 2026 starts on a Monday, so the 1st", siren.first_monday(2026, 6), 1)
check("Feb 2027 starts on a Monday, so the 1st", siren.first_monday(2027, 2), 1)


def nxt(*args):
    """next_siren_test() for a naive local datetime."""
    return siren.next_siren_test(datetime(*args))


check("mid-month looks ahead to next month", nxt(2026, 8, 20), datetime(2026, 9, 7, 12, 0))
check("the morning of the day itself counts", nxt(2026, 8, 3, 9, 0), datetime(2026, 8, 3, 12, 0))
check("one second before is still today", nxt(2026, 8, 3, 11, 59, 59), datetime(2026, 8, 3, 12, 0))
check("exactly on the dot rolls forward", nxt(2026, 8, 3, 12, 0, 0), datetime(2026, 9, 7, 12, 0))
check("one second after rolls forward", nxt(2026, 8, 3, 12, 0, 1), datetime(2026, 9, 7, 12, 0))
check("December rolls into the next year", nxt(2026, 12, 20), datetime(2027, 1, 4, 12, 0))
check(
    "every month resolves to a Monday at noon",
    sorted({nxt(2026, m, 15).strftime("%a %H:%M") for m in range(1, 13)}),
    ["Mon 12:00"],
)


# ── Shipped sounds ────────────────────────────────────────────────────────────

builtin = audio_scan._scan_builtin_sync()
names = [item["name"] for item in builtin]
check("all shipped sounds are discovered", len(builtin), 6)
check("the slow whoop keeps its own label", "Slow whoop (evacuatie)" in names, True)
check("they are sorted on label, not filename", names, sorted(names, key=str.lower))
check(
    "each is served from the integration's own path",
    all(item["url"].startswith("/nl_alert_sounds/") for item in builtin),
    True,
)


# ── History retention ─────────────────────────────────────────────────────────
# _prune is pure list work, so it can be exercised on a bare instance.

log = history.NLAlertHistory.__new__(history.NLAlertHistory)
FakeDt.Now.value = datetime(2026, 8, 9, 12, 0)
recent = (FakeDt.utcnow() - timedelta(days=30)).isoformat()
old = (FakeDt.utcnow() - timedelta(days=400)).isoformat()
log._entries = [
    {"id": "recent", "recorded_at": recent},
    {"id": "old", "recorded_at": old},
    {"id": "broken", "recorded_at": "not-a-date"},
]
removed = log._prune()
check("pruning reports that it dropped something", removed, True)
check(
    "only entries past a year are dropped, unparseable ones are kept",
    [entry["id"] for entry in log._entries],
    ["recent", "broken"],
)
check("a second pass has nothing left to do", log._prune(), False)


# ── TV over ADB (pure helpers) ──────────────────────────────────────────────
# tv_adb imports adb_shell only inside the live-connection methods, so loading
# the module and exercising its parsing/packet helpers needs no dependency.

tv_adb = load("tv_adb")

check(
    "versionName is pulled from dumpsys output",
    tv_adb.parse_version_name(
        "  Package [nl.nlalert.tv] (abc):\n    versionCode=1\n    versionName=0.1.0\n"
    ),
    "0.1.0",
)
check(
    "a missing versionName returns None",
    tv_adb.parse_version_name("Unable to find package: nl.nlalert.tv"),
    None,
)
check(
    "an installed package is recognised from pm path",
    tv_adb.is_app_installed("package:/data/app/~~x==/nl.nlalert.tv-y==/base.apk"),
    True,
)
check("empty pm path means not installed", tv_adb.is_app_installed(""), False)
check(
    "a MAC is normalised to upper-case colon form, whatever the separators",
    tv_adb.normalise_mac("aa-bb-cc:00.11 22"),
    "AA:BB:CC:00:11:22",
)


def _raises_value_error(fn, *args) -> bool:
    try:
        fn(*args)
    except ValueError:
        return True
    return False


check(
    "a too-short MAC is rejected",
    _raises_value_error(tv_adb.normalise_mac, "aa:bb:cc"),
    True,
)

_packet = tv_adb.build_magic_packet("aa:bb:cc:00:11:22")
_target = bytes.fromhex("aabbcc001122")
check("the magic packet is 102 bytes", len(_packet), 102)
check("it opens with six 0xff bytes", _packet[:6], b"\xff" * 6)
check("it repeats the target MAC sixteen times", _packet[6:], _target * 16)
check(
    "the app package id is centralised in const",
    tv_adb.TV_APP_PACKAGE,
    "nl.nlalert.tv",
)


# ── TV storage model ────────────────────────────────────────────────────────

tv_store = load("tv_store")

_tv = tv_store.StoredTv.from_dict(
    {"host": " 192.168.1.50 ", "name": "Tv in woonkamer", "mac": "AA:BB:CC:00:11:22"}
)
check("host is trimmed on load", _tv.host, "192.168.1.50")
check("a blank field defaults to empty, not None", _tv.app_version, "")
check(
    "to_dict/from_dict round-trips",
    tv_store.StoredTv.from_dict(_tv.to_dict()),
    _tv,
)

_a = tv_store.StoredTv(host="192.168.1.51", name="Slaapkamer")
_b = tv_store.StoredTv(host="192.168.1.50", name="Woonkamer")
_list = tv_store.upsert_tv(tv_store.upsert_tv([], _a), _b)
check("upsert appends new TVs in order", [t.host for t in _list], ["192.168.1.51", "192.168.1.50"])

_updated = tv_store.upsert_tv(_list, tv_store.StoredTv(host="192.168.1.51", name="Bed", app_version="0.1.0"))
check(
    "re-adding a host updates in place and keeps its position",
    [(t.host, t.name) for t in _updated],
    [("192.168.1.51", "Bed"), ("192.168.1.50", "Woonkamer")],
)
check("find_tv locates by host", tv_store.find_tv(_updated, "192.168.1.50").name, "Woonkamer")
check("find_tv misses return None", tv_store.find_tv(_updated, "10.0.0.1"), None)
check(
    "remove_tv drops only the named host",
    [t.host for t in tv_store.remove_tv(_updated, "192.168.1.51")],
    ["192.168.1.50"],
)
check(
    "load_tvs reads the options key and ignores junk entries",
    [t.host for t in tv_store.load_tvs({"tvs": [{"host": "1.2.3.4"}, "nonsense"]})],
    ["1.2.3.4"],
)
check("load_tvs on empty options is empty", tv_store.load_tvs({}), [])

# CEC fields and kinds (0.34.0).
_plain = tv_store.StoredTv.from_dict({"host": "1.2.3.4"})
check("a TV defaults to the android kind", _plain.kind, "android")
check("an android TV is not CEC-only", _plain.is_cec_only, False)
check("cec_switch defaults to empty", _plain.cec_switch, "")
check(
    "an unknown kind falls back to android",
    tv_store.StoredTv.from_dict({"host": "x", "kind": "bogus"}).kind,
    "android",
)
check(
    "cec_switch is trimmed on load",
    tv_store.StoredTv.from_dict({"host": "1.2.3.4", "cec_switch": " switch.x "}).cec_switch,
    "switch.x",
)
_cec = tv_store.StoredTv.from_dict(
    {"host": "switch.tv_woonkamer", "kind": "cec", "cec_switch": "switch.tv_woonkamer"}
)
check("a cec TV is CEC-only", _cec.is_cec_only, True)
check(
    "a cec TV round-trips through to_dict/from_dict",
    tv_store.StoredTv.from_dict(_cec.to_dict()),
    _cec,
)


# ── TV APK fetch (pure helpers) ─────────────────────────────────────────────

tv_apk = load("tv_apk")

check(
    "the APK URL is built from the pinned version",
    tv_apk.apk_download_url("0.1.0"),
    "https://github.com/joohann/NL-Alert/releases/download/tv-v0.1.0/nl-alert-tv-0.1.0.apk",
)
check(
    "the cache path names the version",
    tv_apk.apk_cache_path("/config/nl_alert", "0.1.0"),
    "/config/nl_alert/nl-alert-tv-0.1.0.apk",
)
check("ZIP magic is recognised as an APK", tv_apk.looks_like_apk(b"PK\x03\x04\x14\x00"), True)
check("an HTML 404 body is not an APK", tv_apk.looks_like_apk(b"<!DOCTYPE html>"), False)
check("version parses to a comparable tuple", tv_apk.version_tuple("0.10.0"), (0, 10, 0))
check("an older installed version wants the update", tv_apk.update_available("0.1.0", "0.2.0"), True)
check("0.10 is newer than 0.9, so no update", tv_apk.update_available("0.10.0", "0.9.0"), False)
check("the pinned version is up to date", tv_apk.update_available("0.2.0", "0.2.0"), False)
check("an unknown installed version is not an update", tv_apk.update_available("", "0.2.0"), False)


# ── TV websocket commands (wiring, not I/O) ─────────────────────────────────────
# Loads tv_ws with HA stubbed and runs the command bodies against fakes. This is
# the net that would have caught the tv_update regression where the caller
# unpacked two values from a three-field result ("Unknown error" in the panel).

tv_store = load("tv_store")
tv_ws = load("tv_ws")


class _FakeStates:
    """A minimal state machine: only membership matters to the CEC path."""

    def __init__(self, present=("switch.tv_woonkamer",)):
        self._present = set(present)

    def get(self, entity_id):
        return object() if entity_id in self._present else None


class _FakeServices:
    """Records service calls so a test can assert the CEC turn_on happened."""

    def __init__(self):
        self.calls = []

    async def async_call(self, domain, service, data, blocking=False):
        self.calls.append((domain, service, data))


class _FakeHass:
    """Just enough hass for the command bodies: executor + owner lookup."""

    class _Auth:
        async def async_get_owner(self):
            return None  # no owner → _build_provision returns None (QR fallback)

    def __init__(self):
        self.auth = _FakeHass._Auth()
        self.states = _FakeStates()
        self.services = _FakeServices()
        self.data = {}

    async def _run(self, func, *args):
        return func(*args)

    def async_add_executor_job(self, func, *args):
        return self._run(func, *args)


class _FakeConn:
    """Records the single send_result / send_error the body makes."""

    def __init__(self):
        self.result = None
        self.error = None

    def send_result(self, _id, payload):
        self.result = payload

    def send_error(self, _id, code, message):
        self.error = (code, message)


class _FakeTvAdb:
    """Stand-in for tv_adb.TvAdb; records provisioning and never touches adb."""

    provision_should_fail = False

    def __init__(self, host, *, signer=None, auth_timeout_s=None):
        self.host = host
        self.provisioned = None

    async def connect(self):
        return None

    async def read_mac(self):
        return "aa:bb:cc:00:11:22"

    async def install_apk(self, path):
        return None

    async def app_version(self):
        return "0.2.0"

    async def provision_file(self, content, **kw):
        if _FakeTvAdb.provision_should_fail:
            raise tv_ws.tv_adb.TvAdbError("run-as geweigerd")
        self.provisioned = content

    async def close(self):
        return None


def _run(coro):
    return asyncio.new_event_loop().run_until_complete(coro)


# _install_and_probe returns a named result, and the fields are stable.
_orig_tvadb = tv_ws.tv_adb.TvAdb
tv_ws.tv_adb.TvAdb = _FakeTvAdb
try:
    _FakeTvAdb.provision_should_fail = False
    _res = _run(
        tv_ws._install_and_probe(
            _FakeHass(), "1.2.3.4", None, "/x/app.apk",
            read_mac=True, provision_text='{"base_url":"x"}',
        )
    )
    check("install result exposes named fields", _res._fields,
          ("mac", "version", "pair_result"))
    check("install result reports the probed version", _res.version, "0.2.0")
    check("provisioning success is recorded as paired", _res.pair_result, True)

    _FakeTvAdb.provision_should_fail = True
    _res_fail = _run(
        tv_ws._install_and_probe(
            _FakeHass(), "1.2.3.4", None, "/x/app.apk",
            read_mac=False, provision_text='{"base_url":"x"}',
        )
    )
    check("a failed provision keeps the error string, not a crash",
          isinstance(_res_fail.pair_result, str), True)
    _FakeTvAdb.provision_should_fail = False
finally:
    tv_ws.tv_adb.TvAdb = _orig_tvadb


# ws_tv_update and ws_tv_add run to a send_result (the regression raised instead).
_entry = object()
_known = tv_store.StoredTv(host="1.2.3.4", name="Bed", area="", mac="",
                           app_version="0.1.0", added_at="2026-01-01T00:00:00")

_orig = {
    "first_entry": tv_ws._first_entry,
    "stored": tv_ws._stored,
    "save": tv_ws._save,
    "cache_dir": tv_ws.cache_dir,
    "prepare_signer": tv_ws.prepare_signer,
    "ensure_apk": tv_ws.tv_apk.ensure_apk,
}
tv_ws._first_entry = lambda hass: _entry
tv_ws._stored = lambda entry: [_known]
tv_ws._save = lambda hass, entry, tvs: None
tv_ws.cache_dir = lambda hass: "/x"
tv_ws.tv_apk.ensure_apk = lambda cache: "/x/app.apk"


async def _signer(hass):
    return None


tv_ws.prepare_signer = _signer
tv_ws.tv_adb.TvAdb = _FakeTvAdb
try:
    conn = _FakeConn()
    _run(tv_ws.ws_tv_update(_FakeHass(), conn, {"id": 1, "host": "1.2.3.4"}))
    check("tv_update sends a result, not an Unknown error", conn.error, None)
    check("tv_update refreshes the stored version",
          conn.result and conn.result["tv"]["app_version"], "0.2.0")

    conn_add = _FakeConn()
    _run(tv_ws.ws_tv_add(_FakeHass(), conn_add,
                         {"id": 2, "host": "5.6.7.8", "name": "Woonkamer"}))
    check("tv_add sends a result, not an Unknown error", conn_add.error, None)
    # Owner is None in the fake, so auto-pair is skipped: not paired, with a hint.
    check("tv_add reports not-paired when HA cannot provision",
          conn_add.result and conn_add.result["paired"], False)
    check("tv_add explains the QR fallback when it cannot pair",
          bool(conn_add.result and conn_add.result.get("pair_detail")), True)

    # An unexpected (non-TvAdb) error must still reach the panel as readable
    # text, never bubble up as a bare "Unknown error".
    class _BoomTvAdb(_FakeTvAdb):
        async def connect(self):
            raise RuntimeError("iets onverwachts")

    tv_ws.tv_adb.TvAdb = _BoomTvAdb
    conn_boom = _FakeConn()
    _run(tv_ws.ws_tv_add(_FakeHass(), conn_boom,
                         {"id": 3, "host": "5.6.7.8", "name": "X"}))
    check("an unexpected error is caught, not raised", conn_boom.error is not None, True)
    check("the unexpected error reads as a readable tv_error",
          bool(conn_boom.error and conn_boom.error[0] == "tv_error"
               and conn_boom.error[1].startswith("Onverwachte fout")), True)
    tv_ws.tv_adb.TvAdb = _FakeTvAdb
finally:
    tv_ws._first_entry = _orig["first_entry"]
    tv_ws._stored = _orig["stored"]
    tv_ws._save = _orig["save"]
    tv_ws.cache_dir = _orig["cache_dir"]
    tv_ws.prepare_signer = _orig["prepare_signer"]
    tv_ws.tv_apk.ensure_apk = _orig["ensure_apk"]
    tv_ws.tv_adb.TvAdb = _orig_tvadb


# ── TV HDMI-CEC commands (0.34.0) ───────────────────────────────────────────────
# A CEC-only older TV is stored and tested without any ADB; the test turns the
# switch on. update/pair are refused for it, since it has no app.
_cec_known = tv_store.StoredTv(
    host="switch.tv_woonkamer", name="Woonkamer",
    kind="cec", cec_switch="switch.tv_woonkamer",
)
_orig_cec = {
    "first_entry": tv_ws._first_entry,
    "stored": tv_ws._stored,
    "save": tv_ws._save,
}
tv_ws._first_entry = lambda hass: _entry
tv_ws._save = lambda hass, entry, tvs: None
try:
    tv_ws._stored = lambda entry: []
    conn = _FakeConn()
    _run(tv_ws.ws_tv_add(_FakeHass(), conn, {
        "id": 1, "host": "switch.tv_woonkamer", "name": "Woonkamer",
        "kind": "cec", "cec_switch": "switch.tv_woonkamer",
    }))
    check("cec tv_add stores the TV without ADB", conn.error, None)
    check("cec tv_add records the cec kind",
          conn.result and conn.result["tv"]["kind"], "cec")

    conn_missing = _FakeConn()
    _run(tv_ws.ws_tv_add(_FakeHass(), conn_missing, {
        "id": 2, "host": "switch.ghost", "name": "X",
        "kind": "cec", "cec_switch": "switch.ghost",
    }))
    check("cec tv_add refuses a switch that does not exist",
          bool(conn_missing.error and conn_missing.error[0] == "tv_error"), True)

    tv_ws._stored = lambda entry: [_cec_known]
    hass_test = _FakeHass()
    conn_t = _FakeConn()
    _run(tv_ws.ws_tv_test(hass_test, conn_t, {"id": 3, "host": "switch.tv_woonkamer"}))
    check("cec tv_test succeeds", conn_t.error, None)
    check("cec tv_test turns the switch on and makes no ADB call",
          hass_test.services.calls,
          [("switch", "turn_on", {"entity_id": "switch.tv_woonkamer"})])

    conn_u = _FakeConn()
    _run(tv_ws.ws_tv_update(_FakeHass(), conn_u, {"id": 4, "host": "switch.tv_woonkamer"}))
    check("cec tv_update is refused (no app)",
          bool(conn_u.error and conn_u.error[0] == "tv_error"), True)

    conn_p = _FakeConn()
    _run(tv_ws.ws_tv_pair(_FakeHass(), conn_p, {"id": 5, "host": "switch.tv_woonkamer"}))
    check("cec tv_pair is refused (no app)",
          bool(conn_p.error and conn_p.error[0] == "tv_error"), True)
finally:
    tv_ws._first_entry = _orig_cec["first_entry"]
    tv_ws._stored = _orig_cec["stored"]
    tv_ws._save = _orig_cec["save"]


# An Android TV with a cec_switch turns the switch on *and* launches the app.
_android_cec = tv_store.StoredTv(
    host="192.168.1.51", name="Slaapkamer", app_version="0.2.0",
    kind="android", cec_switch="switch.tv_woonkamer",
)
_orig_ac = {
    "first_entry": tv_ws._first_entry,
    "stored": tv_ws._stored,
    "prepare_signer": tv_ws.prepare_signer,
}
tv_ws._first_entry = lambda hass: _entry
tv_ws._stored = lambda entry: [_android_cec]
tv_ws.prepare_signer = _signer
tv_ws.tv_adb.TvAdb = _FakeTvAdb


class _PresentAlertTvAdb(_FakeTvAdb):
    present_called = False

    async def present_alert(self, **kw):
        _PresentAlertTvAdb.present_called = True


tv_ws.tv_adb.TvAdb = _PresentAlertTvAdb
try:
    hass_ac = _FakeHass()
    conn_ac = _FakeConn()
    _run(tv_ws.ws_tv_test(hass_ac, conn_ac, {"id": 6, "host": "192.168.1.51"}))
    check("android+cec tv_test succeeds", conn_ac.error, None)
    check("android+cec tv_test turns the CEC switch on",
          hass_ac.services.calls,
          [("switch", "turn_on", {"entity_id": "switch.tv_woonkamer"})])
    check("android+cec tv_test also launches the app over ADB",
          _PresentAlertTvAdb.present_called, True)
finally:
    tv_ws._first_entry = _orig_ac["first_entry"]
    tv_ws._stored = _orig_ac["stored"]
    tv_ws.prepare_signer = _orig_ac["prepare_signer"]
    tv_ws.tv_adb.TvAdb = _orig_tvadb


# ── The alert the TV shows, and the silent test (0.35.0) ─────────────────────
tv_alert = sys.modules["nl_alert_under_test.tv_alert"]
tv_view = sys.modules["nl_alert_under_test.tv_view"]
_const = sys.modules["nl_alert_under_test.const"]

_local = {"id": "L", "message": "lokaal", "type": "alert", "scope": "local",
          "stop_at": "2026-12-27T12:00:00Z"}
_national = {"id": "N", "message": "landelijk", "type": "alert", "scope": "national"}
_far = {"id": "F", "message": "ver weg", "type": "alert", "scope": "elsewhere"}
_feed_test = {"id": "T", "message": "test", "type": "test", "scope": "elsewhere"}


def _current_id(active):
    found = tv_alert.current_alert({"active": active})
    return found and found["id"]


check("the TV shows a local alert before a newer national one",
      _current_id([_national, _local]), "L")
check("the TV shows a national alert", _current_id([_far, _national]), "N")
check("the TV shows a test from the feed", _current_id([_far, _feed_test]), "T")
check("the TV ignores an alert elsewhere", _current_id([_far]), None)
check("the TV survives missing data", tv_alert.current_alert(None), None)


class _FakeCoordinator:
    latitude, longitude = 52.0, 5.0

    def __init__(self, active):
        self.data = {"active": active}


class _FakeRequest:
    def __init__(self, **query):
        self.query = query


def _view_get(hass, **query):
    return _run(tv_view.NLAlertTvView(hass).get(_FakeRequest(**query)))


check("the TV endpoint needs a login", tv_view.NLAlertTvView.requires_auth, True)
check("an unloaded integration is an error, not 'no alert'",
      _view_get(_FakeHass())[0], 503)

_vh = _FakeHass()
_vh.data[_const.DOMAIN] = {"entry": _FakeCoordinator([])}
check("no alert is an explicit empty answer", _view_get(_vh), (200, {"alert": None}))
check("an unknown test id shows nothing",
      _view_get(_vh, test="abc"), (200, {"alert": None}))

_loud = tv_view.tv_tests(_vh).start()
check("a test sounds the alarm by default",
      _view_get(_vh, test=_loud.test_id)[1]["alert"]["silent"], False)
tv_view.tv_tests(_vh).finish(_loud)

_t = tv_view.tv_tests(_vh).start(silent=True)
_shown = _view_get(_vh, test=_t.test_id)[1]["alert"]
check("a silent test alert is silent, short and marked as a test",
      (_shown["silent"], _shown["seconds"], _shown["type"], _shown["test"]),
      (True, 30, "test", True))
check("a test alert is centred on home",
      (_shown["latitude"], _shown["longitude"]), (52.0, 5.0))
check("fetching the test is noticed", _t.fetched.is_set(), True)

_vh.data[_const.DOMAIN] = {"entry": _FakeCoordinator([_local])}
_real = _view_get(_vh, test=_t.test_id)[1]["alert"]
check("a real alert wins over a running test, with its sound",
      (_real["id"], _real["silent"], _real["seconds"], _real["stop_at"]),
      ("L", False, None, "2026-12-27T12:00:00Z"))
_vh.data[_const.DOMAIN] = {"entry": _FakeCoordinator([])}
tv_view.tv_tests(_vh).finish(_t)
check("a finished test shows nothing any more",
      _view_get(_vh, test=_t.test_id), (200, {"alert": None}))


# Changing a TV: a new address keeps the record, its place and its app version.
_edit_tvs = [
    tv_store.StoredTv(host="10.0.0.1", name="A", app_version="0.3.0", mac="m"),
    tv_store.StoredTv(host="10.0.0.2", name="B"),
    tv_store.StoredTv(host="switch.old", name="C", kind="cec", cec_switch="switch.old"),
]


def _edit(**msg):
    saved = (tv_ws._first_entry, tv_ws._stored, tv_ws._save)
    written = []
    tv_ws._first_entry = lambda hass: _entry
    tv_ws._stored = lambda entry: list(_edit_tvs)
    tv_ws._save = lambda hass, entry, tvs: written.extend(tvs)
    try:
        conn = _FakeConn()
        _run(tv_ws.ws_tv_edit(_FakeHass(), conn, {"id": 1, **msg}))
        return conn, written
    finally:
        tv_ws._first_entry, tv_ws._stored, tv_ws._save = saved


_c, _w = _edit(host="10.0.0.1", new_host="10.0.0.9", name="Zolder", area="Zolder")
check("a TV keeps its place, app and MAC at a new address",
      (_w[0].host, _w[0].name, _w[0].app_version, _w[0].mac, len(_w)),
      ("10.0.0.9", "Zolder", "0.3.0", "m", 3))
_c, _w = _edit(host="10.0.0.1", new_host="10.0.0.2")
check("a TV cannot take another TV's address", (bool(_c.error), _w), (True, []))
_c, _w = _edit(host="switch.old", cec_switch="switch.tv_woonkamer", name="C")
check("an older TV follows its new switch",
      (_w[2].host, _w[2].cec_switch), ("switch.tv_woonkamer", "switch.tv_woonkamer"))
_c, _w = _edit(host="switch.old", cec_switch="")
check("an older TV cannot lose its switch", (bool(_c.error), _w), (True, []))
_c, _w = _edit(host="10.0.0.1", cec_switch="switch.ghost")
check("a new switch must exist", (bool(_c.error), _w), (True, []))
_c, _w = _edit(host="10.0.0.7")
check("an unknown TV cannot be changed", _c.error and _c.error[0], "not_found")

# The steps the panel shows while adding.
_steps = []
_saved_tv = tv_ws.tv_adb.TvAdb
tv_ws.tv_adb.TvAdb = _FakeTvAdb
try:
    _run(tv_ws._install_and_probe(
        _FakeHass(), "1.2.3.4", None, "/x/app.apk", read_mac=False,
        provision_text="{}", auth_timeout_s=45, on_step=_steps.append))
finally:
    tv_ws.tv_adb.TvAdb = _saved_tv
check("adding reports its steps in order", _steps, ["connect", "install", "pair"])
_ph = _FakeHass()
tv_ws._progress(_ph)["1.2.3.4"] = "install"
_c = _FakeConn()
_run(tv_ws.ws_tv_progress(_ph, _c, {"id": 1, "host": "1.2.3.4"}))
check("the panel can ask for the step", _c.result, {"step": "install"})


# The launch command itself.
class _ShellTv(tv_ws.tv_adb.TvAdb):
    def __init__(self):
        self.commands = []

    async def shell(self, command, **kw):
        self.commands.append(command)
        return "Starting: Intent"


_shell_tv = _ShellTv()
_run(_shell_tv.launch_app())
_run(_shell_tv.launch_app("ab12"))
check("a real alert restarts an app that is already open",
      "--activity-clear-top" in _shell_tv.commands[0], True)
check("a real alert carries no test id", "test_id" in _shell_tv.commands[0], False)
check("a test passes its id",
      _shell_tv.commands[1].endswith("--es test_id ab12"), True)
try:
    _run(_shell_tv.launch_app("a; reboot"))
    _refused = False
except tv_ws.tv_adb.TvAdbError:
    _refused = True
check("a test id cannot carry a shell command", _refused, True)


# The panel command, with a TV that does or does not fetch.
class _FetchingTv(_FakeTvAdb):
    fetches = True
    hass = None
    test_id = None
    silent = None

    async def present_alert(self, *, mac=None, test_id=None):
        _FetchingTv.test_id = test_id
        if self.fetches and test_id:
            _, reply = await tv_view.NLAlertTvView(self.hass).get(
                _FakeRequest(test=test_id))
            _FetchingTv.silent = reply["alert"]["silent"]


def _panel_test(app_version, fetches, **extra):
    hass = _FetchingTv.hass = _FakeHass()
    hass.data[_const.DOMAIN] = {"entry": _FakeCoordinator([])}
    _FetchingTv.fetches, _FetchingTv.test_id = fetches, None
    tv = tv_store.StoredTv(host="1.2.3.4", name="Tv", app_version=app_version)
    saved = (tv_ws._first_entry, tv_ws._stored, tv_ws.prepare_signer,
             tv_ws.tv_adb.TvAdb, tv_ws.TV_TEST_FETCH_TIMEOUT)
    tv_ws._first_entry = lambda hass: _entry
    tv_ws._stored = lambda entry: [tv]
    tv_ws.prepare_signer = _signer
    tv_ws.tv_adb.TvAdb = _FetchingTv
    tv_ws.TV_TEST_FETCH_TIMEOUT = 0.05
    try:
        conn = _FakeConn()
        _run(tv_ws.ws_tv_test(hass, conn, {"id": 1, "host": "1.2.3.4", **extra}))
        return conn, hass
    finally:
        (tv_ws._first_entry, tv_ws._stored, tv_ws.prepare_signer,
         tv_ws.tv_adb.TvAdb, tv_ws.TV_TEST_FETCH_TIMEOUT) = saved


_c, _h = _panel_test(_const.TV_APP_VERSION, True)
check("the test succeeds once the TV fetched it", _c.result,
      {"success": True, "shown": True})
check("the panel's Test has sound", _FetchingTv.silent, False)
_panel_test(_const.TV_APP_VERSION, True, silent=True)
check("the panel's silent test has none", _FetchingTv.silent, True)
check("the test is cleaned up afterwards", tv_view.tv_tests(_h)._running, {})
_c, _h = _panel_test(_const.TV_APP_VERSION, False)
check("a TV that does not fetch is reported",
      bool(_c.error and "niet opgehaald" in _c.error[1]), True)
_c, _h = _panel_test("0.2.0", True)
check("an older app is only opened, and says so",
      (_c.result, _FetchingTv.test_id), ({"success": True, "shown": False}, None))

# Both sides must agree on the path and the launch extras.
_app_config = os.path.join(
    COMPONENT, "..", "..", "android-tv/app/src/main/kotlin/nl/nlalert/tv/config/AppConfig.kt"
)
if os.path.isfile(_app_config):  # absent in an installed copy
    with open(_app_config, encoding="utf-8") as _handle:
        _kt = _handle.read()
    check("the app and the integration use the same names",
          all(f'"{v}"' in _kt for v in (
              _const.TV_ALERT_URL, _const.TV_EXTRA_FROM_HA, _const.TV_EXTRA_TEST_ID)),
          True)


# ── Result ────────────────────────────────────────────────────────────────────

print()
if failures:
    print(f"{len(failures)} FAILED, {passed} passed\n")
    for failure in failures:
        print(failure)
    sys.exit(1)
print(f"all {passed} checks passed")
