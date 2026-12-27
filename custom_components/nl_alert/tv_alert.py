"""What the TV app shows: the live alert, or a test alert.

The app used to look up two entities by a fixed entity_id. Home Assistant
names entities in the user's language and lets people rename them, so on many
installs those ids did not exist and the app never showed an alert. It now
asks the integration itself (see :mod:`tv_view`), which always knows.

A test takes the same route as a real alert: Home Assistant opens the app,
and the app fetches what to show. Because the fetch is seen here, the panel
can tell whether the alert really reached the TV.

HA-free, so the offline checks run it without Home Assistant.

New in 0.35.0.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
import secrets
from typing import Any

from .const import (
    DEFAULT_TEST_MESSAGE,
    SCOPE_LOCAL,
    SCOPE_NATIONAL,
    TV_TEST_SECONDS,
)


def current_alert(data: dict[str, Any] | None) -> dict[str, Any] | None:
    """The active alert to show: one for this address first, then the rest.

    The same alerts the coordinator raises the alarm for: local, national,
    or marked as a test by the feed. ``active`` is sorted newest first.
    """
    active = (data or {}).get("active") or []
    for scope in (SCOPE_LOCAL, SCOPE_NATIONAL):
        for alert in active:
            if alert.get("scope") == scope:
                return alert
    return next((a for a in active if a.get("type") == "test"), None)


def alert_payload(
    alert: dict[str, Any], latitude: float, longitude: float
) -> dict[str, Any]:
    """The live alert as the app receives it."""
    return {
        "id": alert.get("id"),
        "message": alert.get("message"),
        "type": alert.get("type"),
        "scope": alert.get("scope"),
        "start_at": alert.get("start_at"),
        "stop_at": alert.get("stop_at"),
        "latitude": latitude,
        "longitude": longitude,
        "test": False,
        "silent": False,
        "seconds": None,
    }


@dataclass
class TvTest:
    """One running test: what to show, and whether the TV came to get it."""

    test_id: str
    message: str
    silent: bool = False
    fetched: asyncio.Event = field(default_factory=asyncio.Event)

    def payload(self, latitude: float, longitude: float) -> dict[str, Any]:
        """The test alert as the app receives it: short-lived, silent on request."""
        return {
            **alert_payload(
                {"id": self.test_id, "message": self.message, "type": "test"},
                latitude,
                longitude,
            ),
            "scope": SCOPE_LOCAL,
            "test": True,
            "silent": self.silent,
            "seconds": TV_TEST_SECONDS,
        }


class TvTests:
    """The tests that are running right now, one per TV."""

    def __init__(self) -> None:
        """Start without any test."""
        self._running: dict[str, TvTest] = {}

    def start(self, *, silent: bool = False) -> TvTest:
        """Begin a test under a fresh, unguessable id."""
        test = TvTest(secrets.token_hex(8), DEFAULT_TEST_MESSAGE, silent)
        self._running[test.test_id] = test
        return test

    def get(self, test_id: str | None) -> TvTest | None:
        """The running test with this id, if any."""
        return self._running.get(test_id or "")

    def finish(self, test: TvTest) -> None:
        """Forget a test, so its id no longer shows anything."""
        self._running.pop(test.test_id, None)

    async def wait_fetched(self, test: TvTest, timeout: float) -> bool:
        """Whether the TV fetched the test alert within ``timeout`` seconds."""
        try:
            await asyncio.wait_for(test.fetched.wait(), timeout)
        except asyncio.TimeoutError:
            return False
        return True


def answer(
    data: dict[str, Any] | None,
    latitude: float,
    longitude: float,
    test: TvTest | None,
) -> dict[str, Any]:
    """The reply to the app. A live alert always wins over a test."""
    if test is not None:
        test.fetched.set()
    live = current_alert(data)
    if live is not None:
        return {"alert": alert_payload(live, latitude, longitude)}
    if test is not None:
        return {"alert": test.payload(latitude, longitude)}
    return {"alert": None}
