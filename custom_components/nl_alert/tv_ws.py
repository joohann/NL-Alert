"""Websocket commands for the panel's "Tv's" tab.

These wire the pure pieces together: :mod:`tv_store` (what TVs we know, kept in
``entry.options[CONF_TVS]``), :mod:`tv_apk` (fetch the APK from the GitHub
release), and :mod:`tv_adb` (push, wake and launch over ADB). All of them are
HA-free; this module is the only one that touches Home Assistant.

Blocking work is kept off the event loop: the APK download and the one-time
ADB key generation run in an executor; only the genuinely async ADB network
calls run in the loop.

Commands (all admin-only except tv_list):
  nl_alert/tv_list    → stored TVs + whether each is behind the pinned version
  nl_alert/tv_add     → download APK, install on the TV, auto-pair, remember it
  nl_alert/tv_update  → reinstall the pinned APK, refresh the stored version
  nl_alert/tv_remove  → forget a TV (does not uninstall the app)
  nl_alert/tv_test    → wake the TV and open the app, to verify pairing
  nl_alert/tv_pair    → (re)pair a known TV over ADB without reinstalling

Auto-pairing mints an OAuth refresh token on the owner account and writes it
into the app over ADB (see :func:`_build_provision`), so the TV skips the
on-screen QR login; the QR flow stays as the fallback.

New in 0.32.0 (TV onboarding).
"""
from __future__ import annotations

import json
import logging
from typing import NamedTuple

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.network import NoURLAvailableError, get_url
from homeassistant.util import dt as dt_util

from .const import CONF_TVS, DOMAIN, TV_APP_VERSION, TV_OAUTH_CLIENT_ID
from . import tv_adb, tv_apk, tv_store

_LOGGER = logging.getLogger(__name__)


# ── Paths and small helpers ─────────────────────────────────────────────────


def cache_dir(hass: HomeAssistant) -> str:
    """Directory under /config where the APK is cached."""
    return hass.config.path(DOMAIN, "tv")


def adbkey_path(hass: HomeAssistant) -> str:
    """Path to this HA's ADB key pair (generated once, reused for every TV)."""
    return hass.config.path(DOMAIN, "adbkey")


def _first_entry(hass: HomeAssistant) -> ConfigEntry | None:
    entries = hass.config_entries.async_entries(DOMAIN)
    return entries[0] if entries else None


def _stored(entry: ConfigEntry) -> list[tv_store.StoredTv]:
    return tv_store.load_tvs({**entry.data, **entry.options})


def _save(hass: HomeAssistant, entry: ConfigEntry, tvs: list[tv_store.StoredTv]) -> None:
    new_options = {**entry.options, CONF_TVS: tv_store.dump_tvs(tvs)}
    hass.config_entries.async_update_entry(entry, options=new_options)


def _tv_payload(tv: tv_store.StoredTv) -> dict:
    """One stored TV as the panel sees it, with the update flag computed."""
    return {
        **tv.to_dict(),
        "expected_version": TV_APP_VERSION,
        "update_available": tv_apk.update_available(tv.app_version, TV_APP_VERSION),
    }


async def prepare_signer(hass: HomeAssistant):
    """Generate (first run) and load the ADB signer, off the event loop."""
    path = adbkey_path(hass)

    def _build():
        tv_adb.ensure_adb_key(path)
        return tv_adb.load_signer(path)

    return await hass.async_add_executor_job(_build)


async def _build_provision(hass: HomeAssistant) -> str | None:
    """JSON the app imports to pair itself, or ``None`` when HA cannot build it.

    Mints a short-lived access token plus a refresh token on the owner account,
    tied to :data:`TV_OAUTH_CLIENT_ID`, and pairs it with an internal URL the TV
    can reach on the LAN. Returns ``None`` (auto-pairing simply skipped, QR flow
    stays available) when there is no owner account or no internal URL.
    """
    user = await hass.auth.async_get_owner()
    if user is None:
        _LOGGER.warning("NL-Alert: no owner account; cannot auto-pair the TV")
        return None
    try:
        base_url = get_url(
            hass,
            allow_external=False,
            allow_cloud=False,
            allow_ip=True,
            prefer_external=False,
        )
    except NoURLAvailableError:
        base_url = ""
    if not base_url:
        _LOGGER.warning("NL-Alert: no internal URL; cannot auto-pair the TV")
        return None

    refresh = await hass.auth.async_create_refresh_token(
        user, client_id=TV_OAUTH_CLIENT_ID, client_name="NL-Alert TV"
    )
    access = hass.auth.async_create_access_token(refresh)
    return json.dumps(
        {
            "base_url": base_url,
            "client_id": TV_OAUTH_CLIENT_ID,
            "refresh_token": refresh.token,
            "access_token": access,
            "expires_in": int(refresh.access_token_expiration.total_seconds()),
            "server_name": hass.config.location_name or "Home Assistant",
        }
    )


class InstallResult(NamedTuple):
    """Outcome of an install-and-pair run.

    Callers read the fields by name (``res.version``) rather than unpacking a
    tuple positionally, so adding or reordering a field can never silently
    break a caller that expected a different arity.
    """

    mac: str | None
    version: str | None
    pair_result: bool | str | None


async def _install_and_probe(
    hass: HomeAssistant,
    host: str,
    signer,
    apk_path: str,
    *,
    read_mac: bool,
    provision_text: str | None = None,
) -> InstallResult:
    """Connect, optionally read the MAC, install the APK, optionally pair.

    Returns ``(mac, version, pair_result)`` where ``pair_result`` is ``None``
    when pairing was not attempted, ``True`` when it succeeded, or an error
    string when the install worked but writing the pairing file did not (so the
    caller can still remember the TV and report the pairing problem).

    Raises :class:`tv_adb.TvAdbAuthError` when the TV has not yet accepted the
    on-screen debugging prompt, or :class:`tv_adb.TvAdbError` on any other ADB
    failure during connect/install. Always closes the connection.
    """
    tv = tv_adb.TvAdb(host, signer=signer)
    await tv.connect()
    try:
        mac = None
        if read_mac:
            try:
                mac = await tv.read_mac()
            except tv_adb.TvAdbError:
                mac = None
        await tv.install_apk(apk_path)
        version = await tv.app_version()
        pair_result: bool | str | None = None
        if provision_text is not None:
            try:
                await tv.provision_file(provision_text)
                pair_result = True
            except tv_adb.TvAdbError as err:
                pair_result = str(err)
        return InstallResult(mac, version, pair_result)
    finally:
        await tv.close()


def _send_adb_error(connection, msg_id, err: Exception) -> None:
    """Map an ADB/APK failure to a stable error code the panel can branch on."""
    if isinstance(err, tv_adb.TvAdbAuthError):
        connection.send_error(
            msg_id,
            "auth_required",
            "De tv heeft deze Home Assistant nog niet toegestaan. "
            "Accepteer 'Debuggen via dit apparaat toestaan?' op het tv-scherm "
            "en probeer het opnieuw.",
        )
    elif isinstance(err, tv_apk.TvApkError):
        connection.send_error(msg_id, "apk_error", str(err))
    else:
        connection.send_error(msg_id, "tv_error", str(err))


# ── Commands ─────────────────────────────────────────────────────────────────


@websocket_api.websocket_command({vol.Required("type"): "nl_alert/tv_list"})
@websocket_api.async_response
async def ws_tv_list(hass: HomeAssistant, connection, msg) -> None:
    """Return the stored TVs with the pinned/expected app version."""
    entry = _first_entry(hass)
    if entry is None:
        connection.send_error(msg["id"], "not_found", "NL-Alert is niet ingesteld")
        return
    connection.send_result(
        msg["id"],
        {
            "expected_version": TV_APP_VERSION,
            "tvs": [_tv_payload(tv) for tv in _stored(entry)],
        },
    )


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "nl_alert/tv_add",
        vol.Required("host"): vol.All(str, vol.Length(min=3, max=64)),
        vol.Optional("name", default=""): str,
        vol.Optional("area", default=""): str,
        vol.Optional("mac", default=""): str,
    }
)
@websocket_api.async_response
async def ws_tv_add(hass: HomeAssistant, connection, msg) -> None:
    """Install the app on a TV over ADB and remember it."""
    entry = _first_entry(hass)
    if entry is None:
        connection.send_error(msg["id"], "not_found", "NL-Alert is niet ingesteld")
        return

    host = msg["host"].strip()
    given_mac = (msg.get("mac") or "").strip()

    try:
        apk_path = await hass.async_add_executor_job(
            tv_apk.ensure_apk, cache_dir(hass)
        )
        signer = await prepare_signer(hass)
        provision_text = await _build_provision(hass)
        res = await _install_and_probe(
            hass,
            host,
            signer,
            apk_path,
            read_mac=not given_mac,
            provision_text=provision_text,
        )
        mac, version, pair_result = res.mac, res.version, res.pair_result
    except (tv_adb.TvAdbError, tv_apk.TvApkError) as err:
        _LOGGER.warning("NL-Alert: adding TV %s failed: %s", host, err)
        _send_adb_error(connection, msg["id"], err)
        return

    mac_value = given_mac
    if not mac_value and mac:
        try:
            mac_value = tv_adb.normalise_mac(mac)
        except ValueError:
            mac_value = ""

    tv = tv_store.StoredTv(
        host=host,
        name=msg.get("name") or host,
        area=msg.get("area") or "",
        mac=mac_value,
        app_version=version or "",
        added_at=dt_util.utcnow().isoformat(),
    )
    _save(hass, entry, tv_store.upsert_tv(_stored(entry), tv))

    paired = pair_result is True
    result = {"success": True, "tv": _tv_payload(tv), "paired": paired}
    if not paired:
        # Install worked; auto-pairing did not. Tell the panel so it can point
        # the user to the on-screen QR login as a fallback.
        if pair_result is None and provision_text is None:
            result["pair_detail"] = (
                "Automatisch koppelen niet mogelijk (geen eigenaar-account of "
                "geen interne Home Assistant-URL). Koppel op de tv via de QR-code."
            )
        elif isinstance(pair_result, str):
            result["pair_detail"] = (
                f"App ge\u00efnstalleerd, maar automatisch koppelen mislukte: "
                f"{pair_result}. Koppel op de tv via de QR-code."
            )
    connection.send_result(msg["id"], result)


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "nl_alert/tv_update",
        vol.Required("host"): vol.All(str, vol.Length(min=3, max=64)),
    }
)
@websocket_api.async_response
async def ws_tv_update(hass: HomeAssistant, connection, msg) -> None:
    """Reinstall the pinned APK on a known TV and refresh its stored version."""
    entry = _first_entry(hass)
    if entry is None:
        connection.send_error(msg["id"], "not_found", "NL-Alert is niet ingesteld")
        return

    host = msg["host"].strip()
    existing = tv_store.find_tv(_stored(entry), host)
    if existing is None:
        connection.send_error(msg["id"], "not_found", "Deze tv is niet bekend")
        return

    try:
        apk_path = await hass.async_add_executor_job(
            tv_apk.ensure_apk, cache_dir(hass)
        )
        signer = await prepare_signer(hass)
        provision_text = await _build_provision(hass)
        res = await _install_and_probe(
            hass, host, signer, apk_path, read_mac=False, provision_text=provision_text
        )
        version, pair_result = res.version, res.pair_result
    except (tv_adb.TvAdbError, tv_apk.TvApkError) as err:
        _LOGGER.warning("NL-Alert: updating TV %s failed: %s", host, err)
        _send_adb_error(connection, msg["id"], err)
        return

    from dataclasses import replace  # noqa: PLC0415

    updated = replace(existing, app_version=version or existing.app_version)
    _save(hass, entry, tv_store.upsert_tv(_stored(entry), updated))
    connection.send_result(
        msg["id"],
        {"success": True, "tv": _tv_payload(updated), "paired": pair_result is True},
    )


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "nl_alert/tv_remove",
        vol.Required("host"): vol.All(str, vol.Length(min=3, max=64)),
    }
)
@websocket_api.async_response
async def ws_tv_remove(hass: HomeAssistant, connection, msg) -> None:
    """Forget a TV. The app is left installed on the device."""
    entry = _first_entry(hass)
    if entry is None:
        connection.send_error(msg["id"], "not_found", "NL-Alert is niet ingesteld")
        return
    host = msg["host"].strip()
    _save(hass, entry, tv_store.remove_tv(_stored(entry), host))
    connection.send_result(msg["id"], {"success": True})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "nl_alert/tv_test",
        vol.Required("host"): vol.All(str, vol.Length(min=3, max=64)),
    }
)
@websocket_api.async_response
async def ws_tv_test(hass: HomeAssistant, connection, msg) -> None:
    """Wake the TV and open the app, exactly as an alert would."""
    entry = _first_entry(hass)
    if entry is None:
        connection.send_error(msg["id"], "not_found", "NL-Alert is niet ingesteld")
        return

    host = msg["host"].strip()
    existing = tv_store.find_tv(_stored(entry), host)
    if existing is None:
        connection.send_error(msg["id"], "not_found", "Deze tv is niet bekend")
        return

    try:
        signer = await prepare_signer(hass)
        tv = tv_adb.TvAdb(host, signer=signer)
        await tv.present_alert(mac=existing.mac or None)
    except (tv_adb.TvAdbError, tv_apk.TvApkError) as err:
        _LOGGER.warning("NL-Alert: testing TV %s failed: %s", host, err)
        _send_adb_error(connection, msg["id"], err)
        return

    connection.send_result(msg["id"], {"success": True})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "nl_alert/tv_pair",
        vol.Required("host"): vol.All(str, vol.Length(min=3, max=64)),
    }
)
@websocket_api.async_response
async def ws_tv_pair(hass: HomeAssistant, connection, msg) -> None:
    """(Re)pair a known TV over ADB without reinstalling the app.

    Mints a fresh token and writes the pairing file, for when auto-pairing was
    skipped at install time or the previous token was revoked.
    """
    entry = _first_entry(hass)
    if entry is None:
        connection.send_error(msg["id"], "not_found", "NL-Alert is niet ingesteld")
        return

    host = msg["host"].strip()
    if tv_store.find_tv(_stored(entry), host) is None:
        connection.send_error(msg["id"], "not_found", "Deze tv is niet bekend")
        return

    provision_text = await _build_provision(hass)
    if provision_text is None:
        connection.send_error(
            msg["id"],
            "pair_error",
            "Kon geen koppeling klaarzetten: geen eigenaar-account of geen "
            "interne Home Assistant-URL. Koppel op de tv via de QR-code.",
        )
        return

    try:
        signer = await prepare_signer(hass)
        tv = tv_adb.TvAdb(host, signer=signer)
        await tv.connect()
        try:
            await tv.provision_file(provision_text)
        finally:
            await tv.close()
    except tv_adb.TvAdbError as err:
        _LOGGER.warning("NL-Alert: pairing TV %s failed: %s", host, err)
        _send_adb_error(connection, msg["id"], err)
        return

    connection.send_result(msg["id"], {"success": True, "paired": True})


def register(hass: HomeAssistant) -> None:
    """Register the TV websocket commands."""
    websocket_api.async_register_command(hass, ws_tv_list)
    websocket_api.async_register_command(hass, ws_tv_add)
    websocket_api.async_register_command(hass, ws_tv_update)
    websocket_api.async_register_command(hass, ws_tv_remove)
    websocket_api.async_register_command(hass, ws_tv_test)
    websocket_api.async_register_command(hass, ws_tv_pair)
