"""Fetch the NL-Alert TV APK from the project's GitHub release, once, cached.

All of this is **synchronous and HA-free**: the live caller runs
:func:`ensure_apk` in an executor (``hass.async_add_executor_job``) so the
blocking download and file writes never touch the event loop. The stdlib
``urllib`` is used rather than aiohttp precisely so the work can be a plain
executor job.

The integration pins the version it installs (:data:`const.TV_APP_VERSION`);
both the download URL and the cache filename derive from it, so a bump is a
single change in ``const``.

New in 0.32.0 (TV onboarding, fragment 2: APK fetch).
"""
from __future__ import annotations

import logging
import os
import re

from .const import TV_APK_URL_TEMPLATE, TV_APP_VERSION

_LOGGER = logging.getLogger(__name__)

# An APK is a ZIP; every ZIP starts with this local-file-header magic. Checking
# it rejects an HTML error page saved under the .apk name (the classic failure
# when a release asset is missing and GitHub serves a 404 body).
_APK_MAGIC = b"PK\x03\x04"


class TvApkError(Exception):
    """The APK could not be downloaded or is not a valid APK."""


def apk_download_url(version: str = TV_APP_VERSION) -> str:
    """The GitHub release asset URL for ``version``."""
    return TV_APK_URL_TEMPLATE.format(version=version)


def apk_cache_path(cache_dir: str, version: str = TV_APP_VERSION) -> str:
    """Where the downloaded APK for ``version`` is cached on the HA host."""
    return os.path.join(cache_dir, f"nl-alert-tv-{version}.apk")


def looks_like_apk(data: bytes) -> bool:
    """Whether ``data`` begins with the ZIP/APK magic bytes."""
    return data[:4] == _APK_MAGIC


def version_tuple(version: str) -> tuple[int, ...]:
    """A dotted versionName as a comparable tuple of ints (missing → empty)."""
    return tuple(int(n) for n in re.findall(r"\d+", version or ""))


def update_available(installed: str, expected: str = TV_APP_VERSION) -> bool:
    """Whether a TV on ``installed`` is behind ``expected``.

    An empty ``installed`` means "not installed / unknown"; that is handled by
    the caller as a fresh install, not an update, so this returns ``False``.
    """
    if not installed:
        return False
    return version_tuple(installed) < version_tuple(expected)


def ensure_apk(
    cache_dir: str,
    version: str = TV_APP_VERSION,
    *,
    force: bool = False,
) -> str:
    """Return a local path to the APK, downloading and caching it on first use.

    Blocking: run it in an executor. A cached non-empty file is reused unless
    ``force`` is set. The download goes to a ``.part`` file, its magic bytes
    are checked, then it is moved into place, so a failed or truncated
    download never leaves a half APK cached.
    """
    from urllib.error import URLError  # noqa: PLC0415
    from urllib.request import Request, urlopen  # noqa: PLC0415

    path = apk_cache_path(cache_dir, version)
    if not force and os.path.isfile(path) and os.path.getsize(path) > 0:
        return path

    url = apk_download_url(version)
    os.makedirs(cache_dir, exist_ok=True)
    tmp = path + ".part"
    ok = False
    try:
        request = Request(url, headers={"User-Agent": "nl-alert-ha"})
        with urlopen(request, timeout=180) as resp, open(tmp, "wb") as handle:
            checked = False
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                if not checked:
                    if not looks_like_apk(chunk):
                        raise TvApkError(
                            f"{url} did not return an APK "
                            f"(starts with {chunk[:4]!r})"
                        )
                    checked = True
                handle.write(chunk)
            if not checked:
                raise TvApkError(f"{url} returned an empty body")
        ok = True
    except URLError as err:
        raise TvApkError(f"could not download {url}: {err}") from err
    finally:
        if not ok and os.path.isfile(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass

    os.replace(tmp, path)
    return path
