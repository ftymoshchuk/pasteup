"""The status bar pinned to the top of the window, and the result cards that
stay in view beside their steps.

A seller asked for the folder check to stay in view while scrolling, and for
the progress of a job to stay in view and say what Pasteup is doing.
"""

import re
from importlib.resources import files

PACKAGE = files("pasteup")
INDEX_TEMPLATE = PACKAGE / "templates" / "index.html"
APP_JS = PACKAGE / "static" / "js" / "app.js"
STYLES = PACKAGE / "static" / "css" / "styles.css"


def _block(css: str, selector: str) -> str:
    start = css.index(selector + " {")
    return css[start : css.index("}", start)]


def test_the_bar_is_outside_the_grid_and_hidden_until_needed() -> None:
    """Inside the grid, a pinned element stays only as far as its own row."""
    html = INDEX_TEMPLATE.read_text()
    bar = html[html.index('<div id="status-bar"') :]
    bar = bar[: bar.index("</div>\n    </div>")]

    assert html.index('id="status-bar"') < html.index('<main id="main"')
    assert 'class="status-bar" hidden>' in html
    for part in ("status-bar-folder", "status-bar-run", "status-bar-progress", "status-bar-show-files"):
        assert f'id="{part}"' in bar
    assert ">See your files</button>" in bar
    # The cards are the live regions; the bar is not read out again.
    assert "aria-live" not in bar
    assert 'role="status"' not in bar


def test_the_bar_is_fixed_so_showing_it_does_not_move_the_page() -> None:
    css = STYLES.read_text()
    bar = _block(css, ".status-bar")

    assert "position: fixed;" in bar
    assert "top: 0;" in bar


def test_each_result_card_stays_in_view_beside_its_steps_and_no_further() -> None:
    """.result-panel was meant to be sticky, but .card, later in the sheet, made
    it relative; and stuck to the page, the folder check went on over "Your files"."""
    html = INDEX_TEMPLATE.read_text()
    css = STYLES.read_text()
    wide = css[css.index("@media (min-width: 1100px) {") :]
    wide = wide[: wide.index("\n}\n")]

    assert '<div class="result-slot result-slot--scan">\n      <section class="card result-panel result-panel--scan"' in html
    assert '<div class="result-slot result-slot--files">\n      <section class="card result-panel result-panel--files"' in html
    assert "grid-row: 1 / span 2;" in _block(wide, ".result-slot--scan")
    assert "grid-row: 3;" in _block(wide, ".result-slot--files")
    assert "align-self: stretch;" in _block(wide, ".result-slot")
    panel = _block(wide, ".card.result-panel")
    assert "position: sticky;" in panel
    assert "top: calc(1.75rem + var(--status-bar-offset, 0px));" in panel
    # Taller than the window, the card scrolls inside rather than running off it.
    assert "overflow-y: auto;" in _block(wide, ".card.result-panel > .result-card")


def test_the_bar_copies_the_cards_and_shows_each_part_only_while_its_card_is_out_of_view() -> None:
    script = APP_JS.read_text()

    assert "new MutationObserver(updateStatusBarFolder).observe(scanResultEl, watch);" in script
    assert "new MutationObserver(updateStatusBarFiles).observe(generationResultEl, watch);" in script
    assert 'window.addEventListener("scroll", scheduleStatusBarRefresh, { passive: true });' in script
    assert 'statusBarFolderButton.hidden = statusBarFolderButton.dataset.empty !== "false" || cardInView(scanCard);' in script
    assert "statusBarRunEl.hidden = !statusBarState.filesUnseen || filesInView;" in script
    # How a job ended is news until "Your files" has been seen showing it.
    assert "if (filesInView && !statusBarState.filesWorking) {" in script
    assert 'statusBarShowFilesButton.addEventListener("click", () => revealResult(generationResultEl));' in script


def test_starting_a_job_no_longer_jumps_down_to_your_files() -> None:
    """Upscaling from step 1 scrolled the page to the bottom; the bar shows it now."""
    script = APP_JS.read_text()

    assert len(re.findall(r"revealResult\(", script)) == 3
    assert script.count("revealResult(generationResultEl)") == 1


def test_one_bundles_sheets_and_cover_run_in_the_background() -> None:
    script = APP_JS.read_text()

    assert 'runEndpoint: "/api/jobs/runs/generate",' in script
    assert 'await startRun("/api/jobs/runs/generate-cover-collage", readCoverCollagePayload());' in script
    assert 'postJson("/api/jobs/generate-cover-collage"' not in script
