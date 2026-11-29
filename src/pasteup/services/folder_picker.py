"""Choosing a folder in the computer's own folder window.

A page can't learn the path of a folder picked with the browser's file chooser.
Pasteup runs on the same computer as the browser, though, so it can open the
system's folder window itself and hand the page the path chosen there: Finder's
on macOS, File Explorer's on Windows, and on Linux the desktop's own (KDE's
through kdialog, GNOME's and most others' through zenity).

Each window is shown by a program of its own, run until it closes: GUI toolkits
want the main thread, which the server's request handlers don't have.
Where none can be shown (no display, nothing installed to show one, or a browser
on another computer), the page falls back to its own folder browser.
"""

from __future__ import annotations

import ipaddress
import os
import shutil
import subprocess
import sys
import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from functools import cache
from importlib.util import find_spec
from pathlib import Path
from typing import Literal

PickStatus = Literal["chosen", "cancelled", "unavailable", "busy"]

DEFAULT_TITLE = "Choose a folder"
# Browsers give up on a request after about five minutes (Firefox at 300 s), so
# a window still open by then is closed, rather than left to answer no one.
WINDOW_TIMEOUT_SECONDS = 240

# One window at a time: a second would open over the first, and only one of
# them would be answered where the user expects.
_window_open = threading.Lock()

# Run with `python -I -c`, so a stray tkinter.py in the folder Pasteup was
# started from isn't imported instead. The withdrawn, topmost root keeps the
# window above the browser, as Windows won't bring a background program's
# window to the front. Printed as file-system bytes: Windows pipes are not UTF-8.
_TK_SCRIPT = """\
import os, sys, tkinter
from tkinter import filedialog
root = tkinter.Tk()
root.withdraw()
root.attributes("-topmost", True)
path = filedialog.askdirectory(parent=root, title=sys.argv[1], initialdir=sys.argv[2], mustexist=True)
root.destroy()
sys.stdout.buffer.write(os.fsencode(path or ""))
"""

# Arguments are passed to the run handler, never written into the script, so a
# folder or title with quotes in it can't change what runs. `activate` brings
# the window in front of the browser.
_APPLESCRIPT = (
    "on run argv",
    "set startFolder to (POSIX file (item 2 of argv)) as alias",
    "activate",
    "set chosen to choose folder with prompt (item 1 of argv) default location startFolder",
    "return POSIX path of chosen",
    "end run",
)
_APPLESCRIPT_CANCELLED = "(-128)"


@dataclass(frozen=True, slots=True)
class FolderWindow:
    """How to show one kind of folder window, and how to read its answer."""

    kind: str
    command: list[str]
    # Exit codes that mean the window was closed without choosing.
    cancel_codes: tuple[int, ...] = ()
    # Text on stderr that means the same, for osascript, which exits 1 for both.
    cancel_marker: str = ""


def pick_folder(
    start_path: str = "",
    title: str = DEFAULT_TITLE,
    *,
    client_host: str | None = None,
) -> dict[str, str]:
    """Open the system's folder window and wait for a folder to be chosen.

    ``client_host`` is the address the request came from: the window opens on
    this computer, so it is shown only to a browser running here. The answer's
    ``status`` is ``chosen`` (with ``path``), ``cancelled``, ``busy`` when a
    window is open already, or ``unavailable`` when none can be shown here.
    """
    if client_host is not None and not is_local_address(client_host):
        return _answer(
            "unavailable",
            message="The folder window opens on the computer Pasteup runs on, so it's only offered in a browser there.",
        )

    window = find_folder_window(title or DEFAULT_TITLE, start_folder(start_path))
    if window is None:
        return _answer("unavailable", message="This computer has no folder window Pasteup can open.")

    if not _window_open.acquire(blocking=False):
        return _answer(
            "busy",
            message="A folder window is open already. Choose a folder there or close it, then try again.",
        )
    try:
        return _show(window)
    finally:
        _window_open.release()


def _show(window: FolderWindow) -> dict[str, str]:
    try:
        completed = subprocess.run(
            window.command,
            capture_output=True,
            timeout=WINDOW_TIMEOUT_SECONDS,
            # No console window flashing up behind it on Windows.
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.TimeoutExpired:
        minutes = WINDOW_TIMEOUT_SECONDS // 60
        return _answer("cancelled", message=f"The folder window was closed after {minutes} minutes without a choice.")
    except OSError as exc:
        return _answer("unavailable", message=f"Couldn't open a folder window ({exc.strerror or exc}).")

    stdout = os.fsdecode(completed.stdout or b"")
    stderr = os.fsdecode(completed.stderr or b"").strip()
    if completed.returncode == 0:
        chosen = _clean_chosen_path(stdout)
        return _answer("chosen", path=chosen) if chosen else _answer("cancelled")
    if completed.returncode in window.cancel_codes or (window.cancel_marker and window.cancel_marker in stderr):
        return _answer("cancelled")

    reason = stderr.splitlines()[-1] if stderr else f"{window.kind} exited with code {completed.returncode}"
    return _answer("unavailable", message=f"Couldn't open a folder window ({reason}).")


def find_folder_window(
    title: str,
    start: str,
    *,
    platform: str = sys.platform,
    environ: Mapping[str, str] = os.environ,
    which: Callable[[str], str | None] = shutil.which,
    tkinter_available: Callable[[], bool] | None = None,
) -> FolderWindow | None:
    """The folder window this computer can show, or None when it can show none."""
    has_tkinter = tkinter_available or _has_tkinter

    if platform == "darwin":
        osascript = which("osascript")
        if not osascript:
            return None
        command = [osascript]
        for line in _APPLESCRIPT:
            command += ["-e", line]
        return FolderWindow("osascript", [*command, title, start], cancel_marker=_APPLESCRIPT_CANCELLED)

    if platform == "win32":
        # Tk 8.6 shows the same folder window as File Explorer's own programs.
        return _tk_window(title, start) if has_tkinter() else None

    # Linux and the BSDs: only with a desktop to show it on.
    if not (environ.get("DISPLAY") or environ.get("WAYLAND_DISPLAY")):
        return None
    on_kde = "KDE" in environ.get("XDG_CURRENT_DESKTOP", "").upper()
    for kind in ("kdialog", "zenity") if on_kde else ("zenity", "kdialog"):
        program = which(kind)
        if not program:
            continue
        if kind == "zenity":
            # Ending in a separator, zenity 3 opens the folder itself rather than
            # highlighting it in the folder above; zenity 4 highlights it either way.
            opening = f"{start.rstrip(os.sep)}{os.sep}"
            command = [program, "--file-selection", "--directory", f"--title={title}", f"--filename={opening}"]
        else:
            command = [program, "--title", title, "--getexistingdirectory", start]
        return FolderWindow(kind, command, cancel_codes=(1,))
    # Tk draws its own window, plainer than the desktop's, but it does the job.
    if environ.get("DISPLAY") and has_tkinter():
        return _tk_window(title, start)
    return None


def _tk_window(title: str, start: str) -> FolderWindow:
    return FolderWindow("tkinter", [sys.executable, "-I", "-c", _TK_SCRIPT, title, start])


@cache
def _has_tkinter() -> bool:
    try:
        return find_spec("tkinter") is not None and find_spec("_tkinter") is not None
    except (ImportError, ValueError):
        return False


def start_folder(start_path: str) -> str:
    """Where the window opens: the folder given, or the nearest one above it that
    exists, as a "Saves to" folder may not be made yet; else the home folder."""
    requested = start_path.strip() if isinstance(start_path, str) else ""
    if requested:
        target = Path(os.path.abspath(os.path.expanduser(requested)))
        for folder in (target, *target.parents):
            if os.path.isdir(folder):
                return str(folder)
    try:
        return str(Path.home())
    except (RuntimeError, KeyError):
        return str(Path.cwd().anchor)


def is_local_address(host: str) -> bool:
    try:
        address = ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        return False
    # Listening on "::", a browser here reaching 127.0.0.1 comes from ::ffff:127.0.0.1.
    return (getattr(address, "ipv4_mapped", None) or address).is_loopback


def _clean_chosen_path(output: str) -> str:
    # Most programs end their answer with a newline, and macOS ends a folder's
    # path with a separator; Tk on Windows writes C:/Users. Only those are
    # undone: a folder's own name may end in a space.
    path = output.removesuffix("\n").removesuffix("\r")
    return os.path.normpath(path) if path else ""


def _answer(status: PickStatus, *, path: str = "", message: str = "") -> dict[str, str]:
    return {"status": status, "path": path, "message": message}
