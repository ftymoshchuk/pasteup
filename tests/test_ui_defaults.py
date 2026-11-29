import hashlib
import re

from fastapi.testclient import TestClient

from pasteup import __version__
from pasteup.main import app
from pasteup.routes.ui import INPUT_FOLDER_ENV_VAR
from pasteup.static_files import STATIC_DIR

client = TestClient(app)


def _input_folder_tag(html: str) -> str:
    start = html.index('<input id="input-folder"')
    return html[start : html.index("/>", start)]


def test_index_does_not_prefill_a_machine_specific_input_folder(monkeypatch) -> None:
    monkeypatch.delenv(INPUT_FOLDER_ENV_VAR, raising=False)

    response = client.get("/")

    assert response.status_code == 200
    assert 'value=""' in _input_folder_tag(response.text)
    assert "/Users/" not in response.text


def test_index_prefills_the_input_folder_from_the_environment(monkeypatch) -> None:
    monkeypatch.setenv(INPUT_FOLDER_ENV_VAR, "~/clip-art/bundle-01")

    response = client.get("/")

    assert 'value="~/clip-art/bundle-01"' in _input_folder_tag(response.text)


def test_static_assets_are_served_from_the_installed_package() -> None:
    assert client.get("/static/js/app.js").status_code == 200
    assert client.get("/static/css/styles.css").status_code == 200
    assert client.get("/static/favicon.svg").status_code == 200


def test_index_is_titled_pasteup() -> None:
    html = client.get("/").text

    assert "<title>Pasteup</title>" in html
    assert "<h1>Pasteup</h1>" in html


def test_fonts_are_bundled_so_the_page_works_offline() -> None:
    for font in ("caveat-latin-700.woff2", "patrick-hand-latin-400.woff2"):
        response = client.get(f"/static/fonts/{font}")

        assert response.status_code == 200
        assert response.content[:4] == b"wOF2"


def test_the_page_loads_nothing_from_other_sites() -> None:
    html = client.get("/").text
    css = client.get("/static/css/styles.css").text

    for reference in re.findall(r'(?:src|href)=["\']?([^"\'\s>]*)', html):
        assert reference.startswith(("/", "#")) and not reference.startswith("//"), reference
    for reference in re.findall(r'url\(\s*["\']?([^"\')\s]*)', css):
        assert reference.startswith(("../", "data:", "#")), reference


def test_the_page_names_its_script_and_sheet_by_their_contents() -> None:
    """After an upgrade the browser kept running the last version's app.js: a click
    into the Bundle folder field only placed the cursor, as before the upgrade."""
    html = client.get("/").text

    for path in ("js/app.js", "css/styles.css"):
        digest = hashlib.sha256((STATIC_DIR / path).read_bytes()).hexdigest()[:12]
        url = f"/static/{path}?v={digest}"

        assert f'"{url}"' in html
        assert client.get(url).status_code == 200
    assert '"/static/js/app.js"' not in html


def test_static_files_are_checked_with_pasteup_before_each_use() -> None:
    first = client.get("/static/js/app.js")
    again = client.get("/static/js/app.js", headers={"If-None-Match": first.headers["etag"]})

    assert first.headers["cache-control"] == "no-cache"
    # Unchanged, it is not sent again.
    assert again.status_code == 304
    assert again.headers["cache-control"] == "no-cache"


def test_the_footer_names_the_version_that_served_the_page() -> None:
    """An old Pasteup left running after an upgrade served the old page, and nothing said which."""
    footer = client.get("/").text.split('<footer class="site-footer">', 1)[1]

    assert f"Pasteup {__version__} runs on your computer" in footer


def test_without_ffmpeg_the_page_says_so_before_anything_is_made(monkeypatch) -> None:
    """The seller used to find out only when the video failed after the sheets."""
    monkeypatch.setattr("pasteup.routes.ui.find_ffmpeg", lambda: None)
    html = client.get("/").text
    checkbox = html[html.index('<input id="create-preview-video"') :]
    checkbox = checkbox[: checkbox.index("/>")]

    assert " disabled" in checkbox
    assert '<p id="video-unavailable" class="field-help status-error">Preview videos need ffmpeg' in html

    monkeypatch.setattr("pasteup.routes.ui.find_ffmpeg", lambda: "/opt/homebrew/bin/ffmpeg")
    html = client.get("/").text
    assert 'id="video-unavailable"' not in html
