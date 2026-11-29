"""Opening a folder in the computer's file manager: Finder on macOS, File
Explorer on Windows, and the desktop's own on Linux, through xdg-open.

Only folders are opened, never files: opening a file runs the program it
belongs to, and a request to Pasteup should never start one. On macOS an app is
a folder too (Calculator.app), so a folder whose name has a suffix is shown
selected in the folder above it rather than opened.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Literal

from pasteup.services.folder_picker import is_local_address

OpenStatus = Literal["opened", "missing", "unavailable"]

# Openers ask the file manager and end at once. One still going after this,
# as xdg-open is when it runs a file manager itself, is left to it.
OPENER_WAIT_SECONDS = 5


def open_button_label(
    client_host: str | None = None,
    *,
    platform: str = sys.platform,
    environ: Mapping[str, str] = os.environ,
    which: Callable[[str], str | None] = shutil.which,
) -> str | None:
    """The page's label for opening a folder, or None where none can be opened
    for this browser: it would open on this computer's screen."""
    if client_host is not None and not is_local_address(client_host):
        return None
    if platform == "darwin":
        return "Open in Finder"
    if platform == "win32":
        return "Open in File Explorer"
    return "Open folder" if _open_command(Path("/"), platform, environ, which) else None


def open_folder(
    folder_path: str,
    *,
    client_host: str | None = None,
    platform: str | None = None,
    environ: Mapping[str, str] = os.environ,
    which: Callable[[str], str | None] = shutil.which,
) -> dict[str, str]:
    """Open ``folder_path`` in the file manager. The answer's ``status`` is
    ``opened``, ``missing`` when there is no folder there (yet), or
    ``unavailable`` when it can't be opened for this browser or computer."""
    if client_host is not None and not is_local_address(client_host):
        return _answer("unavailable", "Pasteup can only open folders for a browser on the computer it runs on.")
    platform = platform or sys.platform

    requested = folder_path.strip() if isinstance(folder_path, str) else ""
    if not requested:
        return _answer("missing", "There's no folder to open: the field is empty.")
    folder = Path(os.path.abspath(os.path.expanduser(requested)))
    if not os.path.isdir(folder):
        if os.path.exists(folder):
            return _answer("missing", f"{folder} is a file, not a folder.")
        return _answer("missing", f"There's no folder at {folder} yet. It's made when the first images are saved there.")

    if platform == "win32":
        try:
            os.startfile(folder)
        except OSError as exc:
            return _answer("unavailable", f"Couldn't open {folder} ({exc.strerror or exc}).")
        return _answer("opened")

    command = _open_command(folder, platform, environ, which)
    if command is None:
        return _answer("unavailable", "This computer has no file manager Pasteup can open.")
    return _launch(command, folder)


def _open_command(
    folder: Path,
    platform: str,
    environ: Mapping[str, str],
    which: Callable[[str], str | None],
) -> list[str] | None:
    if platform == "darwin":
        opener = which("open") or "/usr/bin/open"
        # -R shows the folder selected in its parent: an app or other package
        # is never launched, just shown.
        return [opener, "-R", str(folder)] if folder.suffix else [opener, str(folder)]
    # Linux and the BSDs: only with a desktop to show it on.
    if not (environ.get("DISPLAY") or environ.get("WAYLAND_DISPLAY")):
        return None
    opener = which("xdg-open")
    return [opener, str(folder)] if opener else None


def _launch(command: list[str], folder: Path) -> dict[str, str]:
    try:
        process = subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            # Not stopped with Pasteup by Ctrl+C in its terminal.
            start_new_session=True,
        )
    except OSError as exc:
        return _answer("unavailable", f"Couldn't open {folder} ({exc.strerror or exc}).")

    try:
        _, stderr = process.communicate(timeout=OPENER_WAIT_SECONDS)
    except subprocess.TimeoutExpired:
        # Read to the end in the background, so it is never blocked writing to
        # a full pipe, and reaped once it ends.
        threading.Thread(target=process.communicate, daemon=True).start()
        return _answer("opened")

    if process.returncode != 0:
        lines = os.fsdecode(stderr or b"").strip().splitlines()
        reason = lines[-1] if lines else f"exit code {process.returncode}"
        return _answer("unavailable", f"Couldn't open {folder} ({reason}).")
    return _answer("opened")


def _answer(status: OpenStatus, message: str = "") -> dict[str, str]:
    return {"status": status, "message": message}
