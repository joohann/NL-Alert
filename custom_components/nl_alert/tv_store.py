"""The set of Android TVs the integration knows, kept in entry options.

Pure data handling, **no Home Assistant imports**: the websocket layer
(fragment 3) reads ``entry.options[CONF_TVS]`` with :func:`load_tvs`, mutates
the list with the helpers here, and writes it back with
``async_update_entry(entry, options={**entry.options, CONF_TVS: dump_tvs(...)})``.

A TV is keyed by its ``host`` (IP). Re-adding the same host updates the
existing record in place and keeps its position, so the panel list does not
reshuffle when a TV is re-paired or its app is updated.

New in 0.32.0 (TV onboarding, fragment 2: storage model).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

from .const import CONF_TVS


@dataclass(frozen=True, slots=True)
class StoredTv:
    """One paired Android TV."""

    host: str
    name: str = ""
    area: str = ""
    mac: str = ""
    app_version: str = ""
    added_at: str = ""

    @classmethod
    def from_dict(cls, data: dict) -> "StoredTv":
        """Build from a stored dict, ignoring unknown keys and filling blanks."""
        return cls(
            host=str(data.get("host", "")).strip(),
            name=str(data.get("name", "")),
            area=str(data.get("area", "")),
            mac=str(data.get("mac", "")),
            app_version=str(data.get("app_version", "")),
            added_at=str(data.get("added_at", "")),
        )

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


def remove_tv(tvs: list[StoredTv], host: str) -> list[StoredTv]:
    """Return a new list without the entry for ``host``."""
    host = (host or "").strip()
    return [tv for tv in tvs if tv.host != host]
