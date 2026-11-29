"""The page's own files, served so that a browser never runs an old copy.

Sent with no caching instructions, a file may be reused by the browser without
asking, for a tenth of the time since it last changed (heuristic freshness). After
an upgrade the page then ran the previous version's app.js: a click into the
Bundle folder field only placed the cursor, as it had before the upgrade.

So the page names its script and style sheet with a fingerprint of their
contents, an address no older copy is kept under, and every file here is sent
with ``no-cache``: the browser asks each time, and an unchanged file answers 304.
"""

from __future__ import annotations

import hashlib
from functools import cache
from pathlib import Path

from starlette.responses import Response
from starlette.staticfiles import StaticFiles

STATIC_DIR = Path(__file__).resolve().parent / "static"


class RevalidatedStaticFiles(StaticFiles):
    """Static files the browser checks with Pasteup before each use."""

    def file_response(self, *args, **kwargs) -> Response:
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "no-cache"
        return response


@cache
def _fingerprint(relative_path: str) -> str:
    # Read once per run: an upgrade restarts Pasteup, and so reads them again.
    return hashlib.sha256((STATIC_DIR / relative_path).read_bytes()).hexdigest()[:12]


def static_url(relative_path: str) -> str:
    """The address of a file in ``static/``, which changes when the file does."""
    return f"/static/{relative_path}?v={_fingerprint(relative_path)}"
