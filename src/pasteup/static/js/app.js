const THEME_STORAGE_KEY = "pasteup-theme";
// Matches IMAGES_PER_PAGE in services/image_batcher.py: a sheet is a 4 x 3 grid.
const IMAGES_PER_SHEET = 12;
const PART_FILLED_OPTION = "“Include a part-filled last page”";
const GENERATION_MODES = {
  single: {
    inputLabel: "Bundle folder",
    outputLabel: "Saves to",
    endpoint: "/api/jobs/generate",
    // In the background, so the status bar can say what it is doing.
    runEndpoint: "/api/jobs/runs/generate",
    payload: () => readSingleFolderPayload(),
    statusMessage: "Making preview sheets…",
    buttonText: "Make preview sheets",
    helpText: "Point Pasteup at the folder that holds one bundle's images.",
    modeStepCopy: "Counts your images and checks they can be read.",
    folderStepCopy: "Results go in a ---Created--- folder next to it, or in another folder you choose.",
    outputStepCopy: "Preview sheets of every image, a cover for the listing, or print sheets to sell.",
    outputHintReady: "Ready! Make preview sheets, a cover or print sheets.",
  },
  batch: {
    inputLabel: "Folder of bundles",
    outputLabel: "Saves to",
    endpoint: "/api/jobs/generate-all-folders",
    // Started in the background, to show progress while it runs.
    runEndpoint: "/api/jobs/runs/generate-all-folders",
    payload: () => readBatchFolderPayload(),
    statusMessage: "Making preview sheets for the selected bundles…",
    buttonText: "Make preview sheets",
    helpText: "Point Pasteup at a folder with one folder inside per bundle.",
    modeStepCopy: "Lists the bundle folders inside and checks each one.",
    folderStepCopy: "Each bundle gets a folder of its own inside a ---Created--- folder next to it, or inside another folder you choose.",
    outputStepCopy: "Preview sheets, a cover or print sheets for every bundle you checked.",
    outputHintReady: "Ready! Make images for the checked bundles.",
  },
};

const generationModeEls = document.querySelectorAll('input[name="generation-mode"]');
const inputFolderLabelEl = document.getElementById("input-folder-label");
const outputFolderLabelEl = document.getElementById("output-folder-label");
const modeHelpEl = document.getElementById("mode-help");
const modeStepCopyEl = document.getElementById("mode-step-copy");
const folderStepCopyEl = document.getElementById("folder-step-copy");
const outputStepCopyEl = document.getElementById("output-step-copy");
const inputFolderEl = document.getElementById("input-folder");
const outputFolderEl = document.getElementById("output-folder");
const listingFolderEl = document.getElementById("listing-folder");
const pageWidthEl = document.getElementById("page-width");
const pageHeightEl = document.getElementById("page-height");
const gapEl = document.getElementById("gap");
const marginEl = document.getElementById("margin");
const formatEl = document.getElementById("format");
const createPreviewVideoEl = document.getElementById("create-preview-video");
const videoDurationSecondsEl = document.getElementById("video-duration-seconds");
const videoTransitionEl = document.getElementById("video-transition");
const createPreviewVideoHelpEl = document.getElementById("create-preview-video-help");
const coverCollageTemplateEl = document.getElementById("cover-collage-template");
const coverTitleOnEl = document.getElementById("cover-title-on");
const coverTitleSettingsEl = document.getElementById("cover-title-settings");
const coverTitleOwnEl = document.getElementById("cover-title-own");
const coverCountOwnEl = document.getElementById("cover-count-own");
const coverTitleTextEl = document.getElementById("cover-title-text");
const coverCountEl = document.getElementById("cover-count");
const coverSubtitleEl = document.getElementById("cover-subtitle");
const coverLicenceEl = document.getElementById("cover-licence");
const coverTitleFontEl = document.getElementById("cover-title-font");
const coverTextFontEl = document.getElementById("cover-text-font");
const coverTitleHelpEl = document.getElementById("cover-title-help");
const coverPreviewEl = document.getElementById("cover-preview");
const coverPreviewImageEl = document.getElementById("cover-preview-image");
const coverPreviewStatusEl = document.getElementById("cover-preview-status");
const coverShuffleButton = document.getElementById("cover-shuffle-button");
const coverCollageIncludeListEl = document.getElementById("cover-collage-include-list");
const pageUnitEl = document.getElementById("page-unit");
const dpiEl = document.getElementById("dpi");
const watermarkEl = document.getElementById("watermark");
const backgroundCleanModeEl = document.getElementById("background-clean-mode");
const backgroundToleranceEl = document.getElementById("background-tolerance");
const backgroundFeatherEl = document.getElementById("background-feather");
const includePartialPageEl = document.getElementById("include-partial-page");
const includePartialPageOptionEl = document.getElementById("include-partial-page-option");
const sheetLayoutEl = document.getElementById("sheet-layout");
const imagesPerSheetEl = document.getElementById("images-per-sheet");
const showcaseSettingsEl = document.getElementById("showcase-settings");
const sheetsCopyEl = document.getElementById("sheets-copy");

const upscaleScaleEl = document.getElementById("upscale-scale");
const upscaleSaveAsEl = document.getElementById("upscale-save-as");
const upscaleDpiEl = document.getElementById("upscale-dpi");
const printPaperEls = document.querySelectorAll('input[name="print-paper"]');
const printDpiEl = document.getElementById("print-dpi");
const printMarginEl = document.getElementById("print-margin");
const printGapEl = document.getElementById("print-gap");
const printUnitEl = document.getElementById("print-unit");
const printCutLinesEl = document.getElementById("print-cut-lines");
const printNoteEl = document.getElementById("print-note");
const quickJobsSectionEl = document.getElementById("quick-jobs-section");

const scanButton = document.getElementById("scan-button");
const generateButton = document.getElementById("generate-button");
const coverCollageButton = document.getElementById("cover-collage-button");
const upscaleButton = document.getElementById("upscale-button");
const printButton = document.getElementById("print-button");
const outputActionsSectionEl = document.getElementById("output-actions-section");
const outputActionsHintEl = document.getElementById("output-actions-hint");
const themeToggleButton = document.getElementById("theme-toggle");
const themeToggleLabelEl = themeToggleButton?.querySelector(".theme-toggle__label");
const scanResultEl = document.getElementById("scan-result");
const generationResultEl = document.getElementById("generation-result");
const subfolderSectionEl = document.getElementById("subfolder-picker-section");
const subfolderSingleControlsEl = document.getElementById("subfolder-single-controls");
const subfolderBatchControlsEl = document.getElementById("subfolder-batch-controls");
const subfolderPickerEl = document.getElementById("subfolder-picker");
const batchSubfolderChecklistEl = document.getElementById("batch-subfolder-checklist");
const useSubfolderButton = document.getElementById("use-subfolder-button");
const selectAllSubfoldersButton = document.getElementById("select-all-subfolders-button");
const clearSubfolderSelectionButton = document.getElementById("clear-subfolder-selection-button");
const batchScanButton = document.getElementById("batch-scan-button");
const batchSelectionSummaryEl = document.getElementById("batch-selection-summary");
const batchSelectionStatusEl = document.getElementById("batch-selection-status");
const videoSettingsEl = document.getElementById("video-settings");
const backgroundCleanSettingsEl = document.getElementById("background-clean-settings");
const browseFolderButton = document.getElementById("browse-folder-button");
const browseOutputButton = document.getElementById("browse-output-button");
const browseListingButton = document.getElementById("browse-listing-button");
// Only on the page where Pasteup can open folders for this browser.
const openOutputButton = document.getElementById("open-output-button");
const folderBrowserEl = document.getElementById("folder-browser");
const folderBrowserTitleEl = document.getElementById("folder-browser-title");
const folderBrowserPlacesEl = document.getElementById("folder-browser-places");
const folderBrowserCrumbsEl = document.getElementById("folder-browser-crumbs");
const folderBrowserNoticeEl = document.getElementById("folder-browser-notice");
const folderBrowserListEl = document.getElementById("folder-browser-list");
const folderBrowserStatusEl = document.getElementById("folder-browser-status");
const folderBrowserCancelButton = document.getElementById("folder-browser-cancel");
const folderBrowserChooseButton = document.getElementById("folder-browser-choose");
const folderWindowStatusEl = document.getElementById("folder-window-status");

const generationState = {
  mode: document.querySelector('input[name="generation-mode"]:checked')?.value || "single",
  singleFolderReady: false,
  scannedRootFolder: "",
  outputDerivationSourceFolder: "",
  selectedWorkingFolder: "",
  availableSubfolders: [],
  selectedBatchFolders: [],
  batchParentScanComplete: false,
  batchValidationReady: false,
  validatedBatchFolders: [],
  batchValidationResults: [],
  validatedBatchSelectionSignature: "",
  // "Saves to" when the folder was last scanned, which the bundle list leaves out.
  outputFolderAtScan: "",
  // The last scan's answer, to say again when the sheet layout changes.
  lastScanResult: null,
  busy: false,
};

// Every request goes through here and answers JSON. Failures arrive in three
// shapes: a `message` from a failed generation, FastAPI's `detail` (a string, or
// a list of validation errors), or no JSON at all when the request never
// completed. They are normalised here so no caller renders an error as success.
// `status` is the HTTP status, or 0 when no answer came at all.
async function requestJson(url, { method = "GET", payload } = {}) {
  let response;
  try {
    response = await fetch(url, {
      method,
      // A run's progress is asked after every second; never from the cache.
      cache: "no-store",
      ...(payload === undefined
        ? {}
        : { headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) }),
    });
  } catch (error) {
    return { ok: false, status: 0, data: null, errorMessage: `Can't reach Pasteup. Is it still running? (${error.message})` };
  }

  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (response.ok && data) {
    return { ok: true, status: response.status, data, errorMessage: "" };
  }

  return { ok: false, status: response.status, data, errorMessage: describeErrorResponse(response, data) };
}

function postJson(url, payload) {
  return requestJson(url, { method: "POST", payload });
}

function getJson(url) {
  return requestJson(url);
}

function describeErrorResponse(response, data) {
  if (typeof data?.message === "string" && data.message) {
    return data.message;
  }

  if (typeof data?.detail === "string" && data.detail) {
    return data.detail;
  }

  if (Array.isArray(data?.detail) && data.detail.length > 0) {
    return data.detail
      .map((issue) => {
        const field = Array.isArray(issue?.loc) ? issue.loc.filter((part) => part !== "body").join(".") : "";
        return field ? `${field}: ${issue?.msg}` : String(issue?.msg ?? "");
      })
      .join(" ");
  }

  return `The server returned an error (HTTP ${response.status}${response.statusText ? ` ${response.statusText}` : ""}).`;
}

// One request-backed action at a time: while it runs, the action buttons are
// disabled, so a second click cannot start a duplicate export. Disabling the
// focused button drops keyboard focus to the page, so afterwards it goes back
// to that button, rather than leaving a keyboard user at the top of the page.
async function runExclusive(action) {
  if (generationState.busy) {
    return;
  }

  const startedFrom = document.activeElement;
  setBusy(true);
  try {
    await action();
  } finally {
    setBusy(false);
    // Unless focus has been put somewhere else in the meantime.
    if (document.activeElement === document.body && startedFrom !== document.body && startedFrom?.isConnected) {
      startedFrom.focus();
    }
  }
}

function setBusy(isBusy) {
  generationState.busy = Boolean(isBusy);
  document.body.classList.toggle("is-busy", generationState.busy);
  recomputeStepFiveState();
}

// Each result card sits beside its step on wide screens and below it on narrow
// ones, where it can be out of view: the status bar's buttons bring it back.
function revealResult(container) {
  const panel = container.closest(".result-panel") || container;
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  panel.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "start" });
}

function fileName(path) {
  return String(path).split(/[\\/]/).pop() || String(path);
}

// Print resolution and background cleaning. Kept separate from the video
// settings so the cover-collage payloads, which enumerate their fields rather
// than spreading everything, can pick these up without also sending video keys
// their endpoint does not accept.
function readOutputQualitySettings() {
  return {
    page_unit: pageUnitEl?.value || "px",
    dpi: Number(dpiEl?.value) || 300,
    watermark: watermarkEl?.value.trim() ?? "",
    ...readBackgroundCleanSettings(),
  };
}

// The watermark is usually the shop's name, so it is kept for next time.
const WATERMARK_STORAGE_KEY = "pasteup:watermark";

function restoreWatermark() {
  try {
    const saved = localStorage.getItem(WATERMARK_STORAGE_KEY);
    if (watermarkEl && saved && !watermarkEl.value) {
      watermarkEl.value = saved;
    }
  } catch {
    // Storage turned off: the field starts empty.
  }
}

function rememberWatermark() {
  try {
    localStorage.setItem(WATERMARK_STORAGE_KEY, watermarkEl?.value.trim() ?? "");
  } catch {
    // Without storage, it is typed again next time.
  }
}

// Print sheets take the clean-up from step 2, but not its page size or DPI.
function readBackgroundCleanSettings() {
  const backgroundCleanMode = backgroundCleanModeEl?.value || "off";
  return {
    background_clean_mode: backgroundCleanMode,
    // Hidden while cleaning is off, so only sent when it is on: a value left
    // out of range in a hidden field must not fail the request.
    ...(backgroundCleanMode === "off" ? {} : {
      background_tolerance: Number(backgroundToleranceEl?.value ?? 240),
      background_feather: Number(backgroundFeatherEl?.value ?? 1),
    }),
  };
}

function readCommonGenerationSettings() {
  return {
    ...readOutputQualitySettings(),
    // The part-filled page belongs to the grid; a showcase places every image.
    include_partial_page: readSheetLayout() === "grid" && Boolean(includePartialPageEl?.checked),
    layout: readSheetLayout(),
    images_per_page: readImagesPerSheet(),
    page_width: Number(pageWidthEl.value),
    page_height: Number(pageHeightEl.value),
    gap: Number(gapEl.value),
    margin: Number(marginEl.value),
    format: formatEl.value,
    create_preview_video: Boolean(createPreviewVideoEl?.checked),
    // Likewise hidden while no video is wanted.
    duration_seconds: createPreviewVideoEl?.checked ? Number(videoDurationSecondsEl?.value) : undefined,
    transition: videoTransitionEl?.value || "none",
  };
}

function readSheetLayout() {
  return sheetLayoutEl?.value === "grid" ? "grid" : "showcase";
}

function readImagesPerSheet() {
  return Number(imagesPerSheetEl?.value) || IMAGES_PER_SHEET;
}

// A showcase shares images out evenly over the fewest sheets that hold them,
// larger sheets first, as services/showcase.py does: 13 make 7 and 6.
function planShowcaseSheets(imageCount) {
  const perSheet = Math.max(1, readImagesPerSheet());
  const sheetCount = Math.ceil(imageCount / perSheet);
  if (sheetCount === 0) {
    return [];
  }
  const base = Math.floor(imageCount / sheetCount);
  const extra = imageCount % sheetCount;
  return Array.from({ length: sheetCount }, (_, index) => base + (index < extra ? 1 : 0));
}

function countSheets(imageCount, fullSheets) {
  return readSheetLayout() === "showcase" ? planShowcaseSheets(imageCount).length : fullSheets;
}

function validateSheetSettings() {
  if (readSheetLayout() !== "showcase" || !imagesPerSheetEl) {
    return true;
  }
  const value = Number(imagesPerSheetEl.value);
  if (Number.isInteger(value) && value >= 1 && value <= 30) {
    return true;
  }
  reportSettingsProblem("Most images a sheet must be a whole number from 1 to 30.", imagesPerSheetEl);
  return false;
}

function updateSheetLayoutControls() {
  const isShowcase = readSheetLayout() === "showcase";
  if (showcaseSettingsEl) {
    showcaseSettingsEl.hidden = !isShowcase;
  }
  if (includePartialPageOptionEl) {
    includePartialPageOptionEl.hidden = isShowcase;
  }
  if (sheetsCopyEl) {
    sheetsCopyEl.textContent = isShowcase
      ? "Every image, side by side, filling each sheet."
      : `Every image, ${IMAGES_PER_SHEET} to a sheet in a grid.`;
  }
}

// What the check said about sheets depends on the layout, and its print size
// on the DPI to upscale at, so it is said again when either changes.
function refreshScanSheetCounts() {
  if (generationState.busy) {
    return;
  }
  if (generationState.mode === "batch" && generationState.batchValidationResults.length > 0) {
    renderBatchCheckSummary();
  } else if (generationState.mode === "single" && generationState.lastScanResult?.valid) {
    renderScanSummary(generationState.lastScanResult);
  }
}

// Point at the field to fix: open the section it is in, then let the browser
// focus it and show its own range message beside it.
function reportSettingsProblem(message, field) {
  renderResultCard(generationResultEl, { tone: "warning", badgeLabel: "Check settings", message });
  const disclosure = field?.closest("details");
  if (disclosure) {
    disclosure.open = true;
  }
  if (field?.reportValidity()) {
    field.focus();
  }
}

function validateVideoGenerationSettings() {
  if (!createPreviewVideoEl?.checked) {
    return true;
  }

  const commonSettings = readCommonGenerationSettings();
  const maxDurationSeconds = Number(videoDurationSecondsEl?.max) || 120;

  if (!(commonSettings.duration_seconds > 0) || commonSettings.duration_seconds > maxDurationSeconds) {
    reportSettingsProblem(`The video must be 1 to ${maxDurationSeconds} seconds long.`, videoDurationSecondsEl);
    return false;
  }

  return true;
}

function validateDpiSetting() {
  const { dpi } = readOutputQualitySettings();
  if (!Number.isFinite(dpi) || dpi <= 0 || dpi > 1200) {
    reportSettingsProblem("DPI must be between 1 and 1200.", dpiEl);
    return false;
  }

  return true;
}

// Empty keeps each file's own DPI, so only a number given is checked.
function validateUpscaleDpi() {
  const dpi = readUpscaleDpi();
  if (dpi !== null && (!Number.isInteger(dpi) || dpi <= 0 || dpi > 1200)) {
    reportSettingsProblem("DPI must be a whole number from 1 to 1200, or empty to keep each file's own.", upscaleDpiEl);
    return false;
  }

  return true;
}

function validateOutputQualitySettings() {
  if (!validateDpiSetting()) {
    return false;
  }

  const quality = readOutputQualitySettings();
  if (quality.background_clean_mode === "off") {
    return true;
  }

  if (!(quality.background_tolerance >= 0 && quality.background_tolerance <= 255)) {
    reportSettingsProblem("Tolerance must be between 0 and 255.", backgroundToleranceEl);
    return false;
  }

  if (!(quality.background_feather >= 0 && quality.background_feather <= 25)) {
    reportSettingsProblem("Edge softening must be between 0 and 25.", backgroundFeatherEl);
    return false;
  }

  return true;
}

function readMainInputFolderPath() {
  return inputFolderEl.value.trim();
}

function readWorkingFolderPath() {
  return generationState.selectedWorkingFolder || readMainInputFolderPath();
}

function clearSelectedWorkingFolder() {
  generationState.selectedWorkingFolder = "";
}

function normalizeSelectedBatchFolders(selectedPaths = generationState.selectedBatchFolders, availableSubfolders = generationState.availableSubfolders) {
  const availablePathSet = new Set((Array.isArray(availableSubfolders) ? availableSubfolders : []).map(({ fullPath }) => fullPath));
  const seenPaths = new Set();

  return (Array.isArray(selectedPaths) ? selectedPaths : [])
    .map((path) => (typeof path === "string" ? path.trim() : ""))
    .filter((path) => path && availablePathSet.has(path) && !seenPaths.has(path) && seenPaths.add(path));
}

function setSelectedBatchFolders(selectedPaths = []) {
  generationState.selectedBatchFolders = normalizeSelectedBatchFolders(selectedPaths);
}

function resetBatchValidationState() {
  generationState.batchParentScanComplete = false;
  generationState.batchValidationReady = false;
  generationState.validatedBatchFolders = [];
  generationState.batchValidationResults = [];
  generationState.validatedBatchSelectionSignature = "";
}

function hasSelectedBatchFolders() {
  return getSelectedBatchFolderPaths().length > 0;
}

function setBatchParentScanComplete(isComplete) {
  generationState.batchParentScanComplete = Boolean(isComplete);
  if (!generationState.batchParentScanComplete) {
    generationState.batchValidationReady = false;
    generationState.validatedBatchSelectionSignature = "";
  }
}

function getBatchSelectionSignature(selectedPaths = getSelectedBatchFolderPaths()) {
  return [...selectedPaths].sort().join("||");
}

function setBatchValidationResults(results = []) {
  generationState.batchValidationResults = Array.isArray(results) ? results : [];
  generationState.validatedBatchFolders = generationState.batchValidationResults
    .filter((result) => result?.valid && typeof result.folderPath === "string")
    .map((result) => result.folderPath);
  refreshBatchValidationReadiness();
}

// A selection is ready when every picked bundle passed its last check, so
// unticking a bundle (say, one that failed) needs no new check; picking one
// that was never checked, or that failed, does.
function refreshBatchValidationReadiness() {
  const selectedPaths = getSelectedBatchFolderPaths();
  const validatedPathSet = new Set(generationState.validatedBatchFolders);
  generationState.batchValidationReady = selectedPaths.length > 0
    && selectedPaths.every((folderPath) => validatedPathSet.has(folderPath));
  generationState.validatedBatchSelectionSignature = generationState.batchValidationReady
    ? getBatchSelectionSignature(selectedPaths)
    : "";
}

// After the picks change, readiness and the check card follow the new picks.
function applyBatchSelectionChange() {
  refreshBatchValidationReadiness();
  if (generationState.batchValidationResults.length > 0) {
    renderBatchCheckSummary();
  }
}

function countFailedSelectedBatchFolders() {
  const selectedPathSet = new Set(getSelectedBatchFolderPaths());
  return generationState.batchValidationResults
    .filter((result) => !result?.valid && selectedPathSet.has(result?.folderPath))
    .length;
}

function hasValidatedBatchSelection() {
  if (generationState.mode !== "batch") {
    return true;
  }

  const selectedPaths = getSelectedBatchFolderPaths();
  if (selectedPaths.length === 0) {
    return false;
  }

  const validatedPathSet = new Set(generationState.validatedBatchFolders);
  return generationState.batchValidationReady
    && generationState.validatedBatchSelectionSignature === getBatchSelectionSignature(selectedPaths)
    && selectedPaths.every((folderPath) => validatedPathSet.has(folderPath));
}


function setAvailableSubfolders(subfolders) {
  // Where listing images go is no bundle, as "Saves to" isn't.
  const listingPath = listingFolderEl?.value.trim();
  generationState.availableSubfolders = Array.isArray(subfolders)
    ? subfolders.map(normalizeSubfolderOption).filter((subfolder) => subfolder && subfolder.fullPath !== listingPath)
    : [];
  setSelectedBatchFolders(generationState.selectedBatchFolders);
}

function setScannedRootFolder(folderPath) {
  generationState.scannedRootFolder = typeof folderPath === "string" ? folderPath.trim() : "";
}

function setOutputDerivationSourceFolder(folderPath) {
  generationState.outputDerivationSourceFolder = typeof folderPath === "string" ? folderPath.trim() : "";
}

function readSingleFolderPayload() {
  return {
    folder_path: readWorkingFolderPath(),
    output_path: readListingOutputPath(),
    ...readCommonGenerationSettings(),
  };
}

function readBatchFolderPayload() {
  const selectedSubfolderPaths = getSelectedBatchFolderPaths();

  return {
    parent_folder_path: inputFolderEl.value.trim(),
    created_output_root_path: readListingOutputPath(),
    selected_subfolders: selectedSubfolderPaths,
    ...readCommonGenerationSettings(),
  };
}

function readSelectedCoverCollageTemplate() {
  return coverCollageTemplateEl?.value || "randomized-grid";
}

function readSelectedCoverCollageTemplateLabel() {
  return coverCollageTemplateEl?.selectedOptions?.[0]?.textContent?.trim() || "selected template";
}

function readSelectedCoverCollageImages() {
  const rawValue = coverCollageIncludeListEl?.value || "";
  const normalizedItems = rawValue
    .split(/[\n,]+/u)
    .map((value) => value.trim())
    .filter(Boolean);

  return normalizedItems.length > 0
    ? [...new Set(normalizedItems)]
    : null;
}

function readCoverCollagePayload(folderPath = readWorkingFolderPath(), outputPath = readListingOutputPath()) {
  const commonSettings = readCommonGenerationSettings();
  return {
    folder_path: folderPath,
    output_path: outputPath,
    page_width: commonSettings.page_width,
    page_height: commonSettings.page_height,
    format: commonSettings.format,
    collage_template: readSelectedCoverCollageTemplate(),
    selected_cover_images: readSelectedCoverCollageImages(),
    cover_title: readCoverTitle(),
    // The previewed cover's, so Make cover saves exactly what was shown.
    seed: coverState.seed,
    ...readOutputQualitySettings(),
  };
}

function buildBatchCoverCollagePayload() {
  const commonSettings = readCommonGenerationSettings();
  return {
    parent_folder_path: inputFolderEl.value.trim(),
    created_output_root_path: readListingOutputPath(),
    selected_subfolders: getSelectedBatchFolderPaths(),
    page_width: commonSettings.page_width,
    page_height: commonSettings.page_height,
    format: commonSettings.format,
    collage_template: readSelectedCoverCollageTemplate(),
    cover_title: readCoverTitle(),
    ...readOutputQualitySettings(),
  };
}

// Scale 1 keeps the size: only the format changes.
function readUpscaleScale() {
  const scale = Number(upscaleScaleEl?.value);
  return Number.isFinite(scale) && scale >= 1 ? scale : 2;
}

function readUpscaleSaveAs() {
  return ["both", "png", "jpg"].includes(upscaleSaveAsEl?.value) ? upscaleSaveAsEl.value : "both";
}

const SAVE_AS_NAMES = { both: "PNG and JPG", png: "PNG", jpg: "JPG" };

// The DPI written into each file, or null to keep each file's own.
function readUpscaleDpi() {
  const typed = upscaleDpiEl?.value.trim() ?? "";
  return typed === "" ? null : Number(typed);
}

function readUpscalePayload() {
  return {
    folder_path: readWorkingFolderPath(),
    output_path: outputFolderEl.value.trim(),
    scale: readUpscaleScale(),
    save_as: readUpscaleSaveAs(),
    dpi: readUpscaleDpi(),
  };
}

function buildBatchUpscalePayload() {
  return {
    parent_folder_path: inputFolderEl.value.trim(),
    created_output_root_path: outputFolderEl.value.trim(),
    selected_subfolders: getSelectedBatchFolderPaths(),
    scale: readUpscaleScale(),
    save_as: readUpscaleSaveAs(),
    dpi: readUpscaleDpi(),
  };
}


// Print sheets: a PDF per paper, every image at its real size.
const PAPER_NAMES = { letter: "US Letter", a4: "A4" };
// What Etsy takes for one file of a digital download.
const ETSY_MAX_FILE_BYTES = 20 * 1000 * 1000;
const PRINT_SPACING_DEFAULTS = { in: { margin: 0.25, gap: 0.125 }, mm: { margin: 6, gap: 3 } };

function readPrintPapers() {
  return [...printPaperEls].filter((el) => el.checked).map((el) => el.value);
}

// The DPI every image prints at, or null to use each file's own.
function readPrintDpi() {
  const typed = printDpiEl?.value.trim() ?? "";
  return typed === "" ? null : Number(typed);
}

// Empty sends null, for the server's default in the unit chosen.
function readPrintLength(field) {
  const typed = field?.value.trim() ?? "";
  return typed === "" ? null : Number(typed);
}

function readPrintSheetsOptions() {
  return {
    papers: readPrintPapers(),
    dpi: readPrintDpi(),
    unit: printUnitEl?.value === "mm" ? "mm" : "in",
    margin: readPrintLength(printMarginEl),
    gap: readPrintLength(printGapEl),
    cut_lines: Boolean(printCutLinesEl?.checked),
    print_note: Boolean(printNoteEl?.checked),
    ...readBackgroundCleanSettings(),
  };
}

function readPrintSheetsPayload() {
  return {
    folder_path: readWorkingFolderPath(),
    output_path: readListingOutputPath(),
    ...readPrintSheetsOptions(),
  };
}

function buildBatchPrintSheetsPayload() {
  return {
    parent_folder_path: inputFolderEl.value.trim(),
    created_output_root_path: readListingOutputPath(),
    selected_subfolders: getSelectedBatchFolderPaths(),
    ...readPrintSheetsOptions(),
  };
}

function validatePrintSettings() {
  if (readPrintPapers().length === 0) {
    reportSettingsProblem("Choose US Letter, A4 or both.", printPaperEls[0]);
    return false;
  }

  const dpi = readPrintDpi();
  if (dpi !== null && (!Number.isInteger(dpi) || dpi <= 0 || dpi > 1200)) {
    reportSettingsProblem("DPI must be a whole number from 1 to 1200, or empty to use each file's own.", printDpiEl);
    return false;
  }

  for (const [field, name] of [[printMarginEl, "Margin"], [printGapEl, "Gap"]]) {
    const length = readPrintLength(field);
    if (length !== null && !(length >= 0 && length <= 100)) {
      reportSettingsProblem(`${name} must be a number from 0 to 100, or empty for the usual.`, field);
      return false;
    }
  }

  return validateOutputQualitySettings();
}

// Margin and gap follow the unit: a default becomes the other unit's default,
// anything else is converted.
function convertPrintSpacing(fromUnit, toUnit) {
  if (fromUnit === toUnit) {
    return;
  }
  for (const [field, key] of [[printMarginEl, "margin"], [printGapEl, "gap"]]) {
    const value = readPrintLength(field);
    if (value === null || !Number.isFinite(value)) {
      continue;
    }
    if (value === PRINT_SPACING_DEFAULTS[fromUnit][key]) {
      field.value = String(PRINT_SPACING_DEFAULTS[toUnit][key]);
    } else {
      const converted = toUnit === "mm" ? value * 25.4 : value / 25.4;
      field.value = String(Number(converted.toFixed(toUnit === "mm" ? 1 : 3)));
    }
  }
}

function splitFolderPath(folderPath) {
  if (typeof folderPath !== "string") {
    return null;
  }

  const trimmedPath = folderPath.trim();
  if (!trimmedPath) {
    return null;
  }

  const normalizedPath = trimmedPath.replace(/[\\/]+$/, "");
  if (!normalizedPath) {
    return null;
  }

  const lastSeparatorIndex = Math.max(normalizedPath.lastIndexOf("/"), normalizedPath.lastIndexOf("\\"));
  const baseName = normalizedPath.slice(lastSeparatorIndex + 1);

  if (!baseName || baseName === "." || baseName === "..") {
    return null;
  }

  const parentDirectory = lastSeparatorIndex >= 0 ? normalizedPath.slice(0, lastSeparatorIndex) : "";
  return { parentDirectory, baseName };
}

function buildDerivedOutputPath(folderPath) {
  const pathParts = splitFolderPath(folderPath);
  if (!pathParts) {
    return "";
  }

  const { parentDirectory, baseName } = pathParts;
  const includeBaseName = generationState.mode !== "batch";
  const derivedFolderName = includeBaseName ? `---Created---/${baseName}` : "---Created---";

  if (!parentDirectory) {
    return derivedFolderName;
  }

  const separator = parentDirectory.includes("\\") && !parentDirectory.includes("/") ? "\\" : "/";
  return `${parentDirectory}${separator}${derivedFolderName.replaceAll("/", separator)}`;
}

// The folder "Saves to" is worked out from.
function readOutputSourceFolder() {
  return generationState.outputDerivationSourceFolder || (
    generationState.mode === "single"
      ? generationState.scannedRootFolder || readMainInputFolderPath()
      : readMainInputFolderPath()
  );
}

function syncDerivedOutputPath() {
  const sourceFolderPath = readOutputSourceFolder();
  outputFolderEl.value = rememberedOutputFor(sourceFolderPath) || buildDerivedOutputPath(sourceFolderPath);
  updateOpenOutputButton();
  syncListingOutputPath();
}

// "Saves to" is a ---Created--- folder beside the folder scanned, unless
// another is chosen. That choice is remembered for the folder scanned, in its
// mode, so a seller who saves from ---Upscale--- into -Done- every week picks
// -Done- once. Browser storage is a convenience: without it, the choice holds
// until the page is reloaded.
const SAVES_TO_STORAGE_KEY = "pasteup:saves-to";

function readRememberedOutputs() {
  try {
    const remembered = JSON.parse(localStorage.getItem(SAVES_TO_STORAGE_KEY) || "{}");
    return remembered && typeof remembered === "object" ? remembered : {};
  } catch {
    return {};
  }
}

function rememberedOutputFor(sourceFolderPath) {
  const remembered = readRememberedOutputs()[`${generationState.mode}:${sourceFolderPath}`];
  return sourceFolderPath && typeof remembered === "string" ? remembered : "";
}

function rememberOutputFor(sourceFolderPath, outputPath) {
  if (!sourceFolderPath) {
    return;
  }

  const remembered = readRememberedOutputs();
  const key = `${generationState.mode}:${sourceFolderPath}`;
  if (outputPath && outputPath !== buildDerivedOutputPath(sourceFolderPath)) {
    remembered[key] = outputPath;
  } else {
    delete remembered[key];
  }
  try {
    localStorage.setItem(SAVES_TO_STORAGE_KEY, JSON.stringify(remembered));
  } catch {
    // Storage turned off.
  }
}

// Listing images (sheets, covers, print sheets) can go elsewhere than the
// resized images: a seller upscales into -Done- and lists from ---Ready---.
// Empty, they go in "Saves to" with everything else. Remembered as "Saves to"
// is, for the folder scanned in its mode.
const LISTING_TO_STORAGE_KEY = "pasteup:listing-to";

function readListingOutputPath() {
  return listingFolderEl?.value.trim() || outputFolderEl.value.trim();
}

function syncListingOutputPath() {
  if (!listingFolderEl) {
    return;
  }
  const key = `${generationState.mode}:${readOutputSourceFolder()}`;
  const remembered = readStoredMap(LISTING_TO_STORAGE_KEY)[key];
  listingFolderEl.value = readOutputSourceFolder() && typeof remembered === "string" ? remembered : "";
}

async function applyChosenListingFolder() {
  const sourceFolderPath = readOutputSourceFolder();
  if (sourceFolderPath) {
    const remembered = readStoredMap(LISTING_TO_STORAGE_KEY);
    const key = `${generationState.mode}:${sourceFolderPath}`;
    const listingPath = listingFolderEl.value.trim();
    if (listingPath) {
      remembered[key] = listingPath;
    } else {
      delete remembered[key];
    }
    try {
      localStorage.setItem(LISTING_TO_STORAGE_KEY, JSON.stringify(remembered));
    } catch {
      // Storage turned off.
    }
  }

  // A folder of bundles lists the folders inside it apart from where results
  // go, so a list that offers this one as a bundle is made again without it.
  const listingPath = listingFolderEl.value.trim();
  if (
    generationState.mode === "batch"
    && generationState.batchParentScanComplete
    && generationState.availableSubfolders.some((subfolder) => subfolder.fullPath === listingPath)
  ) {
    await runExclusive(scanFolderAndCheckBundles);
  }
}

function readStoredMap(storageKey) {
  try {
    const stored = JSON.parse(localStorage.getItem(storageKey) || "{}");
    return stored && typeof stored === "object" ? stored : {};
  } catch {
    return {};
  }
}

// A folder typed or picked in "Saves to" is remembered; emptied, the field
// goes back to the ---Created--- folder. A folder of bundles lists the folders
// inside it apart from the one results go to, such as a -Done- folder inside
// it, so a list made for another "Saves to" is made again.
async function applyChosenOutputFolder() {
  const sourceFolderPath = readOutputSourceFolder();
  if (!outputFolderEl.value.trim()) {
    outputFolderEl.value = buildDerivedOutputPath(sourceFolderPath);
  }
  updateOpenOutputButton();
  rememberOutputFor(sourceFolderPath, outputFolderEl.value.trim());

  if (
    generationState.mode === "batch"
    && generationState.batchParentScanComplete
    && outputFolderEl.value.trim() !== generationState.outputFolderAtScan
  ) {
    await runExclusive(scanFolderAndCheckBundles);
  }
}

function resetCoverCollageIncludeList() {
  if (coverCollageIncludeListEl) {
    coverCollageIncludeListEl.value = "";
  }
}

function getSelectedGenerationModeConfig() {
  return GENERATION_MODES[generationState.mode] || GENERATION_MODES.single;
}

function getSelectedBatchFolderPaths() {
  return normalizeSelectedBatchFolders(generationState.selectedBatchFolders);
}

function getBatchGenerationSelectionDetails() {
  const availableCount = generationState.availableSubfolders.length;
  const selectedBatchFolders = getSelectedBatchFolderPaths();
  const selectedCount = selectedBatchFolders.length;
  const isAllSelected = availableCount > 0 && selectedCount === availableCount;

  return {
    availableCount,
    selectedCount,
    isAllSelected,
    selectedBatchFolders,
  };
}

function recomputeStepFiveState() {
  syncBatchWorkingFolderSelection();
  updateBatchSelectionSummary();
  updateOutputActionState();
}

function getBatchSelectionValidationMessage() {
  if (generationState.mode !== "batch") {
    return "";
  }

  const { availableCount, selectedCount, isAllSelected, selectedBatchFolders } = getBatchGenerationSelectionDetails();
  if (!generationState.batchParentScanComplete) {
    return "Scan the folder of bundles to list them.";
  }

  if (availableCount === 0) {
    return "No bundle folders were found inside it.";
  }

  if (selectedCount === 0) {
    return `Pick at least one of the ${pluralize(availableCount, "bundle")}.`;
  }

  if (!hasValidatedBatchSelection()) {
    const failedCount = countFailedSelectedBatchFolders();
    if (failedCount > 0) {
      return failedCount === 1
        ? "1 picked bundle needs attention. Untick it, or fix it and check again."
        : `${failedCount} picked bundles need attention. Untick them, or fix them and check again.`;
    }

    return `${pluralize(selectedCount, "bundle")} picked. Check ${selectedCount === 1 ? "it" : "them"} before making images.`;
  }

  const validatedSelectedCount = selectedCount;

  if (isAllSelected && availableCount > 1) {
    return `All ${availableCount} bundles are checked and ready.`;
  }

  return `${pluralize(validatedSelectedCount, "bundle")} checked and ready.`;
}

function updateBatchSelectionStatus() {
  if (!batchSelectionStatusEl) {
    return;
  }

  const message = getBatchSelectionValidationMessage();
  batchSelectionStatusEl.textContent = message || "";
  batchSelectionStatusEl.classList.toggle("status-error", generationState.mode === "batch" && generationState.batchParentScanComplete && getBatchGenerationSelectionDetails().selectedCount === 0);
}

function isSingleGenerationReady() {
  return generationState.singleFolderReady;
}

function isBatchGenerationReady() {
  if (generationState.mode !== "batch") {
    return isSingleGenerationReady();
  }

  if (!generationState.batchParentScanComplete || !hasSelectedBatchFolders() || !generationState.batchValidationReady) {
    return false;
  }

  return hasValidatedBatchSelection();
}

function syncBatchWorkingFolderSelection() {
  if (generationState.mode !== "batch") {
    return;
  }

  const { selectedBatchFolders: selectedBatchPaths } = getBatchGenerationSelectionDetails();
  generationState.selectedWorkingFolder = selectedBatchPaths.length === 1 ? selectedBatchPaths[0] : "";
}

function isCoverCollageReady() {
  if (generationState.mode !== "batch") {
    return generationState.singleFolderReady;
  }

  if (!generationState.batchParentScanComplete || !generationState.batchValidationReady || !hasValidatedBatchSelection()) {
    return false;
  }

  const { selectedCount } = getBatchGenerationSelectionDetails();

  return selectedCount > 0;
}

function getGenerationButtonLabel() {
  const previewVideoEnabled = Boolean(createPreviewVideoEl?.checked);

  if (generationState.mode !== "batch") {
    return previewVideoEnabled ? "Make sheets + video" : getSelectedGenerationModeConfig().buttonText;
  }

  const { selectedCount } = getBatchGenerationSelectionDetails();

  if (selectedCount === 0) {
    return previewVideoEnabled ? "Make sheets + videos" : "Make preview sheets";
  }

  return previewVideoEnabled
    ? `Make sheets + videos for ${pluralize(selectedCount, "bundle")}`
    : `Make sheets for ${pluralize(selectedCount, "bundle")}`;
}

function updatePreviewVideoControls() {
  const previewVideoEnabled = Boolean(createPreviewVideoEl?.checked);

  if (videoSettingsEl) {
    videoSettingsEl.hidden = !previewVideoEnabled;
  }

  if (videoDurationSecondsEl) {
    videoDurationSecondsEl.disabled = !previewVideoEnabled;
  }

  if (videoTransitionEl) {
    videoTransitionEl.disabled = !previewVideoEnabled;
  }

  if (createPreviewVideoHelpEl) {
    createPreviewVideoHelpEl.textContent = previewVideoEnabled
      ? "Made with the sheets. Etsy takes videos of 5 to 15 seconds."
      : "An MP4 slideshow of the sheets, made at the same time.";
  }
}

// Tolerance and edge softening only mean something once cleaning is on.
function updateBackgroundCleanControls() {
  if (backgroundCleanSettingsEl) {
    backgroundCleanSettingsEl.hidden = (backgroundCleanModeEl?.value || "off") === "off";
  }
}

function getCoverCollageButtonLabel() {
  if (generationState.mode !== "batch") {
    return "Make cover";
  }

  const { selectedCount } = getBatchGenerationSelectionDetails();

  if (selectedCount === 0) {
    return "Make covers";
  }

  return selectedCount === 1 ? "Make cover for 1 bundle" : `Make covers for ${selectedCount} bundles`;
}

function getUpscaleButtonLabel() {
  const { selectedCount } = getBatchGenerationSelectionDetails();
  const bundles = generationState.mode === "batch" && selectedCount > 0 ? pluralize(selectedCount, "bundle") : "";
  if (readUpscaleScale() === 1) {
    const formats = SAVE_AS_NAMES[readUpscaleSaveAs()];
    return bundles ? `Save ${bundles} as ${formats}` : `Save as ${formats}`;
  }
  return bundles ? `Upscale ${bundles}` : "Upscale images";
}

function getPrintButtonLabel() {
  const { selectedCount } = getBatchGenerationSelectionDetails();
  if (generationState.mode === "batch" && selectedCount > 0) {
    return `Make PDFs for ${pluralize(selectedCount, "bundle")}`;
  }
  return "Make print PDFs";
}

function getGenerationStatusMessage() {
  if (generationState.mode !== "batch") {
    return getSelectedGenerationModeConfig().statusMessage;
  }

  const { availableCount, selectedCount } = getBatchGenerationSelectionDetails();
  if (availableCount === 0 || selectedCount === 0) {
    return getSelectedGenerationModeConfig().statusMessage;
  }

  return `Making preview sheets for ${pluralize(selectedCount, "bundle")}…`;
}

function getOutputActionsHint() {
  if (generationState.mode !== "batch") {
    if (!generationState.singleFolderReady) {
      return "Scan a folder first. These unlock once it has images.";
    }
    return getSelectedGenerationModeConfig().outputHintReady;
  }

  const { availableCount, selectedCount, isAllSelected } = getBatchGenerationSelectionDetails();
  if (!generationState.batchParentScanComplete) {
    return "Scan the folder of bundles first.";
  }

  if (availableCount === 0) {
    return "No bundle folders were found to make images for.";
  }

  if (selectedCount === 0) {
    return "Pick bundles in step 1, then check them.";
  }

  if (!hasValidatedBatchSelection()) {
    return countFailedSelectedBatchFolders() > 0
      ? "Some picked bundles need attention. See step 1."
      : `Check the ${pluralize(selectedCount, "picked bundle")} in step 1 first.`;
  }

  if (isAllSelected && availableCount > 1) {
    return `Ready! Make images for all ${availableCount} bundles.`;
  }

  return `Ready! Make images for ${pluralize(selectedCount, "bundle")}.`;
}

function updateOutputActionState() {
  const isBatchMode = generationState.mode === "batch";
  const generationReady = isBatchMode ? isBatchGenerationReady() : isSingleGenerationReady();
  const batchCoverCollageReady = generationState.batchParentScanComplete
    && hasSelectedBatchFolders()
    && hasValidatedBatchSelection();
  const coverCollageReady = isBatchMode ? batchCoverCollageReady : isCoverCollageReady();
  const outputActionsEnabled = isBatchMode
    ? generationReady || coverCollageReady
    : generationState.singleFolderReady;

  // Ready on the same terms as a cover: it too takes every image as it is.
  // Offered in step 1, once the folder checks out, so making bigger images or
  // another format doesn't wait on the page set-up.
  const upscaleReady = coverCollageReady;
  if (quickJobsSectionEl) {
    quickJobsSectionEl.hidden = !upscaleReady;
    quickJobsSectionEl.classList.toggle("hidden", !upscaleReady);
  }

  generateButton.textContent = getGenerationButtonLabel();
  coverCollageButton.textContent = getCoverCollageButtonLabel();
  upscaleButton.textContent = getUpscaleButtonLabel();
  if (printButton) {
    printButton.textContent = getPrintButtonLabel();
  }
  generateButton.disabled = !generationReady || generationState.busy;
  coverCollageButton.disabled = !coverCollageReady || generationState.busy;
  if (coverShuffleButton) {
    coverShuffleButton.disabled = !canPreviewCover() || generationState.busy;
  }
  if (coverPreviewEl && !canPreviewCover()) {
    coverPreviewEl.hidden = true;
  }
  upscaleButton.disabled = !upscaleReady || generationState.busy;
  // Like a cover, print sheets take every image as it is.
  const printReady = coverCollageReady;
  if (printButton) {
    printButton.disabled = !printReady || generationState.busy;
    printButton.classList.toggle("primary-button", printReady);
    printButton.classList.toggle("secondary-button", !printReady);
  }
  [scanButton, batchScanButton, browseFolderButton, browseOutputButton, browseListingButton].forEach((button) => {
    if (button) {
      button.disabled = generationState.busy;
    }
  });
  generateButton.classList.toggle("primary-button", generationReady);
  generateButton.classList.toggle("secondary-button", !generationReady);
  coverCollageButton.classList.toggle("primary-button", coverCollageReady);
  coverCollageButton.classList.toggle("secondary-button", !coverCollageReady);
  upscaleButton.classList.toggle("primary-button", upscaleReady);
  upscaleButton.classList.toggle("secondary-button", !upscaleReady);
  outputActionsSectionEl.classList.toggle("workflow-step--disabled", !outputActionsEnabled);
  outputActionsHintEl.textContent = getOutputActionsHint();
  updateBatchSelectionStatus();
}

function updateBatchSelectionSummary() {
  if (!batchSelectionSummaryEl) {
    return;
  }

  const { selectedCount } = getBatchGenerationSelectionDetails();
  const availableCount = generationState.availableSubfolders.length;
  const selectedLabels = generationState.availableSubfolders
    .filter(({ fullPath }) => generationState.selectedBatchFolders.includes(fullPath))
    .map(({ displayName }) => displayName);

  if (!generationState.batchParentScanComplete) {
    batchSelectionSummaryEl.textContent = "Scan the folder of bundles to list them.";
    updateBatchSelectionStatus();
    return;
  }

  if (availableCount === 0) {
    batchSelectionSummaryEl.textContent = "No bundle folders found yet.";
    updateBatchSelectionStatus();
    return;
  }

  if (selectedCount === 0) {
    batchSelectionSummaryEl.textContent = `0 of ${pluralize(availableCount, "bundle")} picked.`;
    updateBatchSelectionStatus();
    return;
  }

  const summarySuffix = selectedLabels.length > 0
    ? `: ${selectedLabels.join(", ")}`
    : "";
  batchSelectionSummaryEl.textContent = `${selectedCount} of ${pluralize(availableCount, "bundle")} picked${summarySuffix}.`;
  updateBatchSelectionStatus();
}

function renderBatchSubfolderChecklist() {
  if (!batchSubfolderChecklistEl) {
    return;
  }

  batchSubfolderChecklistEl.innerHTML = "";

  if (generationState.availableSubfolders.length === 0) {
    const emptyState = document.createElement("p");
    emptyState.className = "muted-text";
    emptyState.textContent = "Scan a folder of bundles to list them here.";
    batchSubfolderChecklistEl.append(emptyState);
    return;
  }

  const selectedPaths = new Set(generationState.selectedBatchFolders);
  generationState.availableSubfolders.forEach(({ displayName, fullPath }) => {
    const label = document.createElement("label");
    label.className = "subfolder-checklist__item";

    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.value = fullPath;
    checkbox.checked = selectedPaths.has(fullPath);
    checkbox.addEventListener("change", () => {
      const nextSelection = generationState.availableSubfolders
        .filter(({ fullPath: availablePath }) => {
          if (availablePath === fullPath) {
            return checkbox.checked;
          }

          return batchSubfolderChecklistEl.querySelector(`input[value="${CSS.escape(availablePath)}"]`)?.checked;
        })
        .map(({ fullPath: availablePath }) => availablePath);
      setSelectedBatchFolders(nextSelection);
      applyBatchSelectionChange();
      renderBatchSubfolderChecklist();
      recomputeStepFiveState();
    });

    const textNode = document.createElement("span");
    textNode.textContent = displayName;

    label.append(checkbox, textNode);
    batchSubfolderChecklistEl.append(label);
  });
}

function syncBatchSelectionUI() {
  renderBatchSubfolderChecklist();
  recomputeStepFiveState();
}

function updateSubfolderControlVisibility() {
  const isBatchMode = generationState.mode === "batch";
  subfolderSingleControlsEl?.classList.toggle("hidden", isBatchMode);
  subfolderSingleControlsEl?.toggleAttribute("hidden", isBatchMode);
  subfolderBatchControlsEl?.classList.toggle("hidden", !isBatchMode);
  subfolderBatchControlsEl?.toggleAttribute("hidden", !isBatchMode);
}

function applyGenerationMode() {
  const config = getSelectedGenerationModeConfig();

  inputFolderLabelEl.textContent = config.inputLabel;
  outputFolderLabelEl.textContent = config.outputLabel;
  modeHelpEl.textContent = config.helpText;
  modeStepCopyEl.textContent = config.modeStepCopy;
  folderStepCopyEl.textContent = config.folderStepCopy;
  outputStepCopyEl.textContent = config.outputStepCopy;
  updateCoverTitleControls();
  generateButton.textContent = getGenerationButtonLabel();
  updateSubfolderControlVisibility();
  updatePreviewVideoControls();
  recomputeStepFiveState();
}

function setTheme(theme, { remember = true } = {}) {
  const resolvedTheme = theme === "dark" ? "dark" : "light";
  document.documentElement.dataset.theme = resolvedTheme;
  if (remember) {
    try {
      localStorage.setItem(THEME_STORAGE_KEY, resolvedTheme);
    } catch {
      // Storage can be off (private windows); the choice then lasts this visit.
    }
  }

  const nextThemeName = resolvedTheme === "dark" ? "Paper" : "Chalkboard";
  if (themeToggleLabelEl) {
    themeToggleLabelEl.textContent = nextThemeName;
  }
  themeToggleButton?.setAttribute("aria-label", `Switch to the ${nextThemeName.toLowerCase()} theme`);
}

function restoreTheme() {
  // The script in <head> already applied the saved or the system theme; only
  // sync the button, and do not save, so an unchosen theme keeps following the system.
  setTheme(document.documentElement.dataset.theme, { remember: false });
}

function resetScanReadyState() {
  generationState.singleFolderReady = false;
  if (generationState.mode === "batch") {
    resetBatchValidationState();
  }
  recomputeStepFiveState();
}

function resetSingleFolderSelectionState() {
  setScannedRootFolder("");
  setOutputDerivationSourceFolder("");
  clearSelectedWorkingFolder();
  setAvailableSubfolders([]);
  setSelectedBatchFolders([]);
  resetBatchValidationState();
  hideSubfolderPicker();
}

function setScanReadyState(isReady) {
  generationState.singleFolderReady = Boolean(isReady);
  if (generationState.mode === "batch") {
    setBatchParentScanComplete(true);
  }
  recomputeStepFiveState();
}

function hideSubfolderPicker({ preserveOptions = false } = {}) {
  subfolderSectionEl.hidden = true;
  subfolderSectionEl.classList.add("hidden");

  if (!preserveOptions) {
    subfolderPickerEl.innerHTML = "";
    batchSubfolderChecklistEl.innerHTML = "";
  }

  updateBatchSelectionSummary();
}

function normalizeSubfolderOption(subfolder) {
  if (subfolder && typeof subfolder === "object") {
    const fullPath = typeof subfolder.full_path === "string" ? subfolder.full_path : "";
    const displayName = typeof subfolder.display_name === "string" && subfolder.display_name.trim()
      ? subfolder.display_name.trim()
      : fullPath;

    if (fullPath) {
      return { displayName, fullPath };
    }
  }

  if (typeof subfolder === "string" && subfolder) {
    return { displayName: subfolder, fullPath: subfolder };
  }

  return null;
}

function showSubfolderPicker(availableSubfolders = generationState.availableSubfolders, selectedSubfolder = "") {
  const normalizedSubfolders = Array.isArray(availableSubfolders)
    ? availableSubfolders.map(normalizeSubfolderOption).filter(Boolean)
    : [];
  const preferredSelection = typeof selectedSubfolder === "string" ? selectedSubfolder : "";
  const preservedBatchSelection = normalizeSelectedBatchFolders(
    generationState.selectedBatchFolders,
    normalizedSubfolders,
  );

  generationState.availableSubfolders = normalizedSubfolders;
  generationState.selectedBatchFolders = preservedBatchSelection;
  subfolderPickerEl.innerHTML = "";
  batchSubfolderChecklistEl.innerHTML = "";

  normalizedSubfolders.forEach(({ displayName, fullPath }) => {
    const singleOption = document.createElement("option");
    singleOption.value = fullPath;
    singleOption.textContent = displayName;
    singleOption.selected = preferredSelection ? fullPath === preferredSelection : false;
    subfolderPickerEl.append(singleOption);

  });

  if (preferredSelection && normalizedSubfolders.some(({ fullPath }) => fullPath === preferredSelection)) {
    subfolderPickerEl.value = preferredSelection;
  }

  if (!preferredSelection && normalizedSubfolders.length > 0) {
    subfolderPickerEl.value = normalizedSubfolders[0].fullPath;
  }

  syncBatchSelectionUI();
  updateSubfolderControlVisibility();
  subfolderSectionEl.hidden = false;
  subfolderSectionEl.classList.remove("hidden");
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function pluralize(count, noun) {
  return `${count} ${noun}${count === 1 ? "" : "s"}`;
}

// Long lists (every file of a big bundle) end in "and N more" rather than
// stretching the card far past the screen.
function renderListSection(title, items, emptyMessage = "", { limit = 8 } = {}) {
  if (!Array.isArray(items) || items.length === 0) {
    return emptyMessage
      ? `<section class="result-section"><h3>${escapeHtml(title)}</h3><p class="result-empty">${escapeHtml(emptyMessage)}</p></section>`
      : "";
  }

  const shownItems = items.slice(0, limit);
  const hiddenCount = items.length - shownItems.length;
  const listItems = shownItems
    .map((item) => `<li class="result-list__item"><span>${escapeHtml(item)}</span></li>`)
    .join("")
    + (hiddenCount > 0 ? `<li class="result-list__more">and ${hiddenCount} more</li>` : "");

  return `
    <section class="result-section">
      <h3>${escapeHtml(title)}</h3>
      <ul class="result-list">${listItems}</ul>
    </section>
  `;
}

// A folder's path also gets an Open button, where Pasteup can open folders.
function renderPathSection(title, pathValue, copyLabel, { folder = false } = {}) {
  if (!pathValue) {
    return "";
  }

  const openLabel = folder ? openOutputButton?.dataset.openLabel : "";
  const openButton = openLabel
    ? `<button class="copy-button open-folder-button" type="button" data-open-folder="${escapeHtml(pathValue)}" aria-label="${escapeHtml(`${openLabel}: ${title}`)}">Open</button>`
    : "";
  return `
    <section class="result-section">
      <h3>${escapeHtml(title)}</h3>
      <div class="result-path">
        <code>${escapeHtml(pathValue)}</code>
        <button class="copy-button" type="button" data-copy="${escapeHtml(pathValue)}" aria-label="${escapeHtml(copyLabel)}">Copy</button>
        ${openButton}
      </div>
      <p class="result-path__note" role="status"></p>
    </section>
  `;
}

function renderSummaryRows(rows) {
  const populatedRows = rows.filter((row) => row.value !== null && row.value !== undefined && row.value !== "");

  if (populatedRows.length === 0) {
    return "";
  }

  return `
    <dl class="result-summary-grid">
      ${populatedRows
        .map(
          (row) => `
            <div class="result-summary-row">
              <dt>${escapeHtml(row.label)}</dt>
              <dd>${escapeHtml(row.value)}</dd>
            </div>
          `,
        )
        .join("")}
    </dl>
  `;
}

function renderResultCard(container, {
  tone = "neutral",
  badgeLabel = "Status",
  message = "",
  notes = [],
  summaryRows = [],
  sections = [],
} = {}) {
  const noteItems = notes
    .filter(Boolean)
    .map((note) => `<li>${escapeHtml(note)}</li>`)
    .join("");

  container.innerHTML = `
    <div class="result-card__header">
      <span class="result-badge result-badge--${escapeHtml(tone)}">${escapeHtml(badgeLabel)}</span>
      <p class="result-message">${escapeHtml(message)}</p>
    </div>
    ${noteItems ? `<ul class="result-notes">${noteItems}</ul>` : ""}
    ${renderSummaryRows(summaryRows)}
    <div class="result-sections">${sections.filter(Boolean).join("")}</div>
  `;
}

function describeFoundImages(imageCount, fullSheets) {
  if (readSheetLayout() === "showcase") {
    const sheets = planShowcaseSheets(imageCount);
    const sizes = sheets.length > 1 && sheets[0] !== sheets.at(-1)
      ? `, of ${sheets[0]} and ${sheets.at(-1)}`
      : sheets.length > 1 ? ` of ${sheets[0]}` : "";
    return `Found ${pluralize(imageCount, "image")}: ${pluralize(sheets.length, "showcase sheet")}${sizes}.`;
  }

  if (fullSheets === 0) {
    return `Found ${pluralize(imageCount, "image")}: not enough to fill a sheet of ${IMAGES_PER_SHEET}.`;
  }

  const leftOver = imageCount - fullSheets * IMAGES_PER_SHEET;
  return `Found ${pluralize(imageCount, "image")}: enough for ${pluralize(fullSheets, "full sheet")}${leftOver > 0 ? `, with ${leftOver} left over` : ""}.`;
}

// Said before anything is made, because by default left-over images are skipped.
function describeLeftOverTip(imageCount, fullSheets) {
  if (readSheetLayout() === "showcase" || imageCount - fullSheets * IMAGES_PER_SHEET <= 0) {
    return "";
  }

  return fullSheets === 0
    ? `Tick ${PART_FILLED_OPTION} in step 3 to make a sheet anyway.`
    : `Left-over images are skipped unless you tick ${PART_FILLED_OPTION} in step 3.`;
}

function renderScanSummary(result) {
  const imageCount = result.image_count ?? 0;
  const fullSheets = result.estimated_pages ?? 0;
  const availableSubfolders = Array.isArray(result.available_subfolders)
    ? result.available_subfolders.map(normalizeSubfolderOption).filter(Boolean)
    : [];
  const folderNames = availableSubfolders.map(({ displayName }) => displayName);
  const sampleFiles = Array.isArray(result.sample_files) ? result.sample_files : [];
  const isBatchMode = generationState.mode === "batch";

  // A folder of bundles has no images of its own: finding bundles inside is
  // the good outcome there, not a problem.
  if (isBatchMode && availableSubfolders.length > 0) {
    renderResultCard(scanResultEl, {
      tone: "success",
      badgeLabel: "Bundles found",
      message: `Found ${pluralize(availableSubfolders.length, "bundle folder")}.`,
      sections: [renderListSection("Bundles", folderNames)],
    });
    return;
  }

  // Each mode pointed at the other mode's kind of folder: say which mode fits.
  if (!isBatchMode && !result.valid && availableSubfolders.length > 0) {
    renderResultCard(scanResultEl, {
      tone: "warning",
      badgeLabel: "Pick a folder",
      message: `No images here, but there ${availableSubfolders.length === 1 ? "is 1 folder" : `are ${availableSubfolders.length} folders`} inside.`,
      notes: ["Pick one in step 1, or switch to “Many bundles” to make images for each of them."],
      sections: [renderListSection("Folders inside", folderNames)],
    });
    return;
  }

  if (isBatchMode && result.valid) {
    renderResultCard(scanResultEl, {
      tone: "warning",
      badgeLabel: "Needs attention",
      message: `This folder has ${pluralize(imageCount, "image")} but no bundle folders inside.`,
      notes: ["Switch to “One bundle” to make images from it."],
    });
    return;
  }

  if (!result.valid) {
    renderResultCard(scanResultEl, {
      tone: "warning",
      badgeLabel: "Needs attention",
      message: result.message || "This folder can't be used yet.",
    });
    return;
  }

  renderResultCard(scanResultEl, {
    tone: "success",
    badgeLabel: "Ready",
    message: describeFoundImages(imageCount, fullSheets),
    notes: [describeImageFolders(result.image_folders), describeLeftOverTip(imageCount, fullSheets)],
    summaryRows: describeCheckedSizes(result.image_sizes),
    sections: [renderListSection("First few files", sampleFiles)],
  });
}

// Sizes and DPI, as read from the files by the server (services/image_facts.py).
const CM_PER_INCH = 2.54;

function formatLength(value) {
  const rounded = Math.round(value * 10) / 10;
  return Number.isInteger(rounded) ? String(rounded) : rounded.toFixed(1);
}

// No-break spaces keep each measurement on one line: a narrow card breaks at " · ".
const NBSP = "\u00a0";

function measurement(across, down, unit) {
  return [across, "×", down, unit].join(NBSP);
}

function describePixels({ width, height }) {
  return measurement(width, height, "px");
}

function describePrintSize({ width, height }, dpi) {
  const inches = measurement(formatLength(width / dpi), formatLength(height / dpi), "in");
  const cm = measurement(formatLength((width / dpi) * CM_PER_INCH), formatLength((height / dpi) * CM_PER_INCH), "cm");
  return `${inches} · ${cm}`;
}

// "6000 × 6000 px · 20 × 20 in · 50.8 × 50.8 cm" at the DPI the file carries.
function describeImageSize(size) {
  const pixels = describePixels(size);
  return size.dpi > 0 ? `${pixels} · ${describePrintSize(size, size.dpi)}` : `${pixels} · no DPI saved`;
}

function sameSize(first, second) {
  return first.width === second.width && first.height === second.height;
}

function describeDpiCounts(counts, noun) {
  if (!Array.isArray(counts) || counts.length === 0) {
    return "";
  }
  const name = (dpi) => (dpi ? `${dpi} DPI` : "none saved");
  if (counts.length === 1) {
    return name(counts[0].dpi);
  }
  return counts.map(({ dpi, files }) => `${name(dpi)} (${pluralize(files, noun)})`).join(", ");
}

// In the folder check: what the images are now, and how big they print at the
// DPI "Resize or change format" would give them (or their own, left empty).
function describeCheckedSizes(sizes) {
  if (!sizes?.largest || !sizes?.smallest) {
    return [];
  }
  const { smallest, largest } = sizes;
  const dpi = readUpscaleDpi() || largest.dpi;
  return [
    {
      label: "Sizes",
      value: sameSize(smallest, largest) ? describePixels(largest) : `${describePixels(smallest)} to ${describePixels(largest)}`,
    },
    { label: "DPI now", value: describeDpiCounts(sizes.dpi, "image") },
    {
      label: dpi > 0 ? `At ${dpi} DPI` : "Print size",
      value: dpi > 0 ? `up to ${describePrintSize(largest, dpi)}` : null,
    },
  ];
}

// After upscaling: the DPI the files carry, and the largest and smallest as saved.
function describeSavedSizes(sizes, requestedDpi) {
  if (!sizes?.largest || !sizes?.smallest) {
    return [];
  }
  const { smallest, largest } = sizes;
  const dpi = describeDpiCounts(sizes.dpi, "file");
  const sizeRows = sameSize(smallest, largest) && smallest.dpi === largest.dpi
    ? [{ label: "Size", value: describeImageSize(largest) }]
    : [
      { label: "Largest", value: describeImageSize(largest) },
      { label: "Smallest", value: describeImageSize(smallest) },
    ];
  return [
    { label: "DPI", value: requestedDpi === null ? `each file's own: ${dpi}` : dpi },
    ...sizeRows,
  ];
}

// A bundle that keeps each format in a folder of its own ("PNG Files" beside
// "JPG Files") makes its sheets and covers from one of them, so each item
// shows once. Upscaling still copies every one.
function describeImageFolders(folderNames) {
  if (!Array.isArray(folderNames) || folderNames.length === 0) {
    return "";
  }

  const folders = folderNames.length === 1 ? `its ${folderNames[0]} folder` : `its ${folderNames.join(" and ")} folders`;
  return `Sheets and covers use the images in ${folders}. Upscaling copies every format folder.`;
}

function describeLeftOutImages(count) {
  if (!(count > 0)) {
    return "";
  }

  return count === 1
    ? `1 image didn't fill a sheet, so it was left out. Tick ${PART_FILLED_OPTION} to keep it.`
    : `${count} images didn't fill a sheet, so they were left out. Tick ${PART_FILLED_OPTION} to keep them.`;
}

// A video that fails does not fail the sheets: the server explains it at the
// end of its message, which is the part worth showing.
function describeVideoProblem(message) {
  const start = typeof message === "string" ? message.indexOf("Preview video was requested") : -1;
  return start >= 0 ? message.slice(start) : "The preview video couldn't be made.";
}

function renderBatchFolderOutcomeSection(results, kind, scale) {
  if (!Array.isArray(results) || results.length === 0) {
    return "";
  }

  const requestedPreviewVideo = kind === "sheets" && Boolean(createPreviewVideoEl?.checked);
  const lines = results.map((result) => {
    const folderName = result.folder_name || result.displayName || fileName(result.output_path || "") || "Bundle";
    if (!result.success) {
      return `${folderName}: ${result.message || "failed."}`;
    }

    if (kind === "cover") {
      const outputFiles = Array.isArray(result.output_files) ? result.output_files : [];
      return `${folderName}: ${outputFiles.length > 0 ? outputFiles.map(fileName).join(", ") : "cover made"}`;
    }

    if (kind === "print") {
      const pdfs = Array.isArray(result.pdfs) ? result.pdfs : [];
      return `${folderName}: ${pdfs.map((pdf) => `${pdf.paper_name}, ${pluralize(pdf.pages, "page")}`).join("; ") || "no PDFs made"}`;
    }

    if (kind === "upscale") {
      // An image missing from the upscaled set is worth a mention; one left
      // out for its name is not, as its twin gave both formats.
      const tooLargeCount = Array.isArray(result.too_large_files) ? result.too_large_files.length : 0;
      return [
        `${folderName}: ${pluralize(result.total_images ?? 0, "image")} ${scale === 1 ? "saved" : "upscaled"}`,
        tooLargeCount > 0 ? `${tooLargeCount} too big to upscale ${scale}x` : "",
        result.images_skipped > 0 ? `${pluralize(result.images_skipped, "file")} unreadable` : "",
        result.skipped_folders_note ? "format folders left out, as images are loose beside them" : "",
      ].filter(Boolean).join(", ");
    }

    if ((result.pages_generated ?? 0) === 0) {
      return `${folderName}: no sheets made. ${result.message || ""}`.trim();
    }

    const sheets = pluralize(result.pages_generated, "sheet");
    if (result.video_created) {
      return `${folderName}: ${sheets} and a video`;
    }

    return requestedPreviewVideo ? `${folderName}: ${sheets}, but no video. ${describeVideoProblem(result.message)}` : `${folderName}: ${sheets}`;
  });

  return renderListSection("Each bundle", lines, "", { limit: Infinity });
}

function renderBatchSummary(result, kind) {
  const bundleResults = Array.isArray(result.bundle_results) ? result.bundle_results : [];
  const isCover = kind === "cover";
  const isUpscale = kind === "upscale";
  const isPrint = kind === "print";
  // A bundle counts as done when something was made for it.
  const doneResults = bundleResults.filter((bundleResult) => (isUpscale || isPrint
    ? bundleResult?.success && (bundleResult.total_images ?? 0) > 0
    : bundleResult?.success && (isCover || (bundleResult.pages_generated ?? 0) > 0)));
  const doneCount = doneResults.length;
  const totalCount = result.processed_folders ?? bundleResults.length;
  const outputName = { cover: "covers", upscale: result.scale === 1 ? "images" : "upscaled images", print: "print sheets" }[kind] || "preview sheets";
  // The box may be unticked by now: a reload resets it while a batch runs on.
  const requestedPreviewVideo = kind === "sheets"
    && (Boolean(createPreviewVideoEl?.checked) || bundleResults.some((bundleResult) => bundleResult.video_created));
  const sum = (field) => doneResults.reduce((total, bundleResult) => total + (bundleResult[field] ?? 0), 0);

  let summaryRows;
  if (isCover) {
    summaryRows = [
      { label: "Bundles done", value: `${doneCount} of ${totalCount}` },
      { label: "Cover files", value: pluralize(doneResults.flatMap((bundleResult) => bundleResult.output_files ?? []).length, "file") },
    ];
  } else if (isPrint) {
    const pdfs = doneResults.flatMap((bundleResult) => bundleResult.pdfs ?? []);
    summaryRows = [
      { label: "Bundles done", value: `${doneCount} of ${totalCount}` },
      { label: "PDFs", value: pluralize(pdfs.length, "PDF") },
      { label: "Images used", value: pluralize(sum("total_images"), "image") },
    ];
  } else if (isUpscale) {
    summaryRows = [
      { label: "Bundles done", value: `${doneCount} of ${totalCount}` },
      { label: result.scale === 1 ? "Images saved" : "Images upscaled", value: pluralize(sum("total_images"), "image") },
      ...describeSavedSizes(result.image_sizes, result.dpi ?? null),
    ];
  } else {
    summaryRows = [
      { label: "Bundles done", value: `${doneCount} of ${totalCount}` },
      { label: "Sheets", value: pluralize(sum("pages_generated"), "sheet") },
      { label: "Images used", value: pluralize(sum("total_images"), "image") },
      { label: "Videos", value: requestedPreviewVideo ? pluralize(bundleResults.filter((bundleResult) => bundleResult.video_created).length, "video") : null },
    ];
  }

  let badgeLabel = "Done";
  let message = `Made ${outputName} for ${pluralize(doneCount, "bundle")}.`;
  if (doneCount === 0) {
    badgeLabel = "Nothing made";
    message = `Couldn't make ${outputName} for ${totalCount === 1 ? "the bundle" : `any of the ${totalCount} bundles`}.`;
  } else if (doneCount < totalCount) {
    badgeLabel = "Partly done";
    message = `Made ${outputName} for ${doneCount} of ${pluralize(totalCount, "bundle")}.`;
  }

  const bigPdfs = isPrint
    ? doneResults.flatMap((bundleResult) => (bundleResult.pdfs ?? []).map((pdf) => ({ ...pdf, folder: bundleResult.folder_name })))
      .filter((pdf) => pdf.file_size > ETSY_MAX_FILE_BYTES)
    : [];
  renderResultCard(generationResultEl, {
    tone: doneCount > 0 && doneCount === totalCount ? "success" : "warning",
    badgeLabel,
    message,
    notes: bigPdfs.map((pdf) => `${pdf.folder}: ${describeTooBigForEtsy(pdf)}`),
    summaryRows,
    sections: [
      renderBatchFolderOutcomeSection(bundleResults, kind, result.scale),
      renderPathSection("Saved in", result.created_output_root_path || "", "Copy the folder path", { folder: true }),
    ],
  });
}

// Matches MAX_UPSCALED_MEGAPIXELS in services/upscaler.py.
const MAX_UPSCALED_MEGAPIXELS = 100;

function describeTooLargeToUpscale(names, scale) {
  if (names.length === 0) {
    return "";
  }

  const advice = scale > 2 ? "Try a smaller size." : "They're big enough already.";
  return names.length === 1
    ? `${names[0]} would pass ${MAX_UPSCALED_MEGAPIXELS} megapixels at ${scale}x, so it was left out. ${advice}`
    : `${names.length} images would pass ${MAX_UPSCALED_MEGAPIXELS} megapixels at ${scale}x, so they were left out: ${names.join(", ")}. ${advice}`;
}

function describeSameNameFiles(names, ownFormat = false) {
  if (names.length === 0) {
    return "";
  }

  if (ownFormat) {
    return names.length === 1
      ? `${names[0]} was left out: another image of its format has the same name, and would have been saved over.`
      : `${names.length} files were left out because another image of their format has the same name, and would have been saved over: ${names.join(", ")}.`;
  }

  return names.length === 1
    ? `${names[0]} was left out: an image with the same name in another format gave both the PNG and the JPG.`
    : `${names.length} files were left out because an image with the same name in another format gave both the PNG and the JPG: ${names.join(", ")}.`;
}

function describeSavedFormats(result) {
  if (result.own_format) {
    return "each in its own format";
  }
  return { png: "as PNGs", jpg: "as JPGs" }[result.save_as] || "each as a PNG and a JPG";
}

function renderUpscaleSummary(result) {
  const imageCount = result.total_images ?? 0;
  const tooLarge = Array.isArray(result.too_large_files) ? result.too_large_files : [];
  const sameName = Array.isArray(result.same_name_files) ? result.same_name_files : [];
  const sameSize = result.scale === 1;
  const done = sameSize
    ? `Saved ${pluralize(imageCount, "image")} at the same size`
    : `Upscaled ${pluralize(imageCount, "image")} ${result.scale}x`;

  renderResultCard(generationResultEl, {
    tone: imageCount > 0 ? "success" : "warning",
    badgeLabel: imageCount > 0 ? "Done" : "Nothing made",
    message: imageCount > 0
      ? `${done}, ${describeSavedFormats(result)}.`
      : `No images were ${sameSize ? "saved" : "upscaled"}.`,
    notes: [
      result.images_skipped > 0 ? `Skipped ${pluralize(result.images_skipped, "file")} that couldn't be read.` : "",
      describeTooLargeToUpscale(tooLarge, result.scale),
      describeSameNameFiles(sameName, result.own_format),
      result.skipped_folders_note || "",
    ],
    summaryRows: describeSavedSizes(result.image_sizes, result.dpi ?? null),
    sections: imageCount > 0
      ? [
        renderPathSection("PNG files", result.png_folder, "Copy the PNG folder path", { folder: true }),
        renderPathSection("JPG files", result.jpg_folder, "Copy the JPG folder path", { folder: true }),
      ]
      : [],
  });
}

function formatFileSize(bytes) {
  if (bytes >= 1000 * 1000) {
    return `${(bytes / (1000 * 1000)).toFixed(1)}${NBSP}MB`;
  }
  return `${Math.max(1, Math.round(bytes / 1000))}${NBSP}KB`;
}

function describeTooBigForEtsy(pdf) {
  return `${fileName(pdf.file)} is ${formatFileSize(pdf.file_size)}, more than the 20${NBSP}MB Etsy takes for a file. Split the bundle, or choose a lower DPI.`;
}

function describeNamedImages(names, onPaper, what) {
  if (names.length === 0) {
    return "";
  }
  return names.length === 1
    ? `On ${onPaper}, ${names[0]} ${what.one}.`
    : `On ${onPaper}, ${names.length} images ${what.many}: ${names.join(", ")}.`;
}

// One note for the papers an image was turned or shrunk on alike, rather than one each.
function describeFitChanges(pdfs, field, what) {
  const papersByNames = new Map();
  for (const pdf of pdfs) {
    const names = pdf[field] ?? [];
    if (names.length > 0) {
      const key = JSON.stringify(names);
      papersByNames.set(key, [...(papersByNames.get(key) ?? []), pdf.paper_name]);
    }
  }
  return [...papersByNames].map(([key, papers]) => describeNamedImages(JSON.parse(key), papers.join(" and "), what));
}

function renderPrintSummary(result) {
  const pdfs = Array.isArray(result.pdfs) ? result.pdfs : [];
  const imageCount = result.total_images ?? 0;
  const noDpi = Array.isArray(result.no_dpi_files) ? result.no_dpi_files : [];
  const notes = [
    result.images_skipped > 0 ? `Skipped ${pluralize(result.images_skipped, "file")} that couldn't be read.` : "",
    ...describeFitChanges(pdfs, "turned_files", {
      one: "didn't fit the page upright, so it was turned a quarter turn",
      many: "didn't fit the page upright, so they were turned a quarter turn",
    }),
    ...describeFitChanges(pdfs, "shrunk_files", {
      one: "didn't fit the page either way, so it was shrunk to fit",
      many: "didn't fit the page either way, so they were shrunk to fit",
    }),
    noDpi.length === 1 ? `${noDpi[0]} carries no DPI, so it was printed at 300 DPI.` : "",
    noDpi.length > 1 ? `${noDpi.length} images carry no DPI, so they were printed at 300 DPI: ${noDpi.join(", ")}.` : "",
    ...pdfs.filter((pdf) => pdf.file_size > ETSY_MAX_FILE_BYTES).map(describeTooBigForEtsy),
    result.backgrounds_cleaned > 0 ? `Cleaned the background on ${pluralize(result.backgrounds_cleaned, "image")}.` : "",
  ];

  renderResultCard(generationResultEl, {
    tone: pdfs.length > 0 ? "success" : "warning",
    badgeLabel: pdfs.length > 0 ? "Done" : "Nothing made",
    message: pdfs.length > 0
      ? `Made ${pluralize(pdfs.length, "print-ready PDF")} of ${pluralize(imageCount, "image")}, each at its real size.`
      : result.message || "No print sheets were made.",
    notes,
    summaryRows: pdfs.length > 0
      ? [{ label: "Printed at", value: result.dpi ? `${result.dpi} DPI, every image` : "Each image's own DPI" }]
      : [],
    sections: [
      renderListSection("Files", pdfs.map((pdf) => `${fileName(pdf.file)}: ${pdf.paper_name}, ${pluralize(pdf.pages, "page")}, ${formatFileSize(pdf.file_size)}`)),
      pdfs.length > 0 ? renderPathSection("Saved in", result.output_path || "", "Copy the folder path", { folder: true }) : "",
    ],
  });
}

function renderGenerationSummary(result, kind = "sheets") {
  if (Array.isArray(result.bundle_results)) {
    renderBatchSummary(result, kind);
    return;
  }

  if (kind === "print") {
    renderPrintSummary(result);
    return;
  }

  if (kind === "upscale") {
    renderUpscaleSummary(result);
    return;
  }

  const outputFiles = Array.isArray(result.output_files) ? result.output_files : [];
  const pagesGenerated = result.pages_generated ?? 0;
  const totalImages = result.total_images ?? 0;
  const outputPath = result.output_path || "";
  const pageSizeRow = { label: "Page size", value: result.page_geometry || null };

  if (kind === "cover") {
    const coverMade = outputFiles.length > 0;
    renderResultCard(generationResultEl, {
      tone: coverMade ? "success" : "warning",
      badgeLabel: coverMade ? "Done" : "Nothing made",
      message: coverMade ? `Made a cover from ${pluralize(totalImages, "image")}.` : result.message || "No cover was made.",
      summaryRows: [pageSizeRow],
      sections: [
        renderListSection("Files", outputFiles.map(fileName)),
        renderPathSection("Saved in", outputPath, "Copy the folder path", { folder: true }),
      ],
    });
    return;
  }

  const videoFilePath = result.video_file || "";
  const requestedPreviewVideo = Boolean(createPreviewVideoEl?.checked);
  const notes = [
    describeLeftOutImages(result.images_dropped ?? 0),
    result.images_skipped > 0 ? `Skipped ${pluralize(result.images_skipped, "file")} that couldn't be read.` : "",
    result.backgrounds_cleaned > 0 ? `Cleaned the background on ${pluralize(result.backgrounds_cleaned, "image")}.` : "",
  ];
  if (requestedPreviewVideo && !videoFilePath) {
    notes.push(pagesGenerated > 0 ? describeVideoProblem(result.message) : "With no sheets, there was nothing to put in a video.");
  }

  renderResultCard(generationResultEl, {
    tone: pagesGenerated > 0 ? "success" : "warning",
    badgeLabel: pagesGenerated > 0 ? "Done" : "Nothing made",
    message: pagesGenerated > 0
      ? `Made ${pluralize(pagesGenerated, "preview sheet")} from ${pluralize(totalImages, "image")}${videoFilePath ? ", plus a preview video" : ""}.`
      : "No sheets were made.",
    notes,
    summaryRows: pagesGenerated > 0 ? [pageSizeRow] : [],
    sections: [
      renderListSection("Files", outputFiles.map(fileName)),
      renderPathSection("Preview video", videoFilePath, "Copy the video path"),
      pagesGenerated > 0 ? renderPathSection("Saved in", outputPath, "Copy the folder path", { folder: true }) : "",
    ],
  });
}

function renderPendingResult(container, badgeLabel, message) {
  renderResultCard(container, {
    tone: "neutral",
    badgeLabel,
    message,
  });
}

function renderFailedResult(container, message) {
  renderResultCard(container, {
    tone: "warning",
    badgeLabel: "Failed",
    message,
  });
}

// Lets a scan that never got an answer flow through the normal "not ready" path.
function buildFailedScanResult(message) {
  return {
    valid: false,
    image_count: 0,
    sample_files: [],
    estimated_pages: 0,
    available_subfolders: [],
    message,
  };
}

generationModeEls.forEach((modeEl) => {
  modeEl.addEventListener("change", (event) => {
    generationState.mode = event.target.value;
    resetSingleFolderSelectionState();
    syncDerivedOutputPath();
    resetScanReadyState();
    renderPendingResult(scanResultEl, "Waiting", generationState.mode === "batch"
      ? "Scan the folder of bundles to continue."
      : "Scan the folder to continue.");
    renderPendingResult(generationResultEl, "Waiting", "Nothing made yet. Your files will be listed here.");
    applyGenerationMode();
  });
});

backgroundCleanModeEl?.addEventListener("change", updateBackgroundCleanControls);

themeToggleButton?.addEventListener("click", () => {
  const nextTheme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  setTheme(nextTheme);
});

// Opens a folder in Finder, File Explorer or the desktop's file manager, and
// says why not when it can't: as for a "Saves to" folder not made yet.
async function openFolder(folderPath) {
  const { ok, data, errorMessage } = await postJson("/api/jobs/open-folder", { folder_path: folderPath });
  if (!ok) {
    return { opened: false, message: errorMessage, isError: true };
  }
  return { opened: data.status === "opened", message: data.message || "", isError: data.status === "unavailable" };
}

openOutputButton?.addEventListener("click", async () => {
  const { message, isError } = await openFolder(outputFolderEl.value.trim());
  showFolderWindowStatus(message, { isError });
});

function updateOpenOutputButton() {
  if (openOutputButton) {
    openOutputButton.disabled = !outputFolderEl.value.trim();
  }
}

// Paths are long and fiddly to select by hand.
document.addEventListener("click", async (event) => {
  const openButton = event.target.closest?.(".open-folder-button");
  if (openButton) {
    const { opened, message, isError } = await openFolder(openButton.dataset.openFolder || "");
    const noteEl = openButton.closest(".result-section")?.querySelector(".result-path__note");
    if (noteEl) {
      noteEl.textContent = message;
      noteEl.classList.toggle("status-error", isError);
    }
    if (opened) {
      openButton.textContent = "Opened";
      setTimeout(() => {
        openButton.textContent = "Open";
      }, 1800);
    }
    return;
  }

  const button = event.target.closest?.(".copy-button");
  if (!button) {
    return;
  }

  const idleText = "Copy";
  try {
    await navigator.clipboard.writeText(button.dataset.copy || "");
    button.textContent = "Copied!";
  } catch {
    // No clipboard on plain http:// other than localhost: select the path
    // instead, ready to copy.
    const pathEl = button.parentElement?.querySelector("code");
    if (pathEl) {
      window.getSelection()?.selectAllChildren(pathEl);
    }
    button.textContent = "Selected";
  }
  setTimeout(() => {
    button.textContent = idleText;
  }, 1800);
});

createPreviewVideoEl?.addEventListener("change", () => {
  updatePreviewVideoControls();
  recomputeStepFiveState();
});

async function scanCurrentFolder({ preserveSubfolderPicker = false } = {}) {
  const selectedSubfolder = preserveSubfolderPicker && generationState.mode === "single" ? generationState.selectedWorkingFolder : "";
  const selectedBatchFolders = preserveSubfolderPicker && generationState.mode === "batch" ? [...generationState.selectedBatchFolders] : [];

  if (!preserveSubfolderPicker) {
    clearSelectedWorkingFolder();
    setAvailableSubfolders([]);
    setSelectedBatchFolders([]);
    hideSubfolderPicker({ preserveOptions: false });
    resetCoverCollageIncludeList();
  }
  resetBatchValidationState();
  resetScanReadyState();
  renderPendingResult(scanResultEl, "Scanning", generationState.mode === "batch" ? "Looking for bundle folders…" : "Counting images…");

  generationState.outputFolderAtScan = outputFolderEl.value.trim();
  const { ok, data, errorMessage } = await postJson("/api/jobs/scan-folder", {
    folder_path: readMainInputFolderPath(),
    output_folder_path: generationState.outputFolderAtScan || null,
  });
  const result = ok ? data : buildFailedScanResult(errorMessage);
  generationState.lastScanResult = result;
  renderScanSummary(result);
  const scannedFolderPath = readMainInputFolderPath();
  setScannedRootFolder(scannedFolderPath);
  setOutputDerivationSourceFolder(scannedFolderPath);
  syncDerivedOutputPath();
  setScanReadyState(Boolean(result.valid));
  if (generationState.mode === "batch") {
    setBatchParentScanComplete(true);
  }
  applyCoverTitleSuggestion(result, scannedFolderPath);
  scheduleCoverPreview();

  if (Array.isArray(result.available_subfolders) && result.available_subfolders.length > 0) {
    // Making images for every bundle is the usual case, so a fresh list starts
    // with all of them picked; a re-scan keeps the user's picks.
    generationState.selectedBatchFolders = generationState.mode === "batch" && selectedBatchFolders.length === 0
      ? result.available_subfolders.map(normalizeSubfolderOption).filter(Boolean).map(({ fullPath }) => fullPath)
      : selectedBatchFolders;
    showSubfolderPicker(result.available_subfolders, selectedSubfolder);
  } else {
    clearSelectedWorkingFolder();
    setAvailableSubfolders([]);
    setSelectedBatchFolders([]);
    hideSubfolderPicker({ preserveOptions: false });
  }

  return result;
}

async function scanFolderAndCheckBundles() {
  await scanCurrentFolder({ preserveSubfolderPicker: true });
  // Check the picked bundles straight away, so making images for all the
  // bundles in a folder takes one click.
  if (generationState.mode === "batch" && hasSelectedBatchFolders()) {
    await validateSelectedBatchFolders();
  }
}

scanButton?.addEventListener("click", async () => {
  await runExclusive(scanFolderAndCheckBundles);
});

// The check card describes the picked bundles, so it follows the picks:
// unticking the bundle that failed turns it ready without a new check.
function renderBatchCheckSummary() {
  const selectedPaths = getSelectedBatchFolderPaths();
  if (selectedPaths.length === 0) {
    renderPendingResult(scanResultEl, "Pick bundles", "Pick at least one bundle to check.");
    return;
  }

  const selectedPathSet = new Set(selectedPaths);
  const results = generationState.batchValidationResults.filter((result) => selectedPathSet.has(result.folderPath));
  const readyResults = results.filter((result) => result.valid);
  const invalidResults = results.filter((result) => !result.valid);
  const uncheckedCount = selectedPaths.length - results.length;

  let tone = "success";
  let badgeLabel = "Ready";
  let message = readyResults.length === 1 ? "The picked bundle is ready." : `All ${readyResults.length} picked bundles are ready.`;
  if (invalidResults.length > 0) {
    tone = "warning";
    badgeLabel = "Needs attention";
    message = `${invalidResults.length} of ${pluralize(selectedPaths.length, "picked bundle")} ${invalidResults.length === 1 ? "needs" : "need"} attention.`;
  } else if (uncheckedCount > 0) {
    tone = "neutral";
    badgeLabel = "Not checked";
    message = `${pluralize(uncheckedCount, "picked bundle")} ${uncheckedCount === 1 ? "hasn't" : "haven't"} been checked yet.`;
  }

  renderResultCard(scanResultEl, {
    tone,
    badgeLabel,
    message,
    notes: [invalidResults.length > 0 && invalidResults.length < selectedPaths.length
      ? "Untick the ones that need attention to go ahead with the rest."
      : ""],
    summaryRows: [
      { label: "Ready", value: pluralize(readyResults.length, "bundle") },
      { label: "Images", value: pluralize(readyResults.reduce((sum, result) => sum + (result.image_count ?? 0), 0), "image") },
      {
        label: readSheetLayout() === "showcase" ? "Sheets" : "Full sheets",
        value: pluralize(readyResults.reduce((sum, result) => sum + countSheets(result.image_count ?? 0, result.estimated_pages ?? 0), 0), "sheet"),
      },
    ],
    sections: [
      renderListSection(
        "Ready",
        readyResults.map((result) => `${result.displayName} (${pluralize(result.image_count ?? 0, "image")}${
          result.image_folders?.length ? `, in ${result.image_folders.join(" and ")}` : ""
        })`),
        "None of them are ready yet.",
      ),
      renderListSection(
        "Need attention",
        invalidResults.map((result) => `${result.displayName}: ${result.message || "Not ready"}`),
        "",
        { limit: Infinity },
      ),
    ],
  });
}

async function validateSelectedBatchFolders() {
  if (generationState.mode !== "batch") {
    return [];
  }

  const selectedBatchFolders = getSelectedBatchFolderPaths();
  if (!generationState.batchParentScanComplete) {
    renderPendingResult(scanResultEl, "Scan first", "Scan the folder of bundles first.");
    return [];
  }

  if (selectedBatchFolders.length === 0) {
    setBatchValidationResults([]);
    recomputeStepFiveState();
    renderPendingResult(scanResultEl, "Pick bundles", "Pick at least one bundle to check.");
    return [];
  }

  renderPendingResult(scanResultEl, "Scanning", `Checking ${pluralize(selectedBatchFolders.length, "bundle")}…`);

  const results = await Promise.all(selectedBatchFolders.map(async (folderPath) => {
    const { ok, data, errorMessage } = await postJson("/api/jobs/scan-folder", { folder_path: folderPath });
    const result = ok ? data : buildFailedScanResult(errorMessage);
    return {
      folderPath,
      displayName: generationState.availableSubfolders.find((subfolder) => subfolder.fullPath === folderPath)?.displayName || folderPath,
      ...result,
    };
  }));

  setBatchValidationResults(results);
  renderBatchCheckSummary();

  recomputeStepFiveState();
  return results;
}

batchScanButton?.addEventListener("click", async () => {
  await runExclusive(validateSelectedBatchFolders);
});

subfolderPickerEl?.addEventListener("change", () => {
  if (generationState.mode === "single") {
    clearSelectedWorkingFolder();
    recomputeStepFiveState();
  }
});

selectAllSubfoldersButton?.addEventListener("click", () => {
  setSelectedBatchFolders(generationState.availableSubfolders.map(({ fullPath }) => fullPath));
  applyBatchSelectionChange();
  syncBatchSelectionUI();
});

clearSubfolderSelectionButton?.addEventListener("click", () => {
  setSelectedBatchFolders([]);
  applyBatchSelectionChange();
  syncBatchSelectionUI();
});

useSubfolderButton?.addEventListener("click", async () => {
  if (!subfolderPickerEl.value || generationState.busy) {
    return;
  }

  // Scan the chosen folder as if it had been typed in: the scan is what makes
  // it ready, and the input then shows where the images come from.
  inputFolderEl.value = subfolderPickerEl.value;
  resetSingleFolderSelectionState();
  syncDerivedOutputPath();
  await runExclusive(() => scanCurrentFolder());
});

// The folder browser. A page can't learn the path of a folder picked with the
// browser's own file chooser, so this one lists folders through Pasteup:
// clicking a folder opens it, and "Use this folder" takes the one shown.
const folderBrowserState = {
  path: "",
  parentPath: null,
  breadcrumbs: [],
  // Where browsing got to last time, to start from when no path is typed.
  lastPath: "",
  // The field the chosen folder goes to: "input", "output" for "Saves to",
  // or "listing" for where listing images go.
  target: "input",
  // Only the latest listing is drawn, so a slow one can't replace a newer one.
  requestId: 0,
};

function openFolderBrowser(target = "input") {
  if (!folderBrowserEl || folderBrowserEl.open || generationState.busy) {
    return;
  }

  folderBrowserState.target = target;
  folderBrowserTitleEl.textContent = describeFolderToChoose(target);
  folderBrowserState.path = "";
  folderBrowserState.parentPath = null;
  folderBrowserState.breadcrumbs = [];
  folderBrowserPlacesEl.replaceChildren();
  folderBrowserCrumbsEl.replaceChildren();
  folderBrowserListEl.replaceChildren();
  showFolderBrowserNotice("");
  folderBrowserStatusEl.textContent = "Opening…";
  folderBrowserChooseButton.disabled = true;
  folderBrowserEl.showModal();
  showFolderInBrowser(folderToStartFrom(target));
}

function describeFolderToChoose(target) {
  if (target === "output") {
    return "Choose where results are saved";
  }
  if (target === "listing") {
    return "Choose where listing images go";
  }
  return `Choose the ${getSelectedGenerationModeConfig().inputLabel.toLowerCase()}`;
}

// A typed path is where browsing starts, so it works as a shortcut too. One
// not made yet, as a ---Created--- folder may not be, opens the nearest folder
// above it that is.
function folderToStartFrom(target) {
  const typedPath = {
    output: outputFolderEl.value.trim(),
    listing: readListingOutputPath(),
  }[target] ?? readMainInputFolderPath();
  return typedPath || folderBrowserState.lastPath;
}

async function showFolderInBrowser(folderPath, { focusPath = "" } = {}) {
  const requestId = ++folderBrowserState.requestId;
  folderBrowserListEl.setAttribute("aria-busy", "true");
  const { ok, data, errorMessage } = await postJson("/api/jobs/browse-folder", { folder_path: folderPath });
  if (requestId !== folderBrowserState.requestId) {
    return;
  }

  folderBrowserListEl.setAttribute("aria-busy", "false");
  if (!ok) {
    showFolderBrowserNotice(errorMessage);
    if (!folderBrowserState.path) {
      folderBrowserStatusEl.textContent = "";
    }
    return;
  }

  renderFolderBrowser(data, focusPath);
}

function renderFolderBrowser(listing, focusPath = "") {
  const folders = Array.isArray(listing.folders) ? listing.folders : [];
  const breadcrumbs = Array.isArray(listing.breadcrumbs) ? listing.breadcrumbs : [];
  const places = Array.isArray(listing.places) ? listing.places : [];
  folderBrowserState.path = listing.path;
  folderBrowserState.lastPath = listing.path;
  folderBrowserState.parentPath = listing.parent_path || null;
  folderBrowserState.breadcrumbs = breadcrumbs;

  folderBrowserPlacesEl.replaceChildren(...places.map((place) => {
    const button = createFolderButton(place, "folder-browser__place");
    if (place.path === listing.path) {
      button.setAttribute("aria-current", "true");
    }
    return wrapInListItem(button);
  }));

  folderBrowserCrumbsEl.replaceChildren(...breadcrumbs.map((crumb, index) => {
    if (index < breadcrumbs.length - 1) {
      return wrapInListItem(createFolderButton(crumb, "folder-browser__crumb"));
    }

    const here = document.createElement("span");
    here.className = "folder-browser__here";
    here.setAttribute("aria-current", "location");
    here.textContent = crumb.name;
    return wrapInListItem(here);
  }));

  folderBrowserListEl.setAttribute("aria-label", `Folders inside ${breadcrumbs.at(-1)?.name || listing.path}`);
  if (folders.length > 0) {
    folderBrowserListEl.replaceChildren(...folders.map((folder) => wrapInListItem(createFolderButton(folder, "folder-browser__folder"))));
  } else {
    const emptyItem = document.createElement("li");
    emptyItem.className = "folder-browser__empty";
    emptyItem.textContent = "No folders inside.";
    folderBrowserListEl.replaceChildren(emptyItem);
  }
  folderBrowserListEl.scrollTop = 0;

  // Where results are saved may not be made yet, as a ---Created--- folder
  // isn't until the first save: that is no problem to warn about.
  const notMadeYet = folderBrowserState.target !== "input" && listing.missing;
  showFolderBrowserNotice(notMadeYet ? "" : listing.message || "");
  folderBrowserStatusEl.textContent = describeFolderContents(listing.image_count ?? 0, folders.length);
  folderBrowserChooseButton.disabled = false;

  // Keyboard focus stays in the list: on the folder just come up out of, or
  // else the first. Only that one is in the tab order; arrow keys move on.
  const folderButtons = [...folderBrowserListEl.querySelectorAll("button")];
  const focusTarget = folderButtons.find((button) => button.dataset.path === focusPath) || folderButtons[0];
  folderButtons.forEach((button) => {
    button.tabIndex = button === focusTarget ? 0 : -1;
  });
  (focusTarget || folderBrowserChooseButton).focus();
}

function createFolderButton({ name, path }, className) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = className;
  button.dataset.path = path;
  button.textContent = name;
  return button;
}

function wrapInListItem(child) {
  const item = document.createElement("li");
  item.append(child);
  return item;
}

function showFolderBrowserNotice(message) {
  folderBrowserNoticeEl.textContent = message;
  folderBrowserNoticeEl.hidden = !message;
}

function describeFolderContents(imageCount, folderCount) {
  const images = imageCount > 0 ? pluralize(imageCount, "image") : "";
  const folders = folderCount > 0 ? pluralize(folderCount, "folder") : "";
  if (images && folders) {
    return `${images} and ${folders} here.`;
  }
  if (images) {
    return `${images} here.`;
  }
  return folders ? `${folders} here, no images.` : "No images or folders here.";
}

// Going up to a folder on the current path lands on the folder just left.
function childOnCurrentPath(folderPath) {
  const { breadcrumbs } = folderBrowserState;
  const index = breadcrumbs.findIndex((crumb) => crumb.path === folderPath);
  return index >= 0 && index < breadcrumbs.length - 1 ? breadcrumbs[index + 1].path : "";
}

async function useBrowsedFolder() {
  const chosenPath = folderBrowserState.path;
  if (!chosenPath || generationState.busy) {
    return;
  }

  folderBrowserEl.close();
  await useChosenFolder(folderBrowserState.target, chosenPath);
}

// "Browse…" opens the computer's own folder window: Finder's, File Explorer's,
// or the desktop's on Linux. Pasteup shows it, since it runs on this computer,
// and answers once a folder is chosen there. Where it can't show one (no
// desktop, or a browser on another computer) Pasteup's own folder browser
// opens instead, straight away from then on.
const folderWindowState = {
  unavailable: false,
};

async function browseForFolder(target) {
  if (generationState.busy || folderBrowserEl?.open) {
    return;
  }
  if (folderWindowState.unavailable) {
    openFolderBrowser(target);
    return;
  }

  let answer = null;
  // The window opens in front of the browser, but where a system won't allow
  // that it can open behind it.
  showFolderWindowStatus("Choose a folder in the window that opened. If you can't see it, it may be behind this one.");
  await runExclusive(async () => {
    const { ok, data, errorMessage } = await postJson("/api/jobs/pick-folder", {
      start_path: folderToStartFrom(target),
      title: describeFolderToChoose(target),
    });
    answer = ok ? data : { status: "failed", message: errorMessage };
  });
  showFolderWindowStatus("");
  if (!answer) {
    return;
  }

  if (answer.status === "unavailable") {
    folderWindowState.unavailable = true;
    openFolderBrowser(target);
    return;
  }
  if (answer.status === "chosen" && answer.path) {
    folderBrowserState.lastPath = answer.path;
    await useChosenFolder(target, answer.path);
    return;
  }
  // Closed without a choice, everything stays as it was; anything else says why.
  showFolderWindowStatus(answer.message || "", { isError: answer.status !== "cancelled" });
}

function showFolderWindowStatus(message, { isError = false } = {}) {
  if (!folderWindowStatusEl) {
    return;
  }
  folderWindowStatusEl.textContent = message;
  folderWindowStatusEl.classList.toggle("status-error", Boolean(message) && isError);
}

// A folder chosen in either window goes in its field as if typed there: a
// bundle folder is then scanned, and a "Saves to" folder remembered.
async function useChosenFolder(target, chosenPath) {
  showFolderWindowStatus("");
  if (target === "listing") {
    listingFolderEl.value = chosenPath;
    listingFolderEl.scrollLeft = listingFolderEl.scrollWidth;
    await applyChosenListingFolder();
    if (document.activeElement === document.body) {
      browseListingButton?.focus();
    }
    return;
  }
  if (target === "output") {
    outputFolderEl.value = chosenPath;
    outputFolderEl.scrollLeft = outputFolderEl.scrollWidth;
    await applyChosenOutputFolder();
    if (document.activeElement === document.body) {
      browseOutputButton?.focus();
    }
    return;
  }

  // As if the path had been typed in, then scanned.
  inputFolderEl.value = chosenPath;
  // A long path shows its end, the folder's own name, rather than its start.
  inputFolderEl.scrollLeft = inputFolderEl.scrollWidth;
  resetSingleFolderSelectionState();
  syncDerivedOutputPath();
  resetScanReadyState();
  resetCoverCollageIncludeList();
  await runExclusive(scanFolderAndCheckBundles);
  // Where closing the dialog didn't hand focus back to Browse, there was no
  // button for runExclusive to return it to.
  if (document.activeElement === document.body) {
    browseFolderButton?.focus();
  }
}

browseFolderButton?.addEventListener("click", () => browseForFolder("input"));
browseOutputButton?.addEventListener("click", () => browseForFolder("output"));
browseListingButton?.addEventListener("click", () => browseForFolder("listing"));

// A click in a folder's field opens the folder window too, as Browse… beside it
// does: a path is seldom something to type. Only a click that moves focus into
// the field opens it. Once the field has focus (tabbed into, or the window
// closed without a choice), a click places the caret, so a path can still be
// typed, pasted or edited.
function browseOnClickInto(fieldEl, target) {
  let openOnClick = false;
  fieldEl?.addEventListener("pointerdown", (event) => {
    openOnClick = event.button === 0 && document.activeElement !== fieldEl;
  });
  fieldEl?.addEventListener("click", () => {
    if (!openOnClick) {
      return;
    }
    openOnClick = false;
    browseForFolder(target);
  });
}

browseOnClickInto(inputFolderEl, "input");
browseOnClickInto(outputFolderEl, "output");
browseOnClickInto(listingFolderEl, "listing");
folderBrowserCancelButton?.addEventListener("click", () => folderBrowserEl.close());
folderBrowserChooseButton?.addEventListener("click", useBrowsedFolder);

// Places, the path and the folders are all buttons carrying the folder they open.
folderBrowserEl?.addEventListener("click", (event) => {
  const button = event.target.closest?.("button[data-path]");
  if (button) {
    showFolderInBrowser(button.dataset.path, { focusPath: childOnCurrentPath(button.dataset.path) });
  }
});

folderBrowserEl?.addEventListener("keydown", (event) => {
  // Backspace goes up a level, as in a file manager.
  if (event.key === "Backspace" && folderBrowserState.parentPath) {
    event.preventDefault();
    showFolderInBrowser(folderBrowserState.parentPath, { focusPath: folderBrowserState.path });
    return;
  }

  const folderButtons = [...folderBrowserListEl.querySelectorAll("button")];
  const index = folderButtons.indexOf(document.activeElement);
  const nextIndex = { ArrowDown: index + 1, ArrowUp: index - 1, Home: 0, End: folderButtons.length - 1 }[event.key];
  if (index < 0 || nextIndex === undefined) {
    return;
  }

  event.preventDefault();
  const next = folderButtons[Math.min(Math.max(nextIndex, 0), folderButtons.length - 1)];
  folderButtons[index].tabIndex = -1;
  next.tabIndex = 0;
  next.focus();
});

// A listing still on its way when the browser closes is dropped.
folderBrowserEl?.addEventListener("close", () => {
  folderBrowserState.requestId += 1;
});

// The cover's title panel. Its title and count come from the folder checked,
// worded by the server (suggested_title and suggested_count); in Many bundles,
// each bundle's are its own, so only the lines and fonts shared by all are asked.
const coverState = {
  // The seed of the cover previewed; null until there is one, and after Shuffle.
  seed: null,
  folder: null,
  requestId: 0,
  timer: 0,
};
const COVER_FONTS_STORAGE_KEY = "pasteup.coverFonts";

function readCoverTitle() {
  if (!coverTitleOnEl?.checked) {
    return null;
  }
  const eachBundlesOwn = generationState.mode === "batch";
  return {
    title: eachBundlesOwn ? null : coverTitleTextEl?.value ?? null,
    count: eachBundlesOwn ? null : coverCountEl?.value ?? null,
    subtitle: coverSubtitleEl?.value ?? "",
    licence: coverLicenceEl?.value ?? "",
    title_font: coverTitleFontEl?.value || coverTitleFontEl?.dataset.default,
    text_font: coverTextFontEl?.value || coverTextFontEl?.dataset.default,
  };
}

// Filled in afresh for each new folder; the seller's changes stay while it's the same one.
function applyCoverTitleSuggestion(result, folderPath) {
  if (!result?.valid || coverState.folder === folderPath) {
    return;
  }
  coverState.folder = folderPath;
  coverState.seed = null;
  if (coverTitleTextEl) {
    coverTitleTextEl.value = result.suggested_title ?? "";
  }
  if (coverCountEl) {
    coverCountEl.value = result.suggested_count ?? "";
  }
}

function updateCoverTitleControls() {
  const eachBundlesOwn = generationState.mode === "batch";
  if (coverTitleSettingsEl) {
    coverTitleSettingsEl.hidden = !coverTitleOnEl?.checked;
  }
  [coverTitleOwnEl, coverCountOwnEl].forEach((field) => {
    if (field) {
      field.hidden = eachBundlesOwn;
    }
  });
  if (coverTitleHelpEl) {
    coverTitleHelpEl.textContent = eachBundlesOwn
      ? "Each bundle's title comes from its folder's name, and its count from its images. Empty a line to leave it out."
      : "Filled in from the folder's name and its images. Change any line, or empty it to leave it out. Fonts include every font installed on this computer.";
  }
}

// One bundle's cover only: in Many bundles, each bundle's differs.
function canPreviewCover() {
  return generationState.mode !== "batch" && generationState.singleFolderReady;
}

function scheduleCoverPreview({ shuffle = false } = {}) {
  clearTimeout(coverState.timer);
  if (shuffle) {
    coverState.seed = null;
  }
  // Typing redraws it once the seller pauses, not at each key.
  coverState.timer = setTimeout(refreshCoverPreview, shuffle ? 0 : 450);
}

async function refreshCoverPreview() {
  if (!canPreviewCover() || !coverPreviewEl) {
    if (coverPreviewEl) {
      coverPreviewEl.hidden = true;
    }
    return;
  }
  const requestId = ++coverState.requestId;
  coverPreviewEl.hidden = false;
  coverPreviewEl.setAttribute("aria-busy", "true");
  coverPreviewStatusEl.classList.remove("status-error");
  coverPreviewStatusEl.textContent = "Drawing the preview…";
  const { ok, data, errorMessage } = await postJson("/api/jobs/preview-cover-collage", readCoverCollagePayload());
  // Only the latest answer is shown, so a slow one can't replace a newer one.
  if (requestId !== coverState.requestId) {
    return;
  }
  coverPreviewEl.setAttribute("aria-busy", "false");
  if (!ok) {
    coverPreviewStatusEl.classList.add("status-error");
    coverPreviewStatusEl.textContent = errorMessage;
    return;
  }
  coverState.seed = data.seed;
  coverPreviewImageEl.width = data.width;
  coverPreviewImageEl.height = data.height;
  coverPreviewImageEl.src = data.image;
  coverPreviewStatusEl.textContent = "Make cover saves this cover at full size. Shuffle picks other images.";
}

function readRememberedCoverFonts() {
  try {
    return JSON.parse(localStorage.getItem(COVER_FONTS_STORAGE_KEY) || "{}") || {};
  } catch {
    return {};
  }
}

function rememberCoverFonts() {
  try {
    localStorage.setItem(COVER_FONTS_STORAGE_KEY, JSON.stringify({
      title: coverTitleFontEl?.value,
      text: coverTextFontEl?.value,
    }));
  } catch {
    // Without storage, the fonts are chosen again next time.
  }
}

function fillFontSelect(select, fonts, chosen) {
  if (!select) {
    return;
  }
  const groups = [["bundled", "Pasteup's fonts"], ["installed", "On this computer"]]
    .map(([source, label]) => {
      const group = document.createElement("optgroup");
      group.label = label;
      fonts.filter((font) => font.source === source).forEach((font) => group.append(new Option(font.name, font.id)));
      return group;
    })
    .filter((group) => group.children.length > 0);
  select.replaceChildren(...groups);
  select.value = fonts.some((font) => font.id === chosen) ? chosen : select.dataset.default;
}

// The computer's own fonts take a moment to read, so the page starts with
// Pasteup's two and adds the rest when they arrive.
async function loadCoverFonts() {
  const { ok, data } = await getJson("/api/jobs/fonts");
  if (!ok || !Array.isArray(data?.fonts)) {
    return;
  }
  const remembered = readRememberedCoverFonts();
  const before = [coverTitleFontEl?.value, coverTextFontEl?.value].join();
  fillFontSelect(coverTitleFontEl, data.fonts, remembered.title || coverTitleFontEl?.value);
  fillFontSelect(coverTextFontEl, data.fonts, remembered.text || coverTextFontEl?.value);
  if ([coverTitleFontEl?.value, coverTextFontEl?.value].join() !== before) {
    scheduleCoverPreview();
  }
}

coverTitleOnEl?.addEventListener("change", () => {
  updateCoverTitleControls();
  scheduleCoverPreview();
});
[coverTitleTextEl, coverCountEl, coverSubtitleEl, coverLicenceEl].forEach((field) => {
  field?.addEventListener("input", () => scheduleCoverPreview());
});
[coverTitleFontEl, coverTextFontEl].forEach((select) => {
  select?.addEventListener("change", () => {
    rememberCoverFonts();
    scheduleCoverPreview();
  });
});
// The cover's shape and images change with these too.
[coverCollageTemplateEl, coverCollageIncludeListEl, pageWidthEl, pageHeightEl, pageUnitEl].forEach((field) => {
  field?.addEventListener("change", () => scheduleCoverPreview());
});
coverShuffleButton?.addEventListener("click", () => scheduleCoverPreview({ shuffle: true }));
restoreWatermark();
// The cover preview shows the mark as the cover will have it.
watermarkEl?.addEventListener("input", () => {
  rememberWatermark();
  scheduleCoverPreview();
});
updateCoverTitleControls();
loadCoverFonts();

async function runCoverCollage() {
  const selectedTemplateLabel = readSelectedCoverCollageTemplateLabel();

  if (generationState.mode !== "batch") {
    renderPendingResult(generationResultEl, "Working", `Making a ${selectedTemplateLabel.toLowerCase()} cover…`);
    await startRun("/api/jobs/runs/generate-cover-collage", readCoverCollagePayload());
    return;
  }

  const payload = buildBatchCoverCollagePayload();
  if (payload.selected_subfolders.length === 0 || !hasValidatedBatchSelection()) {
    renderPendingResult(generationResultEl, "Check bundles", "Check the picked bundles before making covers.");
    return;
  }

  renderPendingResult(generationResultEl, "Working", `Making ${selectedTemplateLabel.toLowerCase()} covers for ${pluralize(payload.selected_subfolders.length, "bundle")}…`);

  await startRun("/api/jobs/runs/generate-cover-collage-batch", payload);
}

coverCollageButton?.addEventListener("click", async () => {
  if (coverCollageButton.disabled) {
    return;
  }

  await runExclusive(runCoverCollage);
});

async function runUpscale() {
  const scale = readUpscaleScale();
  const doing = scale === 1 ? `Saving every image as ${SAVE_AS_NAMES[readUpscaleSaveAs()]}` : `Upscaling every image ${scale}x`;

  if (generationState.mode !== "batch") {
    renderPendingResult(generationResultEl, "Working", `${doing}…`);
  
    // A second or two an image, so even one bundle shows how far it has got.
    await startRun("/api/jobs/runs/upscale-images", readUpscalePayload());
    return;
  }

  const payload = buildBatchUpscalePayload();
  if (payload.selected_subfolders.length === 0 || !hasValidatedBatchSelection()) {
    renderPendingResult(generationResultEl, "Check bundles", "Check the picked bundles before upscaling.");
    return;
  }

  renderPendingResult(generationResultEl, "Working", `${doing} for ${pluralize(payload.selected_subfolders.length, "bundle")}…`);

  await startRun("/api/jobs/runs/upscale-images-batch", payload);
}

// The button says what it will do: upscale, or only save in another format.
upscaleScaleEl?.addEventListener("change", updateOutputActionState);
upscaleSaveAsEl?.addEventListener("change", updateOutputActionState);
// The folder check's print size is at this DPI.
upscaleDpiEl?.addEventListener("input", refreshScanSheetCounts);

upscaleButton?.addEventListener("click", async () => {
  if (upscaleButton.disabled || !validateUpscaleDpi()) {
    return;
  }

  await runExclusive(runUpscale);
});

async function runPrintSheets() {
  const papers = readPrintPapers().map((paper) => PAPER_NAMES[paper]).join(" and ");

  if (generationState.mode !== "batch") {
    renderPendingResult(generationResultEl, "Working", `Making print sheets for ${papers}…`);
  
    // Every image is read and embedded, so even one bundle shows how far it has got.
    await startRun("/api/jobs/runs/print-sheets", readPrintSheetsPayload());
    return;
  }

  const payload = buildBatchPrintSheetsPayload();
  if (payload.selected_subfolders.length === 0 || !hasValidatedBatchSelection()) {
    renderPendingResult(generationResultEl, "Check bundles", "Check the picked bundles before making print sheets.");
    return;
  }

  renderPendingResult(generationResultEl, "Working", `Making print sheets for ${papers} for ${pluralize(payload.selected_subfolders.length, "bundle")}…`);

  await startRun("/api/jobs/runs/print-sheets-batch", payload);
}

let printUnit = printUnitEl?.value || "in";
printUnitEl?.addEventListener("change", () => {
  convertPrintSpacing(printUnit, printUnitEl.value);
  printUnit = printUnitEl.value;
});

printButton?.addEventListener("click", async () => {
  if (printButton.disabled || !validatePrintSettings()) {
    return;
  }

  await runExclusive(runPrintSheets);
});

generateButton?.addEventListener("click", async () => {
  if (generateButton.disabled) {
    return;
  }

  if (!validateVideoGenerationSettings()) {
    return;
  }

  if (!validateOutputQualitySettings()) {
    return;
  }

  if (!validateSheetSettings()) {
    return;
  }

  if (generationState.mode === "batch") {
    const { availableCount, selectedCount } = getBatchGenerationSelectionDetails();
    if (availableCount === 0) {
      renderPendingResult(generationResultEl, "Scan first", "Scan a folder that has bundle folders inside.");
      updateBatchSelectionStatus();
      return;
    }

    if (selectedCount === 0) {
      renderPendingResult(generationResultEl, "Pick bundles", "Pick at least one bundle, then check it.");
      updateBatchSelectionStatus();
      return;
    }

    if (!generationState.batchValidationReady || !hasValidatedBatchSelection()) {
      renderPendingResult(generationResultEl, "Check bundles", "Check the picked bundles before making images.");
      updateBatchSelectionStatus();
      return;
    }
  }

  await runExclusive(runPageGeneration);
});

async function runPageGeneration() {
  const config = getSelectedGenerationModeConfig();
  renderPendingResult(generationResultEl, "Working", getGenerationStatusMessage());

  if (config.runEndpoint) {
    await startRun(config.runEndpoint, config.payload());
    return;
  }

  const { ok, data: result, errorMessage } = await postJson(config.endpoint, config.payload());
  if (!ok) {
    renderFailedResult(generationResultEl, errorMessage);
    return;
  }

  renderGenerationSummary(result, "sheets");
}

// Long jobs (batches, and upscaling, a second or two an image) run in the
// background on the server, and the page asks after them every second. A run
// Pasteup stops answering about is reported as stopped, never left "Working…".
const RUN_POLL_MS = 1000;
// Asks that fail in a row before giving up on a run: a busy computer can be
// slow to answer once, but a Pasteup that has stopped never answers again.
const RUN_LOST_AFTER_FAILURES = 5;
// The run this tab started, so a reload can still show how it ended.
const RUN_STORAGE_KEY = "pasteup:run";

async function startRun(url, payload) {
  const { ok, data: status, errorMessage } = await postJson(url, payload);
  if (!ok) {
    renderFailedResult(generationResultEl, errorMessage);
    return;
  }

  rememberRun(status.run_id);
  await followRun(status);
}

async function followRun(status) {
  let current = status;
  let failuresInARow = 0;
  renderRunProgress(current);

  while (current.status === "running") {
    await wait(RUN_POLL_MS);
    const answer = await getJson(`/api/jobs/runs/${encodeURIComponent(current.run_id)}`);
    if (answer.ok) {
      failuresInARow = 0;
      current = answer.data;
      renderRunProgress(current);
      continue;
    }

    // Runs live only as long as Pasteup does: one it doesn't know was lost in a restart.
    if (answer.status === 404) {
      forgetRun();
      renderFailedResult(generationResultEl, "Pasteup was restarted while this was running, so it stopped part way. What it finished is in the output folder.");
      return;
    }

    failuresInARow += 1;
    if (failuresInARow >= RUN_LOST_AFTER_FAILURES) {
      renderFailedResult(generationResultEl, "Pasteup stopped answering part way through. If its window was closed, the work stopped with it; what it finished is in the output folder.");
      return;
    }
  }

  forgetRun();
  if (current.status === "done") {
    renderGenerationSummary(current.result, current.kind);
  } else {
    renderFailedResult(generationResultEl, current.error || "The work stopped part way.");
  }
}

// Drawn once per run, after which only its words and bar change. The card is
// a live region, so redrawing all of it every second would have a screen
// reader read it out every second; its headline changes once a bundle, and the
// finer count under the bar is for the eye.
function renderRunProgress(status) {
  let progressEl = generationResultEl.querySelector(".run-progress");
  if (progressEl?.dataset.runId !== status.run_id) {
    renderResultCard(generationResultEl, {
      tone: "neutral",
      badgeLabel: "Working",
      sections: [`
        <div class="run-progress" data-run-id="${escapeHtml(status.run_id)}">
          <progress class="run-progress__bar" aria-label="How far it has got"></progress>
          <p class="run-progress__detail" aria-hidden="true"></p>
        </div>
      `],
    });
    progressEl = generationResultEl.querySelector(".run-progress");
  }

  setTextIfChanged(generationResultEl.querySelector(".result-message"), describeRunHeadline(status));
  const bar = progressEl.querySelector("progress");
  bar.max = Math.max(status.bundles_total, 1);
  bar.value = runAmountDone(status);
  setTextIfChanged(progressEl.querySelector(".run-progress__detail"), describeRunDetail(status));
}

function describeRunHeadline(status) {
  if (!status.bundle_name) {
    return status.batch ? `Starting on ${pluralize(status.bundles_total, "bundle")}…` : "Starting…";
  }

  // Same-size runs say "Saving images into …" as their step.
  const saving = status.kind === "upscale" && String(status.step || "").startsWith("Saving images");
  if (!status.batch) {
    const doing = {
      sheets: "Making preview sheets for",
      cover: "Making a cover for",
      upscale: saving ? "Saving the images in" : "Upscaling the images in",
      print: "Making print sheets for",
    }[status.kind] || "Working on";
    return `${doing} ${status.bundle_name}…`;
  }

  const doing = {
    sheets: "Making sheets for",
    cover: "Making a cover for",
    upscale: saving ? "Saving images for" : "Upscaling",
    print: "Making print sheets for",
  }[status.kind] || "Working on";
  return `${doing} bundle ${status.bundle_number} of ${status.bundles_total}: ${status.bundle_name}`;
}

function describeRunDetail(status) {
  const parts = [];
  // What it is doing now, such as "Saving the sheets in ---Ready---", and how
  // far through that it is.
  if (status.step && status.step_total) {
    parts.push(`${status.step}: ${status.step_done} of ${status.step_total}`);
  } else if (status.step) {
    parts.push(status.step);
  }
  if (status.batch && status.bundle_number) {
    const after = status.bundles_total - status.bundle_number;
    parts.push(after > 0 ? `${pluralize(after, "bundle")} to go after this one` : "The last bundle");
  }
  parts.push(`${formatDuration(status.elapsed_seconds ?? 0)} so far`);
  return parts.join(" · ");
}

// Bundles done, plus the share of the current one, out of bundles_total.
function runAmountDone(status) {
  const ofThisBundle = status.step_total > 0 ? status.step_done / status.step_total : 0;
  return Math.min(status.bundles_done + ofThisBundle, status.bundles_total);
}

function formatDuration(seconds) {
  if (seconds < 60) {
    return `${Math.floor(seconds)}\u00a0s`;
  }
  const minutes = Math.floor(seconds / 60);
  return minutes < 60 ? `${minutes}\u00a0min` : `${Math.floor(minutes / 60)}\u00a0h ${minutes % 60}\u00a0min`;
}

function setTextIfChanged(element, text) {
  if (element && element.textContent !== text) {
    element.textContent = text;
  }
}

function wait(milliseconds) {
  return new Promise((resolve) => setTimeout(resolve, milliseconds));
}

// Session storage is a convenience: without it, a reload still finds a run
// that's going, and only misses the result of one that ended meanwhile.
function rememberRun(runId) {
  try {
    sessionStorage.setItem(RUN_STORAGE_KEY, runId);
  } catch {
    // Storage turned off.
  }
}

function forgetRun() {
  try {
    sessionStorage.removeItem(RUN_STORAGE_KEY);
  } catch {
    // Storage turned off.
  }
}

function rememberedRun() {
  try {
    return sessionStorage.getItem(RUN_STORAGE_KEY);
  } catch {
    return null;
  }
}

// After a reload, or in a second tab, carry on showing a run that's still
// going, and the result of one this tab started that ended in the meantime.
async function resumeRun() {
  const { ok, data: status } = await getJson("/api/jobs/runs/latest");
  if (!ok || (status.status !== "running" && status.run_id !== rememberedRun())) {
    return;
  }

  await runExclusive(() => followRun(status));
}

// The page already names the version it runs. This adds whether a newer one is
// out, once the server has asked; no answer leaves the page as it was.
async function showVersionStatus() {
  const noteEl = document.getElementById("version-note");
  const messageEl = document.getElementById("version-message");
  if (!noteEl || !messageEl) {
    return;
  }

  const { ok, data } = await getJson("/api/jobs/version");
  if (!ok || !data.message) {
    noteEl.dataset.status = "unknown";
    return;
  }

  noteEl.dataset.status = data.status;
  messageEl.textContent = data.message;
}

restoreTheme();
// The status bar, pinned to the top of the window: what the folder check says
// while its card is scrolled out of view, and what "Your files" says (what a
// job is doing now, then how it ended) while that card is. It copies the
// cards rather than being told separately, so it can never say otherwise.
const statusBarEl = document.getElementById("status-bar");
const statusBarFolderButton = document.getElementById("status-bar-folder");
const statusBarFolderBadgeEl = document.getElementById("status-bar-folder-badge");
const statusBarFolderNameEl = document.getElementById("status-bar-folder-name");
const statusBarFolderMessageEl = document.getElementById("status-bar-folder-message");
const statusBarRunEl = document.getElementById("status-bar-run");
const statusBarRunBadgeEl = document.getElementById("status-bar-run-badge");
const statusBarRunHeadlineEl = document.getElementById("status-bar-run-headline");
const statusBarRunDetailEl = document.getElementById("status-bar-run-detail");
const statusBarProgressEl = document.getElementById("status-bar-progress");
const statusBarShowFilesButton = document.getElementById("status-bar-show-files");
// A card counts as in view with this much of it showing below the bar.
const STATUS_BAR_TOP = 72;
const STATUS_BAR_CARD_IN_VIEW = 140;

const statusBarState = {
  // Something new in "Your files" (work going on, or how it ended) that its
  // card hasn't been seen showing.
  filesUnseen: false,
  filesWorking: false,
  // What "Your files" said last: news is a change to it, not a copied path.
  filesSaid: "",
  frame: 0,
};

function copyBadge(fromEl, toEl) {
  const badge = fromEl.querySelector(".result-badge");
  toEl.className = badge ? badge.className : "result-badge result-badge--neutral";
  setTextIfChanged(toEl, badge?.textContent.trim() || "");
  return badge?.textContent.trim() || "";
}

function updateStatusBarFolder() {
  const label = copyBadge(scanResultEl, statusBarFolderBadgeEl);
  const folderPath = generationState.mode === "single" ? readWorkingFolderPath() : readMainInputFolderPath();
  setTextIfChanged(statusBarFolderNameEl, folderPath ? `${fileName(folderPath)}:` : "");
  setTextIfChanged(statusBarFolderMessageEl, scanResultEl.querySelector(".result-message")?.textContent.trim() || "");
  statusBarFolderButton.dataset.empty = String(label === "" || label === "Waiting");
  refreshStatusBar();
}

function updateStatusBarFiles() {
  const label = copyBadge(generationResultEl, statusBarRunBadgeEl);
  const progressEl = generationResultEl.querySelector(".run-progress");
  const headline = generationResultEl.querySelector(".result-message")?.textContent.trim() || "";
  setTextIfChanged(statusBarRunHeadlineEl, headline);
  setTextIfChanged(statusBarRunDetailEl, progressEl?.querySelector(".run-progress__detail")?.textContent || "");
  const bar = progressEl?.querySelector("progress");
  statusBarProgressEl.hidden = !bar;
  if (bar) {
    statusBarProgressEl.max = bar.max;
    statusBarProgressEl.value = bar.value;
  }

  // Nothing made yet is nothing to show; anything else is news until seen.
  statusBarState.filesWorking = label === "Working";
  const said = `${label}\n${headline}`;
  if (said !== statusBarState.filesSaid) {
    statusBarState.filesSaid = said;
    statusBarState.filesUnseen = label !== "" && label !== "Waiting";
  }
  statusBarShowFilesButton.hidden = statusBarState.filesWorking;
  refreshStatusBar();
}

function cardInView(cardEl) {
  const rect = cardEl.getBoundingClientRect();
  const showing = Math.min(rect.bottom, window.innerHeight) - Math.max(rect.top, STATUS_BAR_TOP);
  return showing >= Math.min(STATUS_BAR_CARD_IN_VIEW, rect.height / 2);
}

function refreshStatusBar() {
  if (!statusBarEl) {
    return;
  }
  const scanCard = scanResultEl.closest(".result-panel");
  const filesCard = generationResultEl.closest(".result-panel");
  const filesInView = cardInView(filesCard);
  // A job's outcome, once its card has been seen, is no longer news.
  if (filesInView && !statusBarState.filesWorking) {
    statusBarState.filesUnseen = false;
  }

  statusBarFolderButton.hidden = statusBarFolderButton.dataset.empty !== "false" || cardInView(scanCard);
  statusBarRunEl.hidden = !statusBarState.filesUnseen || filesInView;
  statusBarEl.hidden = statusBarFolderButton.hidden && statusBarRunEl.hidden;
  // Cards that stay in view beside their steps are kept clear of it.
  document.documentElement.style.setProperty("--status-bar-offset", `${statusBarEl.hidden ? 0 : statusBarEl.offsetHeight}px`);
}

function scheduleStatusBarRefresh() {
  if (!statusBarState.frame) {
    statusBarState.frame = requestAnimationFrame(() => {
      statusBarState.frame = 0;
      refreshStatusBar();
    });
  }
}

if (statusBarEl) {
  // Every change to a card: its words, and a progress bar's value.
  const watch = { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ["value", "max", "class"] };
  new MutationObserver(updateStatusBarFolder).observe(scanResultEl, watch);
  new MutationObserver(updateStatusBarFiles).observe(generationResultEl, watch);
  window.addEventListener("scroll", scheduleStatusBarRefresh, { passive: true });
  window.addEventListener("resize", scheduleStatusBarRefresh);
  statusBarFolderButton.addEventListener("click", () => revealResult(scanResultEl));
  statusBarShowFilesButton.addEventListener("click", () => revealResult(generationResultEl));
  updateStatusBarFolder();
  updateStatusBarFiles();
}

updatePreviewVideoControls();
updateBackgroundCleanControls();
updateSheetLayoutControls();
sheetLayoutEl?.addEventListener("change", () => {
  updateSheetLayoutControls();
  refreshScanSheetCounts();
});
imagesPerSheetEl?.addEventListener("change", refreshScanSheetCounts);
hideSubfolderPicker();
applyGenerationMode();
syncDerivedOutputPath();
resumeRun();
showVersionStatus();

inputFolderEl?.addEventListener("input", () => {
  resetSingleFolderSelectionState();
  syncDerivedOutputPath();
  resetScanReadyState();
  resetCoverCollageIncludeList();
});
inputFolderEl?.addEventListener("change", () => {
  resetSingleFolderSelectionState();
  syncDerivedOutputPath();
  resetCoverCollageIncludeList();
});
outputFolderEl?.addEventListener("change", applyChosenOutputFolder);
listingFolderEl?.addEventListener("change", applyChosenListingFolder);
outputFolderEl?.addEventListener("input", updateOpenOutputButton);
