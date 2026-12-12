import re

from fastapi.testclient import TestClient

from pasteup.main import app
from pasteup.static_files import STATIC_DIR

client = TestClient(app)

# Tokens that set shape or type, not colour: the same in both themes.
_SHARED_TOKENS = {"--font-hand", "--font-label", "--font-body", "--font-mono", "--wobble", "--wobble-soft", "--blob"}


def _tokens(css: str, selector: str) -> set[str]:
    block = css[css.index(selector + " {") :]
    block = block[: block.index("\n}")]
    return set(re.findall(r"^\s*(--[\w-]+):", block, flags=re.MULTILINE))


def test_the_page_offers_the_chalkboard_theme() -> None:
    html = client.get("/").text
    button = html[html.index('<button id="theme-toggle"') :]
    button = button[: button.index("</button>")]

    assert 'type="button"' in button
    assert "Chalkboard" in button


def test_the_saved_or_system_theme_is_applied_before_the_sheet_loads() -> None:
    """Without this, a dark-mode seller saw the paper theme flash on every load."""
    html = client.get("/").text
    script = html.index('localStorage.getItem("pasteup-theme")')

    assert "prefers-color-scheme: dark" in html
    assert script < html.index('rel="stylesheet"')


def test_every_colour_has_a_chalkboard_version() -> None:
    css = (STATIC_DIR / "css" / "styles.css").read_text(encoding="utf-8")
    paper = _tokens(css, ":root") - _SHARED_TOKENS
    chalkboard = _tokens(css, ':root[data-theme="dark"]')

    assert paper
    assert paper == chalkboard


def test_the_script_remembers_the_theme_under_the_same_key() -> None:
    script = (STATIC_DIR / "js" / "app.js").read_text(encoding="utf-8")

    assert 'THEME_STORAGE_KEY = "pasteup-theme"' in script
    assert "restoreTheme();" in script
