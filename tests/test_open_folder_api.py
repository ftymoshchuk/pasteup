"""Opening a folder in Finder, File Explorer or the desktop's file manager
(POST /api/jobs/open-folder), and the page's buttons for it.

The file manager itself needs a desktop, so the API tests stand a small Python
program in for the opener; which opener each computer gets is checked from
the command it builds.
"""

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from pasteup.main import app
from pasteup.services import folder_opener
from pasteup.services.folder_opener import open_button_label

client = TestClient(app, client=("127.0.0.1", 50000))


@pytest.fixture
def opener(monkeypatch, tmp_path: Path):
    """Open folders with a stand-in that records what it was asked to open."""
    record = tmp_path / "opened.txt"

    def use(script: str = "") -> Path:
        body = script or f"import sys; open({str(record)!r}, 'w').write(sys.argv[1])"
        monkeypatch.setattr(
            folder_opener, "_open_command", lambda folder, *args: [sys.executable, "-c", body, str(folder)]
        )
        monkeypatch.setattr(folder_opener.sys, "platform", "linux")
        return record

    return use


def _open(folder_path: str) -> dict:
    response = client.post("/api/jobs/open-folder", json={"folder_path": folder_path})
    assert response.status_code == 200
    return response.json()


def test_a_folder_is_opened(tmp_path: Path, opener) -> None:
    record = opener()
    folder = tmp_path / "---Created---" / "bundle-01"
    folder.mkdir(parents=True)

    assert _open(f" {folder} ") == {"status": "opened", "message": ""}
    assert record.read_text() == str(folder)


def test_a_saves_to_folder_not_made_yet_says_so(tmp_path: Path, opener) -> None:
    record = opener()
    folder = tmp_path / "---Created---" / "bundle-01"

    answer = _open(str(folder))

    assert answer["status"] == "missing"
    assert answer["message"] == f"There's no folder at {folder} yet. It's made when the first images are saved there."
    assert not record.exists()


def test_a_file_is_never_opened(tmp_path: Path, opener) -> None:
    """Opening a file runs the program it belongs to."""
    record = opener()
    script = tmp_path / "run-me.sh"
    script.write_text("echo hi")

    answer = _open(str(script))

    assert answer["status"] == "missing"
    assert "is a file, not a folder" in answer["message"]
    assert not record.exists()


def test_an_empty_field_opens_nothing(opener) -> None:
    record = opener()

    assert _open("  ")["status"] == "missing"
    assert not record.exists()


def test_an_opener_that_fails_says_why(tmp_path: Path, opener) -> None:
    opener("import sys; sys.stderr.write('gio: no handler\\n'); raise SystemExit(4)")

    answer = _open(str(tmp_path))

    assert answer == {"status": "unavailable", "message": f"Couldn't open {tmp_path} (gio: no handler)."}


def test_an_opener_still_running_counts_as_opened(tmp_path: Path, opener, monkeypatch) -> None:
    """As xdg-open is, when it runs the file manager itself."""
    monkeypatch.setattr(folder_opener, "OPENER_WAIT_SECONDS", 0.3)
    opener("import time; time.sleep(3)")

    assert _open(str(tmp_path))["status"] == "opened"


def test_a_browser_on_another_computer_opens_nothing(tmp_path: Path, opener) -> None:
    record = opener()
    remote = TestClient(app, client=("192.168.1.20", 50000))

    answer = remote.post("/api/jobs/open-folder", json={"folder_path": str(tmp_path)}).json()

    assert answer["status"] == "unavailable"
    assert not record.exists()


def test_only_a_json_request_opens_a_folder(tmp_path: Path, opener) -> None:
    record = opener()

    response = client.post("/api/jobs/open-folder", content=str(tmp_path), headers={"Content-Type": "text/plain"})

    assert response.status_code == 422
    assert not record.exists()


def test_requests_for_another_host_are_refused(tmp_path: Path, opener) -> None:
    record = opener()
    rebinding_client = TestClient(app, base_url="http://attacker.example:8000", client=("127.0.0.1", 50000))

    assert rebinding_client.post("/api/jobs/open-folder", json={"folder_path": str(tmp_path)}).status_code == 400
    assert not record.exists()


# Which opener each computer gets.


def _which(*installed: str):
    return lambda name: f"/usr/bin/{name}" if name in installed else None


def test_macos_opens_a_folder_in_finder() -> None:
    command = folder_opener._open_command(Path("/Users/me/clip-art"), "darwin", {}, _which("open"))

    assert command == ["/usr/bin/open", "/Users/me/clip-art"]


def test_macos_only_shows_a_folder_with_a_suffix() -> None:
    """An app is a folder on macOS: opened, it would start."""
    command = folder_opener._open_command(Path("/Applications/Calculator.app"), "darwin", {}, _which("open"))

    assert command == ["/usr/bin/open", "-R", "/Applications/Calculator.app"]


def test_linux_uses_xdg_open_on_a_desktop() -> None:
    command = folder_opener._open_command(Path("/home/me"), "linux", {"WAYLAND_DISPLAY": "wayland-0"}, _which("xdg-open"))

    assert command == ["/usr/bin/xdg-open", "/home/me"]


def test_linux_without_a_desktop_or_xdg_open_has_none() -> None:
    assert folder_opener._open_command(Path("/home/me"), "linux", {}, _which("xdg-open")) is None
    assert folder_opener._open_command(Path("/home/me"), "linux", {"DISPLAY": ":0"}, _which()) is None


def test_the_button_is_named_for_the_file_manager() -> None:
    assert open_button_label("127.0.0.1", platform="darwin") == "Open in Finder"
    assert open_button_label("::1", platform="win32") == "Open in File Explorer"
    assert open_button_label(None, platform="linux", environ={"DISPLAY": ":0"}, which=_which("xdg-open")) == "Open folder"
    assert open_button_label("127.0.0.1", platform="linux", environ={}, which=_which("xdg-open")) is None
    assert open_button_label("192.168.1.20", platform="darwin") is None


# The page.


def test_the_page_offers_to_open_saves_to(monkeypatch) -> None:
    monkeypatch.setattr("pasteup.routes.ui.open_button_label", lambda host: "Open in Finder" if host == "127.0.0.1" else None)

    html = client.get("/").text
    button = html[html.index('<button id="open-output-button"') :]
    button = button[: button.index("</button>")]

    assert 'data-open-label="Open in Finder"' in button
    assert 'aria-labelledby="open-output-button output-folder-label"' in button
    assert button.rstrip().endswith("Open in Finder")
    # Not offered to a browser on another computer, where it would open nothing.
    remote = TestClient(app, client=("192.168.1.20", 50000))
    assert 'id="open-output-button"' not in remote.get("/").text
