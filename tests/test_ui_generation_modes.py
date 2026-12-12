import re
from importlib.resources import files

# Read from the installed package, so these also prove the assets ship in it.
PACKAGE = files("pasteup")
INDEX_TEMPLATE = PACKAGE / "templates" / "index.html"
APP_JS = PACKAGE / "static" / "js" / "app.js"


def _squash_whitespace(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def test_index_exposes_batch_validation_controls_and_copy() -> None:
    html = INDEX_TEMPLATE.read_text()
    normalized = _squash_whitespace(html)

    assert 'id="subfolder-picker-section"' in html
    assert 'id="batch-subfolder-checklist"' in html
    assert 'button id="select-all-subfolders-button"' in normalized
    assert 'button id="clear-subfolder-selection-button"' in normalized
    assert 'button id="batch-scan-button" class="primary-button" type="button">Check selected bundles</button>' in normalized
    assert 'id="cover-collage-include-list"' in html
    assert "Cover collage include list" in html
    assert "one per line or comma-separated" in html
    assert 'id="batch-selection-status" class="status-line" role="status" aria-live="polite">Pick bundles, then check them before making images.</p>' in normalized


def test_app_js_requires_batch_validation_before_generation() -> None:
    script = APP_JS.read_text()

    assert 'const batchScanButton = document.getElementById("batch-scan-button");' in script
    assert 'batchParentScanComplete: false,' in script
    assert 'batchValidationReady: false,' in script
    assert 'validatedBatchFolders: [],' in script
    assert 'function setBatchValidationResults(results = []) {' in script
    assert 'function hasValidatedBatchSelection() {' in script
    assert 'async function validateSelectedBatchFolders() {' in script
    assert 'await Promise.all(selectedBatchFolders.map(async (folderPath) => {' in script
    assert 'postJson("/api/jobs/scan-folder", { folder_path: folderPath })' in script
    assert 'function renderBatchCheckSummary() {' in script
    assert 'batchScanButton?.addEventListener("click", async () => {' in script
    assert 'renderPendingResult(generationResultEl, "Check bundles", "Check the picked bundles before making images.");' in script
    assert 'renderPendingResult(generationResultEl, "Check bundles", "Check the picked bundles before making covers.");' in script
    assert 'return hasValidatedBatchSelection();' in script


def test_app_js_rechecks_batch_readiness_when_selection_changes() -> None:
    """Ready only while every picked bundle passed its last check."""
    script = APP_JS.read_text()

    assert 'setBatchValidationResults([]);' in script
    assert 'function refreshBatchValidationReadiness() {' in script
    assert '&& selectedPaths.every((folderPath) => validatedPathSet.has(folderPath));' in script
    assert 'setSelectedBatchFolders(nextSelection);\n      applyBatchSelectionChange();' in script
    assert 'selectAllSubfoldersButton?.addEventListener("click", () => {' in script
    assert 'clearSubfolderSelectionButton?.addEventListener("click", () => {' in script
    assert script.count("applyBatchSelectionChange();") == 3


def test_app_js_checks_every_listed_bundle_after_a_batch_scan() -> None:
    script = APP_JS.read_text()

    assert 'generationState.selectedBatchFolders = generationState.mode === "batch" && selectedBatchFolders.length === 0' in script
    assert 'if (generationState.mode === "batch" && hasSelectedBatchFolders()) {\n    await validateSelectedBatchFolders();' in script
    # Scanning a typed path, choosing a folder in the folder browser, and
    # choosing another "Saves to", or a listing folder that was listed as a
    # bundle, all go on to check the bundles.
    assert script.count("await runExclusive(scanFolderAndCheckBundles);") == 4


def test_app_js_scans_the_folder_picked_inside_a_single_bundle_folder() -> None:
    """Picking a folder used to leave the buttons locked: nothing scanned it."""
    script = APP_JS.read_text()

    assert 'inputFolderEl.value = subfolderPickerEl.value;' in script
    assert 'await runExclusive(() => scanCurrentFolder());' in script


def test_index_offers_a_folder_browser_beside_the_folder_field() -> None:
    html = INDEX_TEMPLATE.read_text()
    normalized = _squash_whitespace(html)

    # Named after the field's label, so it reads "Browse… Bundle folder".
    assert 'aria-labelledby="browse-folder-button input-folder-label"' in html
    assert '<dialog id="folder-browser" class="folder-browser"' in html
    assert 'button id="folder-browser-choose" class="primary-button" type="button">Use this folder</button>' in normalized


def test_index_lets_saves_to_be_typed_or_browsed() -> None:
    """It used to be read-only: always a ---Created--- folder beside the one scanned (#23)."""
    html = INDEX_TEMPLATE.read_text()
    field = html[html.index('<input id="output-folder"') :]
    field = field[: field.index("/>")]

    assert "readonly" not in field
    assert 'aria-labelledby="browse-output-button output-folder-label"' in html


def test_app_js_remembers_saves_to_for_the_folder_scanned() -> None:
    script = APP_JS.read_text()

    assert "outputFolderEl.value = rememberedOutputFor(sourceFolderPath) || buildDerivedOutputPath(sourceFolderPath);" in script
    assert "const key = `${generationState.mode}:${sourceFolderPath}`;" in script
    # Only a folder other than the default is remembered, and storage that is
    # turned off doesn't break the page.
    assert "if (outputPath && outputPath !== buildDerivedOutputPath(sourceFolderPath)) {" in script
    assert "localStorage.setItem(SAVES_TO_STORAGE_KEY, JSON.stringify(remembered));" in script
    assert 'outputFolderEl?.addEventListener("change", applyChosenOutputFolder);' in script
    assert 'browseOutputButton?.addEventListener("click", () => browseForFolder("output"));' in script
    assert 'await useChosenFolder(folderBrowserState.target, chosenPath);' in script
    assert 'if (target === "output") {' in script
    # A "Saves to" or listing folder that isn't made yet is no problem to warn about.
    assert 'const notMadeYet = folderBrowserState.target !== "input" && listing.missing;' in script


def test_app_js_leaves_saves_to_out_of_the_bundle_list() -> None:
    """A -Done- folder inside the folder of bundles used to be listed, and ticked."""
    script = APP_JS.read_text()

    assert "output_folder_path: generationState.outputFolderAtScan || null," in script
    assert "&& outputFolderEl.value.trim() !== generationState.outputFolderAtScan" in script


def test_index_lets_listing_images_go_to_a_folder_of_their_own() -> None:
    """A seller upscales into -Done- and lists from ---Ready---. With one "Saves
    to", the sheets and cover made after an upscale went in -Done- too."""
    html = INDEX_TEMPLATE.read_text()
    step_three = html[html.index('id="output-actions-section"') :]
    field = step_three[step_three.index('<input id="listing-folder"') :]
    field = field[: field.index("/>")]

    assert 'value=""' in field
    assert 'placeholder="The “Saves to” folder"' in field
    assert ">Listing images go to</label>" in step_three
    assert 'aria-labelledby="browse-listing-button listing-folder-label"' in step_three
    assert step_three.index('id="listing-folder"') < step_three.index('id="generate-button"')


def test_app_js_sends_listing_images_to_their_folder_and_resized_ones_to_saves_to() -> None:
    script = APP_JS.read_text()

    assert "return listingFolderEl?.value.trim() || outputFolderEl.value.trim();" in script
    for builder in (
        "function readSingleFolderPayload() {",
        "function readBatchFolderPayload() {",
        "function readCoverCollagePayload(",
        "function buildBatchCoverCollagePayload() {",
        "function readPrintSheetsPayload() {",
        "function buildBatchPrintSheetsPayload() {",
    ):
        body = script[script.index(builder) :]
        body = body[: body.index("\n}\n")]
        assert "readListingOutputPath()" in body, builder
        assert "outputFolderEl" not in body, builder
    for builder in ("function readUpscalePayload() {", "function buildBatchUpscalePayload() {"):
        body = script[script.index(builder) :]
        body = body[: body.index("\n}\n")]
        assert "outputFolderEl.value.trim()" in body, builder
    assert "payload: () => readSingleFolderPayload()," in script


def test_app_js_remembers_the_listing_folder_for_the_folder_scanned() -> None:
    script = APP_JS.read_text()

    assert 'const LISTING_TO_STORAGE_KEY = "pasteup:listing-to";' in script
    assert "localStorage.setItem(LISTING_TO_STORAGE_KEY, JSON.stringify(remembered));" in script
    assert 'listingFolderEl?.addEventListener("change", applyChosenListingFolder);' in script
    assert 'browseListingButton?.addEventListener("click", () => browseForFolder("listing"));' in script
    assert 'browseOnClickInto(listingFolderEl, "listing");' in script
    # Restored, or emptied for a folder with none, whenever "Saves to" is.
    sync = script[script.index("function syncDerivedOutputPath() {") :]
    assert "syncListingOutputPath();" in sync[: sync.index("\n}\n")]
    # Never offered as a bundle.
    assert "subfolder && subfolder.fullPath !== listingPath" in script


def test_app_js_browses_through_the_api_and_scans_the_folder_chosen() -> None:
    script = APP_JS.read_text()

    assert 'postJson("/api/jobs/browse-folder", { folder_path: folderPath })' in script
    assert "folderBrowserEl.showModal();" in script
    # Only the latest listing is drawn, so a slow one can't replace a newer one.
    assert "if (requestId !== folderBrowserState.requestId) {\n    return;\n  }" in script
    assert "inputFolderEl.value = chosenPath;" in script
    # Disabled with the scan buttons while a job runs.
    assert "[scanButton, batchScanButton, browseFolderButton, browseOutputButton, browseListingButton].forEach((button) => {" in script


def test_app_js_opens_the_computers_own_folder_window_first() -> None:
    """Browse opens Finder's or File Explorer's window, not only Pasteup's own browser."""
    script = APP_JS.read_text()
    browse = script[script.index("async function browseForFolder(target) {") :]
    browse = browse[: browse.index("\n}\n")]

    assert 'browseFolderButton?.addEventListener("click", () => browseForFolder("input"));' in script
    assert 'postJson("/api/jobs/pick-folder", {' in browse
    assert "start_path: folderToStartFrom(target)," in browse
    assert "title: describeFolderToChoose(target)," in browse
    # Buttons are locked while the window is open, and it may be behind the browser.
    assert "await runExclusive(async () => {" in browse
    assert "it may be behind this one." in browse
    # A folder chosen there is used as one chosen in Pasteup's own browser.
    assert "await useChosenFolder(target, answer.path);" in browse
    # Where no window can be shown, Pasteup's own browser opens, and from then
    # on straight away.
    assert 'if (answer.status === "unavailable") {\n    folderWindowState.unavailable = true;\n    openFolderBrowser(target);' in browse
    assert "if (folderWindowState.unavailable) {\n    openFolderBrowser(target);" in browse
    # Closing it changes nothing; anything else says why.
    assert 'isError: answer.status !== "cancelled"' in browse


def test_a_click_into_a_folder_field_opens_the_folder_window() -> None:
    """Clicking the path field used to only place the caret: the window opened from Browse… alone."""
    script = APP_JS.read_text()
    html = INDEX_TEMPLATE.read_text()
    styles = (PACKAGE / "static" / "css" / "styles.css").read_text()
    handler = script[script.index("function browseOnClickInto(fieldEl, target) {") :]
    handler = handler[: handler.index("\n}\n")]

    assert 'browseOnClickInto(inputFolderEl, "input");' in script
    assert 'browseOnClickInto(outputFolderEl, "output");' in script
    # Only the click that moves focus into the field: once it has focus, a
    # click places the caret, so a path can still be typed or pasted.
    assert "openOnClick = event.button === 0 && document.activeElement !== fieldEl;" in handler
    assert "if (!openOnClick) {\n      return;\n    }" in handler
    assert "browseForFolder(target);" in handler
    assert 'placeholder="Click to choose a folder, or type its path"' in html
    assert ".folder-field input:not(:focus) {\n  cursor: pointer;\n}" in styles


def test_resize_has_a_dpi_of_its_own_that_may_be_left_empty() -> None:
    """It used step 2's DPI, further down the page, and couldn't keep a file's own."""
    html = INDEX_TEMPLATE.read_text()
    script = APP_JS.read_text()
    panel = html[html.index('id="quick-jobs-section"') : html.index('id="upscale-button"')]

    assert '<label class="field-label" for="upscale-dpi">DPI</label>' in panel
    assert 'id="upscale-dpi" type="number" value="{{ defaults.dpi }}" min="1" max="1200"' in panel
    assert "Leave it empty to keep each file's own." in panel
    assert "DPI from step 2" not in panel
    # Empty is sent as null, which keeps each file's own; both requests send it.
    assert 'return typed === "" ? null : Number(typed);' in script
    assert script.count("    dpi: readUpscaleDpi(),") == 2
    assert "readOutputQualitySettings().dpi" not in script[script.index("function readUpscalePayload") :][:600]
    assert 'if (upscaleButton.disabled || !validateUpscaleDpi()) {' in script


def test_the_check_and_the_result_show_sizes_and_dpi() -> None:
    script = APP_JS.read_text()

    assert "summaryRows: describeCheckedSizes(result.image_sizes)," in script
    assert "summaryRows: describeSavedSizes(result.image_sizes, result.dpi ?? null)," in script
    assert "...describeSavedSizes(result.image_sizes, result.dpi ?? null)," in script
    # The check's print size follows the DPI typed.
    assert 'upscaleDpiEl?.addEventListener("input", refreshScanSheetCounts);' in script
    assert "const dpi = readUpscaleDpi() || largest.dpi;" in script


def test_the_cover_tile_asks_for_a_title_and_its_fonts() -> None:
    """Covers had no title (#25)."""
    html = INDEX_TEMPLATE.read_text()
    tile = html[html.index('aria-labelledby="cover-title"') : html.index('id="cover-collage-button"')]

    assert '<input id="cover-title-on" type="checkbox" checked' in tile
    for field in ("cover-title-text", "cover-count", "cover-subtitle", "cover-licence", "cover-title-font", "cover-text-font"):
        assert f'id="{field}"' in tile
    assert 'id="cover-subtitle" type="text" value="Clipart Bundle"' in tile
    assert 'id="cover-licence" type="text" value="Commercial License"' in tile
    # Pasteup's own fonts are there before the computer's are read.
    assert '<select id="cover-title-font" data-default="{{ default_title_font }}">' in tile
    assert '<img id="cover-preview-image" alt="Preview of the cover" />' in tile
    assert 'id="cover-shuffle-button"' in html


def test_app_js_previews_the_cover_and_saves_the_cover_previewed() -> None:
    script = APP_JS.read_text()

    assert "cover_title: readCoverTitle()," in script
    assert script.count("cover_title: readCoverTitle(),") == 2
    assert "    seed: coverState.seed," in script
    assert 'postJson("/api/jobs/preview-cover-collage", readCoverCollagePayload())' in script
    assert "coverState.seed = data.seed;" in script
    assert 'coverShuffleButton?.addEventListener("click", () => scheduleCoverPreview({ shuffle: true }));' in script
    # The title and count are the server's suggestion, filled in for each new folder.
    assert 'coverTitleTextEl.value = result.suggested_title ?? "";' in script
    assert "applyCoverTitleSuggestion(result, scannedFolderPath);" in script
    # In Many bundles each bundle's title and count are its own.
    assert "title: eachBundlesOwn ? null : coverTitleTextEl?.value ?? null," in script
    assert 'const { ok, data } = await getJson("/api/jobs/fonts");' in script
    # Only the latest preview is shown.
    assert "if (requestId !== coverState.requestId) {\n    return;\n  }" in script


def test_index_has_a_status_line_for_the_folder_window() -> None:
    html = INDEX_TEMPLATE.read_text()

    assert '<p id="folder-window-status" class="status-line" role="status" aria-live="polite"></p>' in html


def test_index_offers_resizing_and_format_changes_in_step_one() -> None:
    """Making images bigger, or a JPG of each PNG, used to wait in step 3, behind
    the page set-up; it is offered once the folder checks out."""
    html = INDEX_TEMPLATE.read_text()
    normalized = _squash_whitespace(html)
    step_one = html[html.index('id="step-1-title"') : html.index('id="scan-result-heading"')]
    step_three = html[html.index('id="step-3-title"') : html.index('id="generation-result-heading"')]

    assert 'id="quick-jobs-section"' in step_one
    assert 'id="upscale-button"' in step_one and 'id="upscale-button"' not in step_three
    # Hidden until a folder checks out.
    assert '<section id="quick-jobs-section" class="subpanel quick-jobs hidden" hidden' in html

    scale = html[html.index('<select id="upscale-scale"') : html.index("</select>", html.index('<select id="upscale-scale"'))]
    assert '<option value="1">Same size</option>' in scale
    assert [f'<option value="{factor}"' in scale for factor in (2, 3, 4)] == [True, True, True]
    assert '<option value="2" selected>2x bigger</option>' in scale
    save_as = html[html.index('<select id="upscale-save-as"') : html.index("</select>", html.index('<select id="upscale-save-as"'))]
    assert '<option value="both" selected>PNG and JPG</option>' in save_as
    assert '<option value="png">PNG</option>' in save_as
    assert '<option value="jpg">JPG</option>' in save_as

    assert 'button id="upscale-button" class="secondary-button" type="button" disabled>Upscale images</button>' in normalized
    # Upscaled images used to go in an Upscaled folder (before 0.3.0).
    panel = normalized[normalized.index('id="upscale-title"') : normalized.index('id="upscale-button"')]
    assert "Upscaled folder" not in panel
    assert "A bundle with its own PNG and JPG folders keeps each image in its format." in panel
    assert "At the same size the pixels don't change: an image already in its new format is copied, with only its DPI changed." in panel


def test_app_js_shows_the_resize_panel_once_the_folder_checks_out() -> None:
    script = APP_JS.read_text()

    assert "quickJobsSectionEl.hidden = !upscaleReady;" in script
    assert "save_as: readUpscaleSaveAs()," in script
    # The button says what it does: upscale, or only save in another format.
    assert "return bundles ? `Save ${bundles} as ${formats}` : `Save as ${formats}`;" in script
    assert 'upscaleScaleEl?.addEventListener("change", updateOutputActionState);' in script
    assert 'upscaleSaveAsEl?.addEventListener("change", updateOutputActionState);' in script


def test_app_js_upscales_one_bundle_or_many() -> None:
    script = APP_JS.read_text()

    # In the background, as runs: even one bundle takes a second or two an image.
    assert 'startRun("/api/jobs/runs/upscale-images", readUpscalePayload())' in script
    assert 'startRun("/api/jobs/runs/upscale-images-batch", payload)' in script
    # Unlocked on the same terms as a cover, and locked while a job runs.
    assert "const upscaleReady = coverCollageReady;" in script
    assert "upscaleButton.disabled = !upscaleReady || generationState.busy;" in script


def test_app_js_renders_batch_cover_collage_results_per_folder() -> None:
    script = APP_JS.read_text()

    assert 'function renderBatchFolderOutcomeSection(results, kind, scale) {' in script
    assert 'function renderBatchSummary(result, kind) {' in script
    assert 'if (Array.isArray(result.bundle_results)) {' in script
    assert '{ label: "Bundles done", value: `${doneCount} of ${totalCount}` },' in script
    assert 'renderListSection("Each bundle", lines, "", { limit: Infinity });' in script
    assert 'startRun("/api/jobs/runs/generate-cover-collage-batch", payload)' in script
    assert 'renderGenerationSummary(result, "sheets");' in script


def test_app_js_counts_batch_sheets_from_pages_not_files() -> None:
    """Batch sheet results carry no file list, so "files written" used to read 0."""
    script = APP_JS.read_text()

    assert '{ label: "Sheets", value: pluralize(sum("pages_generated"), "sheet") },' in script
    assert 'bundleResult?.success && (isCover || (bundleResult.pages_generated ?? 0) > 0)' in script


def test_app_js_reads_result_details_from_fields_not_prose() -> None:
    script = APP_JS.read_text()

    assert 'describeLeftOutImages(result.images_dropped ?? 0),' in script
    assert 'result.images_skipped > 0' in script
    assert 'result.backgrounds_cleaned > 0' in script


def test_app_js_returns_focus_to_the_button_that_started_an_action() -> None:
    """Disabling the focused button used to leave keyboard users at the top of the page."""
    script = APP_JS.read_text()
    run_exclusive = script[script.index("async function runExclusive(action) {") :]
    run_exclusive = run_exclusive[: run_exclusive.index("\n}\n")]

    assert "const startedFrom = document.activeElement;" in run_exclusive
    assert "startedFrom.focus();" in run_exclusive


def test_app_js_routes_every_request_through_the_error_aware_helper() -> None:
    """A failed request used to render as "Finished — Done."."""
    script = APP_JS.read_text()

    assert script.count("fetch(") == 1
    assert "if (response.ok && data) {" in script
    assert "typeof data?.detail === \"string\"" in script
    # Sheets of a mode without a run, and starting a run for everything else.
    assert script.count("renderFailedResult(generationResultEl, errorMessage);") == 2
    assert "await runExclusive(runPageGeneration);" in script
    assert "await runExclusive(runCoverCollage);" in script
    assert "await runExclusive(runUpscale);" in script


def test_app_js_follows_a_background_run_until_it_ends() -> None:
    """A batch used to show "Working…" until it was done, and forever if Pasteup stopped."""
    script = APP_JS.read_text()
    follow_run = script[script.index("async function followRun(status) {") :]
    follow_run = follow_run[: follow_run.index("\n}\n")]

    assert 'runEndpoint: "/api/jobs/runs/generate-all-folders",' in script
    assert "await startRun(config.runEndpoint, config.payload());" in script
    assert "getJson(`/api/jobs/runs/${encodeURIComponent(current.run_id)}`)" in follow_run
    assert "renderRunProgress(current);" in follow_run
    assert 'renderGenerationSummary(current.result, current.kind);' in follow_run
    # Forgotten in a restart, or no answer at all: reported as stopped.
    assert "if (answer.status === 404) {" in follow_run
    assert "if (failuresInARow >= RUN_LOST_AFTER_FAILURES) {" in follow_run
    assert follow_run.count("renderFailedResult(generationResultEl,") == 3


def test_app_js_shows_which_bundle_a_run_is_on_without_flooding_a_screen_reader() -> None:
    script = APP_JS.read_text()

    assert "return `${doing} bundle ${status.bundle_number} of ${status.bundles_total}: ${status.bundle_name}`;" in script
    assert 'parts.push(after > 0 ? `${pluralize(after, "bundle")} to go after this one` : "The last bundle");' in script
    # The step says what it is doing and where, as "Saving the sheets in ---Ready---: 2 of 5".
    assert "parts.push(`${status.step}: ${status.step_done} of ${status.step_total}`);" in script
    # Drawn once per run, then only changed text is replaced; the per-image
    # count, which changes every second, is not read out.
    assert 'if (progressEl?.dataset.runId !== status.run_id) {' in script
    assert '<p class="run-progress__detail" aria-hidden="true"></p>' in script
    assert "function setTextIfChanged(element, text) {" in script


def test_app_js_goes_back_to_a_run_after_a_reload() -> None:
    script = APP_JS.read_text()

    assert 'const { ok, data: status } = await getJson("/api/jobs/runs/latest");' in script
    assert 'status.status !== "running" && status.run_id !== rememberedRun()' in script
    assert "await runExclusive(() => followRun(status));" in script
    assert script.rstrip().endswith("resumeRun();") or "\nresumeRun();\n" in script


def test_app_js_reads_and_resets_manual_cover_collage_include_list() -> None:
    script = APP_JS.read_text()

    assert 'const coverCollageIncludeListEl = document.getElementById("cover-collage-include-list");' in script
    assert 'function readSelectedCoverCollageImages() {' in script
    assert '.split(/[\\n,]+/u)' in script
    assert 'selected_cover_images: readSelectedCoverCollageImages(),' in script
    assert 'function resetCoverCollageIncludeList() {' in script
    assert 'resetCoverCollageIncludeList();' in script


def test_index_offers_showcase_sheets_first() -> None:
    """Showcase sheets (#24): every image, side by side, filling each sheet."""
    html = INDEX_TEMPLATE.read_text()
    select = html[html.index('<select id="sheet-layout"') : html.index("</select>", html.index('<select id="sheet-layout"'))]

    assert '<option value="showcase" selected>Showcase</option>' in select
    assert '<option value="grid">Grid of 12</option>' in select
    assert select.index('value="showcase"') < select.index('value="grid"')
    assert '<input id="images-per-sheet" type="number" value="12" min="1" max="30" step="1" />' in html
    # A showcase places every image, so the part-filled page is the grid's alone.
    assert '<label id="include-partial-page-option" class="check" hidden>' in html


def test_app_js_sends_the_sheet_layout_and_describes_it() -> None:
    script = APP_JS.read_text()

    assert 'include_partial_page: readSheetLayout() === "grid" && Boolean(includePartialPageEl?.checked),' in script
    assert "layout: readSheetLayout()," in script
    assert "images_per_page: readImagesPerSheet()," in script
    # Shared out as services/showcase.py does, so the check says what will be made.
    assert "return Array.from({ length: sheetCount }, (_, index) => base + (index < extra ? 1 : 0));" in script
    assert 'if (readSheetLayout() === "showcase" || imageCount - fullSheets * IMAGES_PER_SHEET <= 0) {' in script
    assert "if (!validateSheetSettings()) {" in script
    assert "  updateSheetLayoutControls();\n  refreshScanSheetCounts();" in script
