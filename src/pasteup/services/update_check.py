"""Is this the newest Pasteup? Asked of PyPI, so the launch page can say so.

The one request leaving the computer is a plain GET of the package's public
release list: it carries no path, file name or image, and nothing is sent about
the user. It is best effort: offline, behind a firewall, or with
`PASTEUP_NO_UPDATE_CHECK` set, the page shows the version it runs and nothing
more, and nothing else in the app waits on it.
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
import urllib.request
from dataclasses import dataclass
from typing import Literal

from pasteup import __version__

NO_UPDATE_CHECK_ENV_VAR = "PASTEUP_NO_UPDATE_CHECK"
PYPI_URL = "https://pypi.org/pypi/pasteup/json"
REQUEST_TIMEOUT_SECONDS = 3
# A release is rare and the page is opened often: one answer serves every load
# for hours. A failed ask is retried sooner, so coming back online is noticed.
ANSWER_TTL_SECONDS = 6 * 60 * 60
FAILURE_TTL_SECONDS = 15 * 60

UPGRADE_ADVICE = "Run: pipx upgrade pasteup (or: uv tool upgrade pasteup), then restart Pasteup."

VersionStatus = Literal["latest", "outdated", "unknown"]

# Only plain releases compare: "0.6.0" does, "0.6.0rc1" and "0.6.0.dev1" do not,
# so a pre-release or a development build is never called old or new.
_RELEASE = re.compile(r"\d+(?:\.\d+)*")


@dataclass(frozen=True)
class VersionReport:
    current: str
    latest: str | None
    status: VersionStatus
    # What the page says beside the version; empty when there is nothing to add.
    message: str

    def as_dict(self) -> dict[str, str | None]:
        return {"current": self.current, "latest": self.latest, "status": self.status, "message": self.message}


_lock = threading.Lock()
# (when asked, the latest release or None when the ask failed)
_answer: tuple[float, str | None] | None = None


def check_version(current: str = __version__) -> VersionReport:
    if os.environ.get(NO_UPDATE_CHECK_ENV_VAR):
        return VersionReport(current, None, "unknown", "")

    latest = _latest_release()
    current_release = _release_tuple(current)
    latest_release = _release_tuple(latest)
    if current_release is None or latest_release is None:
        return VersionReport(current, latest, "unknown", "")

    if current_release < latest_release:
        return VersionReport(current, latest, "outdated", f"Pasteup {latest} is out. {UPGRADE_ADVICE}")
    # Equal, or newer than any release: a build from GitHub ahead of PyPI is not old.
    return VersionReport(current, latest, "latest", "You have the latest version.")


def _latest_release() -> str | None:
    global _answer
    # Held across the request so a burst of page loads asks PyPI once, not each.
    with _lock:
        if _answer is not None:
            asked_at, latest = _answer
            ttl = ANSWER_TTL_SECONDS if latest else FAILURE_TTL_SECONDS
            if time.monotonic() - asked_at < ttl:
                return latest
        latest = _fetch_latest_release()
        _answer = (time.monotonic(), latest)
        return latest


def _fetch_latest_release() -> str | None:
    request = urllib.request.Request(PYPI_URL, headers={"User-Agent": f"pasteup/{__version__}"})
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            version = json.load(response)["info"]["version"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return version if isinstance(version, str) else None


def _release_tuple(version: str | None) -> tuple[int, ...] | None:
    if not version or not _RELEASE.fullmatch(version):
        return None
    parts = [int(part) for part in version.split(".")]
    # 1.0 and 1.0.0 are the same release.
    while len(parts) > 1 and parts[-1] == 0:
        parts.pop()
    return tuple(parts)
