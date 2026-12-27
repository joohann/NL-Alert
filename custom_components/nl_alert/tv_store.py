"""The set of Android TVs the integration knows, kept in entry options.

Pure data handling, **no Home Assistant imports**: the websocket layer
(fragment 3) reads ``entry.options[CONF_TVS]`` with :func:`load_tvs`, mutates
the list with the helpers here, and writes it back with
``async_update_entry(entry, options={**entry.options, CONF_TVS: dump_tvs(...)})``.

A TV is keyed by its ``host``. Re-adding the same host updates the
existing record in place and keeps its position, so the panel list does not
reshuffle when a TV is re-paired or its app is updated.

Two kinds of TV live in the same list (``kind``):

* ``"android"`` (default): an Android TV that runs the NL-Alert app, installed
  and launched over ADB. Its ``host`` is the TV's IP. It may *also* carry a
  ``cec_switch`` so the integration can physically power the set on over
  HDMI-CEC before launching the app, which keeps working even when ADB does
  not.
* ``"cec"``: an older TV that cannot run the app. It has no IP and no ADB; the
  integration only turns on its ``cec_switch`` when an alert fires. Such a TV
  is keyed by that switch's ``entity_id`` (stored in ``host``), which is the
  one value guaranteed present and unique for it.

New in 0.32.0 (TV onboarding, fragment 2: storage model).
Extended in 0.34.0 (HDMI-CEC: ``kind`` + ``cec_switch``).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

from .const import CONF_TVS, TV_KIND_ANDROID, TV_KIND_CEC


@dataclass(frozen=True, slots=True)
class StoredTv:
    """One TV the integration knows: an Android TV, or a CEC-only older set."""

    host: str
    name: str = ""
    area: str = ""
    mac: str = ""
    app_version: str = ""
    added_at: str = ""
    kind: str = TV_KIND_ANDROID
    cec_switch: str = ""

    @classmethod
    def from_dict(cls, data: dict) -> "StoredTv":
        """Build from a stored dict, ignoring unknown keys and filling blanks."""
        kind = str(data.get("kind", "") or "").strip().lower()
        if kind not in (TV_KIND_ANDROID, TV_KIND_CEC):
            kind = TV_KIND_ANDROID
        return cls(
            host=str(data.get("host", "")).strip(),
            name=str(data.get("name", "")),
            area=str(data.get("area", "")),
            mac=str(data.get("mac", "")),
            app_version=str(data.get("app_version", "")),
            added_at=str(data.get("added_at", "")),
            kind=kind,
            cec_switch=str(data.get("cec_switch", "") or "").strip(),
        )

    @property
    def is_cec_only(self) -> bool:
        """True for an older CEC-only TV (no app, no ADB)."""
        return self.kind == TV_KIND_CEC

    def to_dict(self) -> dict:
        return asdict(self)


def load_tvs(options: dict | None) -> list[StoredTv]:
    """Read the stored TVs from a merged/options dict (missing or wrong → empty)."""
    raw = (options or {}).get(CONF_TVS) or []
    if not isinstance(raw, list):
        return []
    return [StoredTv.from_dict(item) for item in raw if isinstance(item, dict)]


def dump_tvs(tvs: list[StoredTv]) -> list[dict]:
    """Serialise for storage in entry options."""
    return [tv.to_dict() for tv in tvs]


def find_tv(tvs: list[StoredTv], host: str) -> StoredTv | None:
    host = (host or "").strip()
    return next((tv for tv in tvs if tv.host == host), None)


def upsert_tv(tvs: list[StoredTv], tv: StoredTv) -> list[StoredTv]:
    """Return a new list with ``tv`` replacing a same-host entry, else appended."""
    replaced = False
    result: list[StoredTv] = []
    for existing in tvs:
        if existing.host == tv.host:
            result.append(tv)
            replaced = True
        else:
            result.append(existing)
    if not replaced:
        result.append(tv)
    return result


def replace_tv(tvs: list[StoredTv], host: str, tv: StoredTv) -> list[StoredTv]:
    """Return a new list with the entry for ``host`` replaced, in its place.

    Unlike :func:`upsert_tv` the replacement may have another host, which is
    how a TV that got a new IP address is kept instead of added again.
    """
    host = (host or "").strip()
    return [tv if existing.host == host else existing for existing in tvs]


def remove_tv(tvs: list[StoredTv], host: str) -> list[StoredTv]:
    """Return a new list without the entry for ``host``."""
    host = (host or "").strip()
    return [tv for tv in tvs if tv.host != host]
