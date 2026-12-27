"""Push and launch the NL-Alert TV app on an Android TV over ADB.

This module has **no Home Assistant imports**, so its pure helpers (version
parsing, Wake-on-LAN packet building, MAC normalisation) run under
``tests/offline_checks.py`` without a container. ``adb_shell`` is imported
lazily inside the methods that open a live connection, so importing this
module never requires that dependency to be installed — the offline checks
exercise the pure helpers only.

The live side mirrors what Home Assistant's own ``androidtv`` integration
does: an ``AdbDeviceTcpAsync`` authenticated with an RSA key pair that this
integration generates once and stores. The first connection to a given TV
raises :class:`TvAdbAuthError` until the user accepts the one-time
"Allow debugging from this device?" prompt on the television itself — that
step is deliberately the user's, never automated.

New in 0.32.0 (TV onboarding, fragment 1: the ADB helper).
"""
from __future__ import annotations

import asyncio
import base64
import logging
import os
import re
import socket

from .const import (
    TV_ADB_PORT,
    TV_APP_MAIN_ACTIVITY,
    TV_APP_PACKAGE,
    TV_EXTRA_FROM_HA,
    TV_EXTRA_TEST_ID,
)

_LOGGER = logging.getLogger(__name__)

# Where the APK is staged on the TV before ``pm install`` reads it. /data/local/tmp
# is world-writable over ADB on every Android build and is cleaned up afterwards.
_DEVICE_TMP_APK = "/data/local/tmp/nl-alert-tv.apk"

_VERSION_NAME_RE = re.compile(r"versionName=(\S+)")
_MAC_RE = re.compile(r"^[0-9A-F]{2}(:[0-9A-F]{2}){5}$")


class TvAdbError(Exception):
    """An ADB operation against a TV failed."""


class TvAdbAuthError(TvAdbError):
    """The TV has not authorised this Home Assistant's ADB key yet.

    Raised on the first connection to a TV, until the user accepts the
    on-screen "Allow debugging from this device?" prompt.
    """


# ── Pure helpers (no I/O, no adb_shell — covered by offline_checks) ─────────────


def parse_version_name(dumpsys_output: str | None) -> str | None:
    """Return the first ``versionName=`` value in ``dumpsys package`` output.

    Returns ``None`` when the package is not present or the field is missing.
    """
    match = _VERSION_NAME_RE.search(dumpsys_output or "")
    return match.group(1) if match else None


def is_app_installed(pm_path_output: str | None) -> bool:
    """Whether ``pm path <package>`` reported an installed package."""
    return "package:" in (pm_path_output or "")


def normalise_mac(mac: str) -> str:
    """Return ``mac`` as upper-case colon-separated hex; raise if it is not a MAC."""
    cleaned = re.sub(r"[^0-9A-Fa-f]", "", mac or "")
    if len(cleaned) != 12:
        raise ValueError(f"not a MAC address: {mac!r}")
    cleaned = cleaned.upper()
    return ":".join(cleaned[i : i + 2] for i in range(0, 12, 2))


def build_magic_packet(mac: str) -> bytes:
    """Build the 102-byte Wake-on-LAN magic packet for ``mac``."""
    target = bytes.fromhex(normalise_mac(mac).replace(":", ""))
    return b"\xff" * 6 + target * 16


def send_magic_packet(
    mac: str, broadcast: str = "255.255.255.255", port: int = 9
) -> None:
    """Send a Wake-on-LAN magic packet. Blocking; call from an executor."""
    packet = build_magic_packet(mac)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.sendto(packet, (broadcast, port))


# ── Key management (lazy adb_shell import) ──────────────────────────────────────


def ensure_adb_key(path: str) -> None:
    """Create an ADB key pair at ``path`` / ``path.pub`` if it does not exist."""
    if os.path.isfile(path) and os.path.isfile(path + ".pub"):
        return
    from adb_shell.auth.keygen import keygen  # noqa: PLC0415 (lazy on purpose)

    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    keygen(path)


def load_signer(path: str):
    """Load the RSA signer for ``path`` (the key pair ``ensure_adb_key`` wrote).

    Blocking (file read + RSA parse); the live caller runs it in an executor
    and hands the result to :class:`TvAdb` so nothing blocks the event loop.
    """
    from adb_shell.auth.sign_pythonrsa import PythonRSASigner  # noqa: PLC0415

    with open(path + ".pub", encoding="utf-8") as pub, open(
        path, encoding="utf-8"
    ) as priv:
        return PythonRSASigner(pub.read(), priv.read())


# ── Live connection ─────────────────────────────────────────────────────────────


class TvAdb:
    """One Android TV reachable over ADB at ``host``.

    Not reusable across connections in parallel: create one per operation, or
    use it as an async context manager::

        async with TvAdb(host, adbkey_path) as tv:
            await tv.install_apk(apk_path)
    """

    def __init__(
        self,
        host: str,
        *,
        signer=None,
        adbkey_path: str | None = None,
        port: int = TV_ADB_PORT,
        transport_timeout_s: float = 9.0,
        auth_timeout_s: float = 10.0,
    ) -> None:
        if signer is None and adbkey_path is None:
            raise TvAdbError("TvAdb needs a signer or an adbkey_path")
        self._host = host
        self._port = port
        self._signer = signer
        self._adbkey_path = adbkey_path
        self._transport_timeout_s = transport_timeout_s
        self._auth_timeout_s = auth_timeout_s
        self._device = None

    @property
    def host(self) -> str:
        return self._host

    async def connect(self):
        """Open and authenticate the connection. Raises :class:`TvAdbError`."""
        from adb_shell.adb_device_async import AdbDeviceTcpAsync  # noqa: PLC0415
        from adb_shell.exceptions import (  # noqa: PLC0415
            DeviceAuthError,
            TcpTimeoutException,
            UsbReadFailedError,
        )

        signer = self._signer
        if signer is None:
            # Fallback for standalone use: generate/load the key inline. The
            # live HA caller passes a signer prepared in an executor instead,
            # so this blocking path never runs in the event loop.
            ensure_adb_key(self._adbkey_path)
            signer = load_signer(self._adbkey_path)
        device = AdbDeviceTcpAsync(
            self._host,
            self._port,
            default_transport_timeout_s=self._transport_timeout_s,
        )
        try:
            await device.connect(
                rsa_keys=[signer], auth_timeout_s=self._auth_timeout_s
            )
        except DeviceAuthError as err:
            raise TvAdbAuthError(
                f"{self._host} has not authorised this Home Assistant yet"
            ) from err
        except TcpTimeoutException as err:
            # The TCP port is open but the ADB handshake never completed: either
            # network ADB debugging is off, or the TV is still showing the
            # authorisation dialog and waiting for a tap.
            raise TvAdbError(
                f"Geen ADB-antwoord van {self._host}:{self._port} "
                f"(time-out). Zet op de tv onder Ontwikkelaarsopties "
                "'Debuggen via netwerk' (ADB) aan, en accepteer "
                "'Debuggen via dit apparaat toestaan?' als die op het scherm "
                "verschijnt."
            ) from err
        except (OSError, UsbReadFailedError, asyncio.TimeoutError) as err:
            raise TvAdbError(
                f"Kan {self._host}:{self._port} niet bereiken: {err}"
            ) from err
        self._device = device
        return self

    async def close(self) -> None:
        if self._device is not None:
            try:
                await self._device.close()
            finally:
                self._device = None

    async def __aenter__(self) -> "TvAdb":
        await self.connect()
        return self

    async def __aexit__(self, *_exc) -> None:
        await self.close()

    async def shell(self, command: str, timeout_s: float = 20.0) -> str:
        if self._device is None:
            raise TvAdbError("not connected")
        return await self._device.shell(
            command, read_timeout_s=timeout_s, timeout_s=timeout_s
        )

    async def app_version(self) -> str | None:
        """Installed version of the app, or ``None`` when it is not installed."""
        if not is_app_installed(await self.shell(f"pm path {TV_APP_PACKAGE}")):
            return None
        return parse_version_name(await self.shell(f"dumpsys package {TV_APP_PACKAGE}"))

    async def install_apk(self, local_apk_path: str) -> None:
        """Push ``local_apk_path`` to the TV and install it (reinstall allowed).

        When a copy signed with a different key is already present, Android
        refuses the upgrade with ``INSTALL_FAILED_UPDATE_INCOMPATIBLE``. That
        stale build cannot be paired by this integration anyway (``run-as``
        needs our signature), so we uninstall it, dropping its data, and try the
        install once more. Any other failure is surfaced verbatim.
        """
        if self._device is None:
            raise TvAdbError("not connected")
        if not os.path.isfile(local_apk_path):
            raise TvAdbError(f"APK not found: {local_apk_path}")
        await self._device.push(local_apk_path, _DEVICE_TMP_APK)
        try:
            out = await self.shell(f"pm install -r {_DEVICE_TMP_APK}", timeout_s=180.0)
            if "Success" not in (out or "") and (
                "INSTALL_FAILED_UPDATE_INCOMPATIBLE" in (out or "")
                or "signatures do not match" in (out or "")
            ):
                _LOGGER.warning(
                    "NL-Alert: %s already has a differently-signed %s; "
                    "uninstalling the stale copy and reinstalling",
                    self._host,
                    TV_APP_PACKAGE,
                )
                await self.shell(f"pm uninstall {TV_APP_PACKAGE}")
                out = await self.shell(
                    f"pm install -r {_DEVICE_TMP_APK}", timeout_s=180.0
                )
        finally:
            await self.shell(f"rm -f {_DEVICE_TMP_APK}")
        if "Success" not in (out or ""):
            raise TvAdbError(f"install failed: {(out or '').strip() or '(no output)'}")

    async def provision_file(
        self,
        content: str,
        *,
        package: str = TV_APP_PACKAGE,
        rel_path: str = "files/provision.json",
    ) -> None:
        """Write *content* into a debuggable app's private dir via ``run-as``.

        Only the authorised ADB shell can ``run-as`` a debuggable package, so
        this hands Home Assistant's pairing straight to the app with no exported
        component left open on the TV. The payload is base64-wrapped so the
        device shell passes it through untouched, and a trailing marker confirms
        the write (``run-as`` on a release/non-debuggable build prints an error
        and never reaches it).
        """
        if self._device is None:
            raise TvAdbError("not connected")
        b64 = base64.b64encode(content.encode("utf-8")).decode("ascii")
        parent = os.path.dirname(rel_path) or "."
        inner = (
            f'mkdir -p {parent} && printf %s "{b64}" | base64 -d > {rel_path} '
            "&& echo __PROVISION_OK__"
        )
        out = (await self.shell(f"run-as {package} sh -c '{inner}'")).strip()
        if "__PROVISION_OK__" not in out:
            raise TvAdbError(
                "ADB-provisioning mislukte"
                + (f": {out}" if out else " (geen uitvoer; is de app debuggable?)")
            )

    async def wake(self) -> None:
        """Wake the screen. KEYCODE_WAKEUP only wakes; it never sleeps a TV."""
        await self.shell("input keyevent KEYCODE_WAKEUP")

    async def launch_app(self, test_id: str | None = None) -> None:
        """Open the NL-Alert app and have it look for an alert.

        ``--activity-clear-top`` matters: without it, starting an app that is
        already on screen does nothing, and a new alert would go unseen.
        ``test_id`` asks the app to show that test alert.
        """
        command = (
            f"am start -a android.intent.action.MAIN -n {TV_APP_MAIN_ACTIVITY} "
            f"--activity-clear-top --ez {TV_EXTRA_FROM_HA} true"
        )
        if test_id is not None:
            if not re.fullmatch(r"[0-9a-f]+", test_id):  # it goes into a shell
                raise TvAdbError("invalid test id")
            command += f" --es {TV_EXTRA_TEST_ID} {test_id}"
        out = await self.shell(command)
        if out and "Error" in out:
            raise TvAdbError(f"launch failed: {out.strip()}")

    async def read_mac(self) -> str | None:
        """Read the TV's Wi-Fi/Ethernet MAC, for storing and later Wake-on-LAN."""
        for iface in ("wlan0", "eth0"):
            value = (await self.shell(f"cat /sys/class/net/{iface}/address")).strip()
            if _MAC_RE.match(value.upper()):
                return value.upper()
        return None

    async def present_alert(
        self,
        *,
        mac: str | None = None,
        wait_s: float = 25.0,
        poll_s: float = 1.5,
        test_id: str | None = None,
    ) -> None:
        """Wake the TV (Wake-on-LAN when ``mac`` is known), connect, open the app.

        Handles a set that has dropped off the network in deep standby: the
        magic packet brings it back, then the connection is retried until the
        TV answers or ``wait_s`` elapses.
        """
        loop = asyncio.get_running_loop()
        deadline = loop.time() + wait_s
        if mac:
            try:
                await loop.run_in_executor(None, send_magic_packet, mac)
            except OSError as err:  # a down interface should not abort the launch
                _LOGGER.debug("Wake-on-LAN to %s failed: %s", mac, err)
        last_err: TvAdbError | None = None
        while True:
            try:
                await self.connect()
                break
            except TvAdbAuthError:
                raise
            except TvAdbError as err:
                last_err = err
                if loop.time() >= deadline:
                    raise TvAdbError(
                        f"{self._host} did not become reachable in time: {err}"
                    ) from err
                await asyncio.sleep(poll_s)
        try:
            await self.wake()
            await asyncio.sleep(2.0)
            await self.launch_app(test_id)
        finally:
            await self.close()
