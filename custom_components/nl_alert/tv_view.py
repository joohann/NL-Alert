"""The HTTP endpoint the TV app reads its alert from.

Needs a valid Home Assistant token, like every other API call; the app got
one when it was paired.

New in 0.35.0.
"""
from __future__ import annotations

from http import HTTPStatus

from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant

from .const import DOMAIN, TV_ALERT_URL
from .tv_alert import TvTests, answer

_TESTS_KEY = f"{DOMAIN}_tv_tests"
_VIEW_KEY = f"{DOMAIN}_tv_view"


def tv_tests(hass: HomeAssistant) -> TvTests:
    """The running TV tests, shared by the panel command and the endpoint."""
    return hass.data.setdefault(_TESTS_KEY, TvTests())


class NLAlertTvView(HomeAssistantView):
    """Gives the TV app the alert to show right now."""

    url = TV_ALERT_URL
    name = "api:nl_alert:tv_alert"
    requires_auth = True

    def __init__(self, hass: HomeAssistant) -> None:
        """Remember where the alerts live."""
        self._hass = hass

    async def get(self, request):
        """Answer with the live alert, a running test, or nothing."""
        coordinator = next(iter(self._hass.data.get(DOMAIN, {}).values()), None)
        if coordinator is None:
            return self.json_message(
                "NL-Alert is not loaded", HTTPStatus.SERVICE_UNAVAILABLE
            )
        test = tv_tests(self._hass).get(request.query.get("test"))
        return self.json(
            answer(
                coordinator.data, coordinator.latitude, coordinator.longitude, test
            )
        )


def async_register_tv_view(hass: HomeAssistant) -> None:
    """Register the endpoint once; it outlives a reload of the integration."""
    if hass.data.get(_VIEW_KEY):
        return
    hass.http.register_view(NLAlertTvView(hass))
    hass.data[_VIEW_KEY] = True
