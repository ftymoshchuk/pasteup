"""Choosing a folder in the computer's own folder window (POST /api/jobs/pick-folder).

The windows themselves need a desktop, so the API tests stand a small Python
program in for one: it answers the way zenity, kdialog, osascript or Tk do.
Which window each kind of computer gets is checked from the command it builds.
"""

import io
import sys
import textwrap
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from pasteup.main import app
from pasteup.services import folder_picker
from pasteup.services.folder_picker import FolderWindow, find_folder_window, start_folder

# The window opens on this computer, so it's offered to a browser on it only.
client = TestClient(app, client=("127.0.0.1", 50000))


def _stand_in(script: str, **window_options) -> FolderWindow:
    """A "folder window" that is a Python program answering as `script` says."""
    return FolderWindow("stand-in", [sys.executable, "-c", textwrap.dedent(script)], **window_options)


@pytest.fixture
def window(monkeypatch):
    """Use the given window, and record what it was asked to show."""
    asked = {}

    def use(window: FolderWindow) -> dict:
        def find(title, start, **_):
            asked.update(title=title, start=start)
            return window

        monkeypatch.setattr(folder_picker, "find_folder_window", find)
        return asked

    return use


def _pick(**payload) -> dict:
    response = client.post("/api/jobs/pick-folder", json=payload)
    assert response.status_code == 200
    return response.json()


def test_the_folder_chosen_is_answered(tmp_path: Path, window) -> None:
    chosen = tmp_path / "clip art" / "bundle-01"
    chosen.mkdir(parents=True)
    # As macOS answers: a separator after the folder, a newline after that.
    asked = window(_stand_in(f"print({str(chosen) + '/'!r})"))

    answer = _pick(start_path=str(tmp_path), title="Choose the bundle folder")

    assert answer == {"status": "chosen", "path": str(chosen), "message": ""}
    assert asked == {"title": "Choose the bundle folder", "start": str(tmp_path)}


def test_a_name_ending_in_a_space_keeps_it(tmp_path: Path, window) -> None:
    window(_stand_in(f"print({str(tmp_path / 'bundle ')!r})"))

    assert _pick()["path"] == str(tmp_path / "bundle ")


def test_closing_the_window_changes_nothing(window) -> None:
    # zenity and kdialog exit 1 when closed without a choice.
    window(_stand_in("raise SystemExit(1)", cancel_codes=(1,)))

    assert _pick() == {"status": "cancelled", "path": "", "message": ""}


def test_an_empty_answer_is_no_choice(window) -> None:
    # Tk answers nothing, and exits 0, when its window is closed.
    window(_stand_in("pass"))

    assert _pick()["status"] == "cancelled"


def test_macos_says_cancelled_in_words(window) -> None:
    window(
        _stand_in(
            """
            import sys
            sys.stderr.write("0:120: execution error: User canceled. (-128)\\n")
            raise SystemExit(1)
            """,
            cancel_marker="(-128)",
        )
    )

    assert _pick()["status"] == "cancelled"


def test_a_window_that_cant_open_says_why(window) -> None:
    """The page then opens its own folder browser instead."""
    window(
        _stand_in(
            """
            import sys
            sys.stderr.write("Gtk-WARNING: something\\ncannot open display: :0\\n")
            raise SystemExit(255)
            """,
            cancel_codes=(1,),
        )
    )

    answer = _pick()

    assert answer["status"] == "unavailable"
    assert answer["message"] == "Couldn't open a folder window (cannot open display: :0)."


def test_a_program_that_wont_start_is_unavailable(window) -> None:
    window(FolderWindow("missing", ["/nonexistent/zenity"]))

    assert _pick()["status"] == "unavailable"


def test_without_any_window_the_page_browses_instead(monkeypatch) -> None:
    monkeypatch.setattr(folder_picker, "find_folder_window", lambda *args, **kwargs: None)

    answer = _pick()

    assert answer["status"] == "unavailable"
    assert answer["message"] == "This computer has no folder window Pasteup can open."


def test_a_window_left_open_is_closed_before_the_browser_gives_up(window, monkeypatch) -> None:
    monkeypatch.setattr(folder_picker, "WINDOW_TIMEOUT_SECONDS", 0.5)
    window(_stand_in("import time; time.sleep(30)"))

    answer = _pick()

    assert answer["status"] == "cancelled"
    assert "closed after" in answer["message"]


def test_only_one_window_opens_at_a_time(window) -> None:
    asked = window(_stand_in("print('/should/not/run')"))

    with folder_picker._window_open:
        answer = _pick()

    assert answer["status"] == "busy"
    assert "open already" in answer["message"]
    # And the next one opens once the first has closed.
    assert _pick()["status"] == "chosen"
    assert asked


def test_a_browser_on_another_computer_is_not_shown_one(monkeypatch) -> None:
    """It would open on the computer Pasteup runs on, where nobody is looking."""

    def find(*args, **kwargs):
        raise AssertionError("no window should be looked for")

    monkeypatch.setattr(folder_picker, "find_folder_window", find)
    remote = TestClient(app, client=("192.168.1.20", 50000))

    answer = remote.post("/api/jobs/pick-folder", json={}).json()

    assert answer["status"] == "unavailable"
    assert "only offered in a browser there" in answer["message"]


@pytest.mark.parametrize("host", ["127.0.0.1", "127.0.1.1", "::1", "[::1]", "::ffff:127.0.0.1"])
def test_loopback_addresses_are_this_computer(host: str) -> None:
    assert folder_picker.is_local_address(host)


@pytest.mark.parametrize("host", ["192.168.1.20", "10.0.0.5", "::ffff:192.168.1.20", "testclient", ""])
def test_other_addresses_are_not(host: str) -> None:
    assert not folder_picker.is_local_address(host)


def test_only_a_json_request_opens_a_window(monkeypatch) -> None:
    """A page on another site can send a form or plain text here without asking,
    but not JSON, so neither of those may open a window on the user's desktop."""

    def find(*args, **kwargs):
        raise AssertionError("no window should be opened")

    monkeypatch.setattr(folder_picker, "find_folder_window", find)

    assert client.post("/api/jobs/pick-folder").status_code == 422
    assert client.post("/api/jobs/pick-folder", content="{}", headers={"Content-Type": "text/plain"}).status_code == 422
    assert client.post("/api/jobs/pick-folder", data={"title": "x"}).status_code == 422


def test_a_long_title_is_refused() -> None:
    assert client.post("/api/jobs/pick-folder", json={"title": "x" * 201}).status_code == 422


# Where the window opens.


def test_it_opens_at_the_folder_given(tmp_path: Path) -> None:
    assert start_folder(f"  {tmp_path}  ") == str(tmp_path)


def test_a_folder_not_made_yet_opens_the_nearest_one_above(tmp_path: Path) -> None:
    """As "Saves to" often names a ---Created--- folder that isn't made yet."""
    assert start_folder(str(tmp_path / "---Created---" / "bundle-01")) == str(tmp_path)


def test_a_file_opens_the_folder_it_is_in(tmp_path: Path) -> None:
    image = tmp_path / "one.png"
    image.write_bytes(b"fake")

    assert start_folder(str(image)) == str(tmp_path)


def test_blank_or_home_relative_paths_start_at_home(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    (tmp_path / "Pictures").mkdir()

    assert start_folder("") == str(tmp_path)
    assert start_folder("~/Pictures") == str(tmp_path / "Pictures")


# Which window each computer gets.


def _which(*installed: str):
    return lambda name: f"/usr/bin/{name}" if name in installed else None


def test_macos_uses_finders_window() -> None:
    window = find_folder_window("Choose the bundle folder", "/Users/me/Pictures", platform="darwin", which=_which("osascript"))

    assert window.command[0] == "/usr/bin/osascript"
    # The title and folder are the script's arguments, never part of its text.
    assert window.command[-2:] == ["Choose the bundle folder", "/Users/me/Pictures"]
    script = [part for flag, part in zip(window.command[1:-2:2], window.command[2:-2:2]) if flag == "-e"]
    assert script[0] == "on run argv" and script[-1] == "end run"
    assert "set startFolder to (POSIX file (item 2 of argv)) as alias" in script
    assert "choose folder with prompt (item 1 of argv) default location startFolder" in " ".join(script)
    assert window.cancel_marker == "(-128)"


def test_windows_uses_tks_explorer_window() -> None:
    window = find_folder_window(
        "Choose the bundle folder", "C:\\Users\\me", platform="win32", which=_which(), tkinter_available=lambda: True
    )

    assert window.kind == "tkinter"
    assert window.command[:3] == [sys.executable, "-I", "-c"]
    assert window.command[-2:] == ["Choose the bundle folder", "C:\\Users\\me"]


def test_windows_without_tk_browses_instead() -> None:
    assert find_folder_window("t", "C:\\", platform="win32", which=_which(), tkinter_available=lambda: False) is None


def test_linux_without_a_desktop_browses_instead() -> None:
    assert find_folder_window("t", "/home/me", platform="linux", environ={}, which=_which("zenity", "kdialog")) is None


def test_linux_uses_zenity_outside_kde() -> None:
    window = find_folder_window(
        "Choose the bundle folder",
        "/home/me/Pictures",
        platform="linux",
        environ={"WAYLAND_DISPLAY": "wayland-0", "XDG_CURRENT_DESKTOP": "ubuntu:GNOME"},
        which=_which("zenity", "kdialog"),
    )

    assert window.command == [
        "/usr/bin/zenity",
        "--file-selection",
        "--directory",
        "--title=Choose the bundle folder",
        # Ending in a separator, zenity 3 opens the folder itself rather than
        # highlighting it in the folder above.
        "--filename=/home/me/Pictures/",
    ]
    assert window.cancel_codes == (1,)


def test_zenity_opens_the_top_of_the_drive_as_is() -> None:
    window = find_folder_window("t", "/", platform="linux", environ={"DISPLAY": ":0"}, which=_which("zenity"))

    assert window.command[-1] == "--filename=/"


def test_kde_uses_its_own_window() -> None:
    window = find_folder_window(
        "Choose the bundle folder",
        "/home/me",
        platform="linux",
        environ={"DISPLAY": ":0", "XDG_CURRENT_DESKTOP": "KDE"},
        which=_which("zenity", "kdialog"),
    )

    assert window.command == ["/usr/bin/kdialog", "--title", "Choose the bundle folder", "--getexistingdirectory", "/home/me"]
    assert window.cancel_codes == (1,)


def test_linux_falls_back_to_tk_on_x11_only() -> None:
    """Tk draws on X11; under Wayland alone it can't open."""
    on_x11 = find_folder_window(
        "t", "/home/me", platform="linux", environ={"DISPLAY": ":0"}, which=_which(), tkinter_available=lambda: True
    )
    on_wayland = find_folder_window(
        "t", "/home/me", platform="linux", environ={"WAYLAND_DISPLAY": "wayland-0"}, which=_which(),
        tkinter_available=lambda: True,
    )

    assert on_x11.kind == "tkinter"
    assert on_wayland is None


def test_the_tk_window_is_asked_for_the_folder_and_answers_in_file_system_bytes(monkeypatch) -> None:
    """Run as Pasteup runs it, with Tk stood in for: what it asks and what it prints."""
    asked = {}
    events = []

    class Tk:
        def withdraw(self):
            events.append("withdraw")

        def attributes(self, *args):
            events.append(("attributes", *args))

        def destroy(self):
            events.append("destroy")

    def askdirectory(**options):
        asked.update(options)
        return "C:/Users/me/Pictures/Ünïcode bundle"

    fake_tkinter = SimpleNamespace(Tk=Tk, filedialog=SimpleNamespace(askdirectory=askdirectory))
    monkeypatch.setitem(sys.modules, "tkinter", fake_tkinter)
    monkeypatch.setitem(sys.modules, "tkinter.filedialog", fake_tkinter.filedialog)
    monkeypatch.setattr(sys, "argv", ["-c", "Choose the bundle folder", "C:\\Users\\me"])
    stdout = SimpleNamespace(buffer=io.BytesIO())
    monkeypatch.setattr(sys, "stdout", stdout)

    exec(compile(folder_picker._TK_SCRIPT, "<tk window>", "exec"), {"__name__": "__main__"})

    assert asked["title"] == "Choose the bundle folder"
    assert asked["initialdir"] == "C:\\Users\\me"
    assert asked["mustexist"] is True
    assert isinstance(asked["parent"], Tk)
    # Kept above the browser, as Windows won't bring it to the front itself.
    assert ("attributes", "-topmost", True) in events
    assert events[-1] == "destroy"
    assert stdout.buffer.getvalue().decode("utf-8") == "C:/Users/me/Pictures/Ünïcode bundle"
