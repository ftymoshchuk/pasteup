import base64
import io
import json
import math
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

from pasteup import __version__
from pasteup.models.schemas import (
    BatchBundleResult,
    BatchCoverCollageGenerationRequest,
    BatchCoverCollageGenerationResponse,
    BatchCoverCollageResult,
    BatchGenerationRequest,
    BatchGenerationResponse,
    BatchPrintSheetsRequest,
    BatchPrintSheetsResponse,
    BatchPrintSheetsResult,
    BatchUpscaleRequest,
    BatchUpscaleResponse,
    BatchUpscaleResult,
    BrowseFolderRequest,
    BrowseFolderResponse,
    CoverCollageGenerationRequest,
    CoverCollageResponse,
    CoverPreviewResponse,
    CoverTitleOptions,
    FontListResponse,
    FontOption,
    GenerationRequest,
    GenerationResponse,
    ImageSizes,
    OpenFolderRequest,
    OpenFolderResponse,
    PickFolderRequest,
    PickFolderResponse,
    PrintSheetsFile,
    PrintSheetsOptions,
    PrintSheetsRequest,
    PrintSheetsResponse,
    RunStatus,
    ScanRequest,
    ScanResponse,
    SelectedBatchFolderScanResult,
    SelectedBatchFolderValidationRequest,
    SelectedBatchFolderValidationResponse,
    UpscaleRequest,
    UpscaleResponse,
)
from pasteup.services.cover_collage import CoverCollageSummary, compose_cover_collage
from pasteup.services.cover_title import CoverTitle, count_line, title_from_folder_name
from pasteup.services.fonts import DEFAULT_TEXT_FONT, DEFAULT_TITLE_FONT, find_font, list_fonts
from mullion import DEFAULT_TOLERANCE, BackgroundCleanMode
from PIL import Image
from pasteup.services.exporter import export_pages
from pasteup.services.folder_browser import browse_folder
from pasteup.services.folder_opener import open_folder
from pasteup.services.folder_picker import pick_folder
from mullion import (
    DEFAULT_DPI,
    PageGeometry,
    WatermarkStyle,
    resolve_page_geometry,
    watermark,
)
from pasteup.services.folder_scanner import (
    find_bundle_images,
    is_generated_output_folder,
    list_bundle_folders,
    list_format_folders,
    list_supported_image_paths,
    resolve_folder_path,
    scan_folder,
)
from pasteup.services.grid_composer import compose_image_grids
from pasteup.services.print_sheets import make_print_sheets
from pasteup.services.runs import NO_PROGRESS, Progress, RunAlreadyGoing, RunKind, runs
from pasteup.services.showcase import DEFAULT_IMAGES_PER_PAGE, compose_showcase
from pasteup.services.image_facts import summarize_image_facts
from pasteup.services.upscaler import BOTH_FORMATS, upscale_format_folders, upscale_images
from pasteup.services.update_check import check_version
from pasteup.services.video_exporter import build_preview_video

router = APIRouter(prefix="/jobs", tags=["jobs"])

# Every page of a run is composed in memory, as RGB, before any is exported.
# 100 megapixels (~300 MB a page) still covers a 24x36in poster at 300 DPI; past
# it, a typo or a unit mix-up asks for tens of gigabytes and kills the process.
MAX_PAGE_MEGAPIXELS = 100

# The seller's mark on sheets and covers. Dark type over a pale halo reads on a
# white sheet and on a busy cover alike; sized against the page's shorter side,
# so a small cover preview shows it as the saved cover will.
WATERMARK_STYLE = WatermarkStyle(
    type_scale=0.03,
    min_type_px=12,
    max_type_px=240,
    margin_scale=0.025,
    color=(45, 45, 45),
    opacity=150,
    shadow_color=(255, 255, 255),
    shadow_opacity=150,
)


@dataclass(frozen=True, slots=True)
class _OutputOptions:
    """The print/cleanup options a page-producing request carries.

    Threaded as one object so adding a sixth option later does not mean editing
    four call chains — the drift this codebase is otherwise prone to.
    """

    dpi: int = DEFAULT_DPI
    page_unit: str = "px"
    background_clean_mode: BackgroundCleanMode = BackgroundCleanMode.OFF
    background_tolerance: int = DEFAULT_TOLERANCE
    background_feather: int = 1
    watermark: str = ""

    @classmethod
    def from_payload(cls, payload) -> "_OutputOptions":
        return cls(
            dpi=getattr(payload, "dpi", DEFAULT_DPI),
            page_unit=getattr(payload, "page_unit", "px"),
            background_clean_mode=getattr(
                payload, "background_clean_mode", BackgroundCleanMode.OFF
            ),
            background_tolerance=getattr(payload, "background_tolerance", DEFAULT_TOLERANCE),
            background_feather=getattr(payload, "background_feather", 1),
            watermark=getattr(payload, "watermark", ""),
        )

    def marked(self, pages: list[Image.Image]) -> list[Image.Image]:
        """``pages`` with the watermark in their bottom right corner, if there is one."""
        if not self.watermark:
            return pages
        return [watermark(page, self.watermark, style=WATERMARK_STYLE).convert(page.mode) for page in pages]

    def geometry(self, *, page_width: float, page_height: float) -> PageGeometry:
        if not (math.isfinite(page_width) and math.isfinite(page_height)):
            raise ValueError("Page width and height must be finite numbers.")

        geometry = resolve_page_geometry(
            page_width=page_width,
            page_height=page_height,
            unit=self.page_unit,
            dpi=self.dpi,
        )
        megapixels = geometry.width_px * geometry.height_px / 1_000_000
        if megapixels > MAX_PAGE_MEGAPIXELS:
            raise ValueError(
                f"Page is {geometry.width_px}x{geometry.height_px}px ({megapixels:,.0f} MP); "
                f"the limit is {MAX_PAGE_MEGAPIXELS} MP. Reduce the page size or DPI."
            )
        return geometry


@router.get("/health")
def health_check() -> dict[str, str]:
    # "app" lets `pasteup` tell a running Pasteup from another program on its port.
    return {"status": "ok", "app": "pasteup", "version": __version__}


@router.get("/version")
def version_check() -> dict[str, str | None]:
    # Asked by the page after it has loaded, never while it renders: the answer
    # may take a few seconds to come from PyPI, or not come at all.
    return check_version().as_dict()


@router.post("/scan-folder", response_model=ScanResponse)
def scan_folder_job(payload: ScanRequest) -> ScanResponse:
    try:
        scan_result = scan_folder(
            payload.folder_path,
            leave_out=Path(payload.output_folder_path) if payload.output_folder_path else None,
            measure=True,
        )
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail="Invalid folder path.") from exc
    except OSError as exc:
        return ScanResponse(
            valid=False,
            image_count=0,
            sample_files=[],
            estimated_pages=0,
            available_subfolders=[],
            message=f"Unable to access folder: {exc}",
    )

    suggestions = {}
    if scan_result["valid"]:
        # What a cover's title panel says unless the seller changes it (services/cover_title.py).
        suggestions = {
            "suggested_title": title_from_folder_name(resolve_folder_path(payload.folder_path).name),
            "suggested_count": count_line(int(scan_result["image_count"])),
        }
    return ScanResponse(
        **{**scan_result, "image_sizes": ImageSizes.from_summary(scan_result["image_sizes"]), **suggestions}
    )


@router.post("/browse-folder", response_model=BrowseFolderResponse)
def browse_folder_job(payload: BrowseFolderRequest) -> BrowseFolderResponse:
    return BrowseFolderResponse(**browse_folder(payload.folder_path))


# A plain def, so the wait for the window is spent on a worker thread and the
# rest of the app keeps answering meanwhile.
@router.post("/pick-folder", response_model=PickFolderResponse)
def pick_folder_job(payload: PickFolderRequest, request: Request) -> PickFolderResponse:
    """Open this computer's own folder window, and answer once it closes."""
    client_host = request.client.host if request.client else None
    return PickFolderResponse(**pick_folder(payload.start_path, payload.title, client_host=client_host))


@router.post("/open-folder", response_model=OpenFolderResponse)
def open_folder_job(payload: OpenFolderRequest, request: Request) -> OpenFolderResponse:
    """Show a folder in Finder, File Explorer or the desktop's file manager."""
    client_host = request.client.host if request.client else None
    return OpenFolderResponse(**open_folder(payload.folder_path, client_host=client_host))


@router.post("/scan-selected-batch-folders", response_model=SelectedBatchFolderValidationResponse)
def scan_selected_batch_folders_job(
    payload: SelectedBatchFolderValidationRequest,
) -> SelectedBatchFolderValidationResponse:
    parent_folder = resolve_folder_path(payload.parent_folder_path)

    if not parent_folder.exists() or not parent_folder.is_dir():
        raise HTTPException(status_code=400, detail=f"Invalid parent folder: {parent_folder}")

    discovered_bundle_folders = list_bundle_folders(parent_folder)
    bundle_folder_lookup = {str(path): path for path in discovered_bundle_folders}
    selected_bundle_folders = _resolve_selected_bundle_folders(
        parent_folder=parent_folder,
        selected_subfolders=payload.selected_subfolders,
        bundle_folder_lookup=bundle_folder_lookup,
    )

    scanned_folders: list[SelectedBatchFolderScanResult] = []
    skipped_folders: list[SelectedBatchFolderScanResult] = []

    for selected_folder in selected_bundle_folders:
        scan_result = scan_folder(str(selected_folder))
        folder_result = SelectedBatchFolderScanResult(
            display_name=selected_folder.name,
            full_path=str(selected_folder),
            valid=bool(scan_result["valid"]),
            image_count=int(scan_result["image_count"]),
            sample_files=list(scan_result["sample_files"]),
            estimated_pages=int(scan_result["estimated_pages"]),
            message=str(scan_result["message"]),
        )

        if folder_result.valid:
            scanned_folders.append(folder_result)
        else:
            skipped_folders.append(folder_result)

    selected_folders = len(selected_bundle_folders)
    valid_selected_folders = len(scanned_folders)
    invalid_selected_folders = len(skipped_folders)

    return SelectedBatchFolderValidationResponse(
        parent_folder_path=str(parent_folder),
        selected_folders=selected_folders,
        valid_selected_folders=valid_selected_folders,
        invalid_selected_folders=invalid_selected_folders,
        scanned_folders=scanned_folders,
        skipped_folders=skipped_folders,
        message=(
            f"Validated {valid_selected_folders} of {selected_folders} selected folder(s). "
            f"Skipped {invalid_selected_folders} folder(s)."
        ),
    )


@router.post("/generate", response_model=GenerationResponse)
def generate_job(payload: GenerationRequest):
    return _sheets_for_request(payload)


def _sheets_for_request(payload: GenerationRequest, progress: Progress = NO_PROGRESS):
    return _generate_for_single_folder(
        folder_path=payload.folder_path,
        output_path=payload.output_path,
        page_width=payload.page_width,
        page_height=payload.page_height,
        margin=payload.margin,
        gap=payload.gap,
        export_format=payload.format,
        create_video=payload.create_video,
        video_duration_seconds=payload.video_duration_seconds,
        video_transition=payload.video_transition,
        video_filename=payload.video_filename,
        include_partial_page=payload.include_partial_page,
        layout=payload.layout,
        images_per_page=payload.images_per_page,
        options=_OutputOptions.from_payload(payload),
        progress=progress,
    )


@router.post("/generate-cover-collage", response_model=CoverCollageResponse)
def generate_cover_collage_job(payload: CoverCollageGenerationRequest) -> CoverCollageResponse:
    return _cover_for_request(payload)


def _cover_for_request(payload: CoverCollageGenerationRequest, progress: Progress = NO_PROGRESS) -> CoverCollageResponse:
    response = _generate_cover_collage_for_single_folder(
        folder_path=payload.folder_path,
        output_path=payload.output_path,
        page_width=payload.page_width,
        page_height=payload.page_height,
        export_format=payload.format,
        collage_template=payload.collage_template,
        image_fit=payload.image_fit,
        selected_cover_images=payload.selected_cover_images,
        options=_OutputOptions.from_payload(payload),
        cover_title=payload.cover_title,
        seed=payload.seed,
        progress=progress,
    )
    if isinstance(response, JSONResponse):
        content = json.loads(response.body.decode("utf-8"))
        raise HTTPException(status_code=response.status_code, detail=content.get("message", "Unable to generate cover collage."))
    return response


# The preview's longest side: enough to read the title and judge the font, and
# quick to draw again as the seller types.
COVER_PREVIEW_SIDE = 900


@router.post("/preview-cover-collage", response_model=CoverPreviewResponse)
def preview_cover_collage_job(payload: CoverCollageGenerationRequest) -> CoverPreviewResponse:
    """The cover the same request would save, drawn small, and the seed to save exactly it."""
    composed = _compose_cover_for_folder(
        folder_path=payload.folder_path,
        page_width=payload.page_width,
        page_height=payload.page_height,
        collage_template=payload.collage_template,
        image_fit=payload.image_fit,
        selected_cover_images=payload.selected_cover_images,
        options=_OutputOptions.from_payload(payload),
        cover_title=payload.cover_title,
        seed=payload.seed,
        longest_side=COVER_PREVIEW_SIDE,
    )
    if isinstance(composed, JSONResponse):
        content = json.loads(composed.body.decode("utf-8"))
        raise HTTPException(status_code=composed.status_code, detail=content.get("message", "Unable to preview the cover."))
    if not composed.pages:
        raise HTTPException(status_code=400, detail=composed.summary.user_message)
    cover = composed.pages[0].convert("RGB")
    buffer = io.BytesIO()
    cover.save(buffer, format="JPEG", quality=85)
    return CoverPreviewResponse(
        image="data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode("ascii"),
        width=cover.width,
        height=cover.height,
        seed=composed.seed,
        total_images=composed.summary.total_images_placed,
        message=composed.summary.user_message,
    )


@router.get("/fonts", response_model=FontListResponse)
def list_fonts_job() -> FontListResponse:
    """The fonts a cover's title can use: Pasteup's own, then those installed here."""
    return FontListResponse(
        fonts=[FontOption(id=font.id, name=font.name, source=font.source) for font in list_fonts()],
        default_title_font=DEFAULT_TITLE_FONT,
        default_text_font=DEFAULT_TEXT_FONT,
    )




@router.post("/generate-cover-collage-batch", response_model=BatchCoverCollageGenerationResponse)
def generate_cover_collage_batch_job(
    payload: BatchCoverCollageGenerationRequest,
) -> BatchCoverCollageGenerationResponse:
    return _make_covers_for_bundles(payload, _plan_batch(payload))


@router.post("/generate-all-folders", response_model=BatchGenerationResponse)
def generate_all_folders_job(payload: BatchGenerationRequest) -> BatchGenerationResponse:
    return _make_sheets_for_bundles(payload, _plan_batch(payload))


@router.post("/upscale-images", response_model=UpscaleResponse)
def upscale_images_job(payload: UpscaleRequest) -> UpscaleResponse:
    try:
        return _upscale_single_folder(
            folder_path=payload.folder_path,
            output_path=payload.output_path,
            scale=payload.scale,
            save_as=payload.save_as,
            dpi=payload.dpi,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/upscale-images-batch", response_model=BatchUpscaleResponse)
def upscale_images_batch_job(payload: BatchUpscaleRequest) -> BatchUpscaleResponse:
    return _upscale_bundles(payload, _plan_batch(payload))


@router.post("/print-sheets", response_model=PrintSheetsResponse)
def print_sheets_job(payload: PrintSheetsRequest) -> PrintSheetsResponse:
    """A printable PDF per paper size of one bundle's images, each at its real size."""
    try:
        return _print_sheets_for_folder(payload, folder_path=payload.folder_path, output_path=payload.output_path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/print-sheets-batch", response_model=BatchPrintSheetsResponse)
def print_sheets_batch_job(payload: BatchPrintSheetsRequest) -> BatchPrintSheetsResponse:
    return _print_sheets_for_bundles(payload, _plan_batch(payload))


# The same jobs, started in the background so the page can show progress (see
# services/runs.py). Each takes the request its counterpart above takes and
# checks it the same way before starting, so a bad request is still a 400.
# Once a run is done, its `result` is what the counterpart would have answered.


@router.post("/runs/generate", status_code=202, response_model=RunStatus)
def start_sheets_for_one_bundle(payload: GenerationRequest) -> RunStatus:
    """One bundle's sheets, and its video, which can take a minute: progress names each step."""
    _check_bundle_folder(payload.folder_path)

    def work(progress: Progress) -> GenerationResponse:
        progress.bundle(1, resolve_folder_path(payload.folder_path).name)
        return _answer_or_raise(_sheets_for_request(payload, progress))

    return _start_run("sheets", None, work)


@router.post("/runs/generate-cover-collage", status_code=202, response_model=RunStatus)
def start_cover_for_one_bundle(payload: CoverCollageGenerationRequest) -> RunStatus:
    """One bundle's cover, as Make cover saves it."""
    _check_bundle_folder(payload.folder_path)

    def work(progress: Progress) -> CoverCollageResponse:
        progress.bundle(1, resolve_folder_path(payload.folder_path).name)
        return _cover_for_request(payload, progress)

    return _start_run("cover", None, work)


def _check_bundle_folder(folder_path: str) -> None:
    """A 400 before a run starts, for a folder with no images to make anything from."""
    scan_result = scan_folder(folder_path)
    if not scan_result["valid"]:
        raise HTTPException(status_code=400, detail=str(scan_result["message"]))


def _answer_or_raise(response):
    """A job's answer, or its error as the HTTPException a run reports."""
    if isinstance(response, JSONResponse):
        content = json.loads(response.body.decode("utf-8"))
        raise HTTPException(status_code=response.status_code, detail=content.get("message", "Unable to make the images."))
    return response


@router.post("/runs/generate-all-folders", status_code=202, response_model=RunStatus)
def start_sheets_for_bundles(payload: BatchGenerationRequest) -> RunStatus:
    plan = _plan_batch(payload)
    return _start_run("sheets", plan, lambda progress: _make_sheets_for_bundles(payload, plan, progress))


@router.post("/runs/generate-cover-collage-batch", status_code=202, response_model=RunStatus)
def start_covers_for_bundles(payload: BatchCoverCollageGenerationRequest) -> RunStatus:
    plan = _plan_batch(payload)
    return _start_run("cover", plan, lambda progress: _make_covers_for_bundles(payload, plan, progress))


@router.post("/runs/upscale-images-batch", status_code=202, response_model=RunStatus)
def start_upscaling_bundles(payload: BatchUpscaleRequest) -> RunStatus:
    plan = _plan_batch(payload)
    return _start_run("upscale", plan, lambda progress: _upscale_bundles(payload, plan, progress))


@router.post("/runs/print-sheets", status_code=202, response_model=RunStatus)
def start_print_sheets(payload: PrintSheetsRequest) -> RunStatus:
    """One bundle: every image is read, sized and embedded, so progress counts them."""
    # Checked before starting, so a folder that won't do is still a 400.
    try:
        _print_sheet_images(payload.folder_path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    def work(progress: Progress) -> PrintSheetsResponse:
        progress.bundle(1, resolve_folder_path(payload.folder_path).name)
        try:
            return _print_sheets_for_folder(
                payload, folder_path=payload.folder_path, output_path=payload.output_path, progress=progress
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    return _start_run("print", None, work)


@router.post("/runs/print-sheets-batch", status_code=202, response_model=RunStatus)
def start_print_sheets_for_bundles(payload: BatchPrintSheetsRequest) -> RunStatus:
    plan = _plan_batch(payload)
    return _start_run("print", plan, lambda progress: _print_sheets_for_bundles(payload, plan, progress))


@router.post("/runs/upscale-images", status_code=202, response_model=RunStatus)
def start_upscaling_one_bundle(payload: UpscaleRequest) -> RunStatus:
    """One bundle, which at 4x can take minutes too: progress counts its images."""
    try:
        sources = _upscale_sources(payload.folder_path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    def work(progress: Progress) -> UpscaleResponse:
        progress.bundle(1, resolve_folder_path(payload.folder_path).name)
        try:
            return _upscale_single_folder(
                folder_path=payload.folder_path,
                output_path=payload.output_path,
                scale=payload.scale,
                save_as=payload.save_as,
                dpi=payload.dpi,
                sources=sources,
                progress=progress,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    return _start_run("upscale", None, work)


@router.get(
    "/runs/latest",
    response_model=RunStatus,
    responses={204: {"description": "Nothing has been started since Pasteup started."}},
)
def latest_run() -> RunStatus | Response:
    """The run started last: the one going, if any. The page asks on loading, so
    a reload while a batch runs goes back to showing its progress."""
    run = runs.latest()
    if run is None:
        # Not a 404: the page asks on every load, and browsers log a 404 as an error.
        return Response(status_code=204)
    return RunStatus(**run.snapshot())


@router.get("/runs/{run_id}", response_model=RunStatus)
def run_status(run_id: str) -> RunStatus:
    run = runs.get(run_id)
    if run is None:
        raise HTTPException(
            status_code=404,
            detail=(
                "Pasteup has no record of this run. Runs are forgotten when Pasteup stops, "
                "so if it was restarted, this one stopped part way."
            ),
        )
    return RunStatus(**run.snapshot())


@dataclass(frozen=True, slots=True)
class _BatchPlan:
    """The bundles a batch request picked, checked before any work starts."""

    created_root: Path
    detected_bundles: list[Path]
    bundles: list[Path]


def _plan_batch(
    payload: BatchGenerationRequest | BatchCoverCollageGenerationRequest | BatchUpscaleRequest | BatchPrintSheetsRequest,
) -> _BatchPlan:
    """Raises HTTPException (400) for a parent that isn't a folder, or a pick
    that isn't one of its bundles. No pick at all means every bundle."""
    parent_folder = resolve_folder_path(payload.parent_folder_path)
    created_root = Path(payload.created_output_root_path).expanduser()

    if not parent_folder.exists() or not parent_folder.is_dir():
        raise HTTPException(status_code=400, detail=f"Invalid parent folder: {parent_folder}")

    # The output folder can sit inside the parent, as "-Done-" does; it is no bundle.
    detected_bundles = list_bundle_folders(parent_folder, leave_out=created_root)
    if payload.selected_subfolders is None:
        bundles = detected_bundles
    else:
        bundles = _resolve_selected_bundle_folders(
            parent_folder=parent_folder,
            selected_subfolders=payload.selected_subfolders,
            bundle_folder_lookup={str(path): path for path in detected_bundles},
        )
    return _BatchPlan(created_root=created_root, detected_bundles=detected_bundles, bundles=bundles)


def _start_run(kind: RunKind, plan: _BatchPlan | None, work: Callable[[Progress], BaseModel]) -> RunStatus:
    """Start ``work`` in the background: for each bundle of ``plan``, or for
    the one bundle a single-folder request names when there is no plan."""
    try:
        run = runs.start(
            kind=kind,
            batch=plan is not None,
            bundles_total=len(plan.bundles) if plan is not None else 1,
            work=work,
        )
    except RunAlreadyGoing as exc:
        going = exc.run.snapshot()
        where = f", bundle {going['bundle_number']} of {going['bundles_total']}" if going["batch"] and going["bundle_number"] else ""
        raise HTTPException(
            status_code=409,
            detail=f"Pasteup is still making {_RUN_OUTPUTS[going['kind']]}{where}. Try again once it has finished.",
        ) from exc
    return RunStatus(**run.snapshot())


_RUN_OUTPUTS: dict[str, str] = {
    "sheets": "preview sheets",
    "cover": "covers",
    "upscale": "upscaled images",
    "print": "print sheets",
}


def _make_covers_for_bundles(
    payload: BatchCoverCollageGenerationRequest,
    plan: _BatchPlan,
    progress: Progress = NO_PROGRESS,
) -> BatchCoverCollageGenerationResponse:
    total_detected_folders = len(plan.detected_bundles)
    selected_folders = len(plan.bundles)

    bundle_results: list[BatchCoverCollageResult] = []
    for number, bundle_folder in enumerate(plan.bundles, start=1):
        progress.bundle(number, bundle_folder.name)
        bundle_results.append(
            _generate_cover_collage_batch_result(
                bundle_folder=bundle_folder,
                created_root=plan.created_root,
                page_width=payload.page_width,
                page_height=payload.page_height,
                export_format=payload.format,
                collage_template=payload.collage_template,
                image_fit=payload.image_fit,
                options=_OutputOptions.from_payload(payload),
                cover_title=payload.cover_title,
                seed=payload.seed,
                progress=progress,
            )
        )
    generated_folders = sum(1 for result in bundle_results if result.success and result.pages_generated > 0)

    return BatchCoverCollageGenerationResponse(
        success=True,
        processed_folders=selected_folders,
        generated_folders=generated_folders,
        total_detected_folders=total_detected_folders,
        selected_folders=selected_folders,
        bundle_results=bundle_results,
        created_output_root_path=str(plan.created_root),
        message=(
            f"Detected {total_detected_folders} eligible folder(s) under the parent. "
            f"Processed {selected_folders} selected folder(s). "
            f"Generated cover collages for {generated_folders} folder(s)."
        ),
    )


def _make_sheets_for_bundles(
    payload: BatchGenerationRequest,
    plan: _BatchPlan,
    progress: Progress = NO_PROGRESS,
) -> BatchGenerationResponse:
    created_root = plan.created_root
    total_detected_folders = len(plan.detected_bundles)
    selected_folders = len(plan.bundles)

    bundle_results: list[BatchBundleResult] = []
    generated_folders = 0

    for number, bundle_folder in enumerate(plan.bundles, start=1):
        progress.bundle(number, bundle_folder.name)
        bundle_output = _build_batch_bundle_output_path(
            created_root=created_root,
            bundle_folder=bundle_folder,
        )
        generation_response = _generate_for_single_folder(
            folder_path=str(bundle_folder),
            output_path=str(bundle_output),
            page_width=payload.page_width,
            page_height=payload.page_height,
            margin=payload.margin,
            gap=payload.gap,
            export_format=payload.format,
            create_video=payload.create_video,
            video_duration_seconds=payload.video_duration_seconds,
            video_transition=payload.video_transition,
            video_filename=payload.video_filename,
            include_partial_page=payload.include_partial_page,
            layout=payload.layout,
            images_per_page=payload.images_per_page,
            options=_OutputOptions.from_payload(payload),
            progress=progress,
        )

        if isinstance(generation_response, JSONResponse):
            content = json.loads(generation_response.body.decode("utf-8"))
            bundle_results.append(
                BatchBundleResult(
                    folder_name=bundle_folder.name,
                    success=False,
                    pages_generated=0,
                    total_images=0,
                    output_path=str(bundle_output),
                    video_file=None,
                    video_created=False,
                    message=str(content.get("message", "Unable to generate folder.")),
                )
            )
            continue

        if generation_response.pages_generated > 0:
            generated_folders += 1

        bundle_results.append(
            BatchBundleResult(
                folder_name=bundle_folder.name,
                success=generation_response.success,
                pages_generated=generation_response.pages_generated,
                total_images=generation_response.total_images,
                output_path=generation_response.output_path,
                video_file=generation_response.video_file,
                video_created=generation_response.video_created,
                message=generation_response.message,
            )
        )

    return BatchGenerationResponse(
        success=True,
        processed_folders=selected_folders,
        generated_folders=generated_folders,
        total_detected_folders=total_detected_folders,
        selected_folders=selected_folders,
        bundle_results=bundle_results,
        created_output_root_path=str(created_root),
        message=(
            f"Detected {total_detected_folders} eligible folder(s) under the parent. "
            f"Processed {selected_folders} selected folder(s). "
            f"Generated collage pages for {generated_folders} folder(s)."
        ),
    )


def _print_sheet_images(folder_path: str) -> list[str]:
    """The images a bundle's print sheets show: those the folder check counts.

    Raises ValueError, with a message for the user, when there are none.
    """
    try:
        scan_result = scan_folder(folder_path)
    except (TypeError, ValueError) as exc:
        raise ValueError("Invalid folder path.") from exc
    except OSError as exc:
        raise ValueError(f"Unable to access folder: {exc}") from exc
    if not scan_result["valid"]:
        raise ValueError(str(scan_result["message"]))
    return [str(path) for path in find_bundle_images(resolve_folder_path(folder_path)).paths]


def _print_sheets_for_folder(
    payload: PrintSheetsOptions,
    *,
    folder_path: str,
    output_path: str,
    progress: Progress = NO_PROGRESS,
) -> PrintSheetsResponse:
    """Raises ValueError, with a message for the user, when the folder has no
    images, the margin leaves no room or the PDFs can't be saved."""
    image_paths = _print_sheet_images(folder_path)
    options = _OutputOptions.from_payload(payload)
    output_folder = Path(output_path).expanduser()
    try:
        summary = make_print_sheets(
            image_paths,
            output_folder,
            papers=payload.papers,
            margin=payload.margin_points(),
            gap=payload.gap_points(),
            dpi=payload.dpi,
            cut_lines=payload.cut_lines,
            print_note=payload.print_note,
            title=title_from_folder_name(resolve_folder_path(folder_path).name),
            producer=f"Pasteup {__version__}",
            background_clean_mode=options.background_clean_mode,
            background_tolerance=options.background_tolerance,
            background_feather=options.background_feather,
            report=lambda done, total: progress.step(f"Placing images on the PDF pages in {output_folder.name}", done, total),
        )
    except OSError as exc:
        raise ValueError(f"Couldn't save the PDFs: {exc}") from exc

    pdfs = [
        PrintSheetsFile(
            paper=sheet.paper.key,
            paper_name=sheet.paper.name,
            file=sheet.path,
            pages=sheet.pages,
            file_size=sheet.file_size,
            turned_files=sheet.turned_files,
            shrunk_files=sheet.shrunk_files,
        )
        for sheet in summary.files
    ]
    return PrintSheetsResponse(
        success=bool(pdfs),
        total_images=summary.images_placed,
        output_path=str(output_folder),
        output_files=[pdf.file for pdf in pdfs],
        pdfs=pdfs,
        images_skipped=len(summary.skipped_files),
        skipped_files=summary.skipped_files,
        no_dpi_files=summary.no_dpi_files if payload.dpi is None else [],
        dpi=payload.dpi,
        backgrounds_cleaned=summary.backgrounds_cleaned,
        message=summary.user_message,
    )


def _print_sheets_for_bundles(
    payload: BatchPrintSheetsRequest,
    plan: _BatchPlan,
    progress: Progress = NO_PROGRESS,
) -> BatchPrintSheetsResponse:
    bundle_results: list[BatchPrintSheetsResult] = []
    for number, bundle_folder in enumerate(plan.bundles, start=1):
        progress.bundle(number, bundle_folder.name)
        bundle_output = _build_batch_bundle_output_path(created_root=plan.created_root, bundle_folder=bundle_folder)
        try:
            response = _print_sheets_for_folder(
                payload, folder_path=str(bundle_folder), output_path=str(bundle_output), progress=progress
            )
        except ValueError as exc:
            bundle_results.append(
                BatchPrintSheetsResult(
                    folder_name=bundle_folder.name,
                    success=False,
                    total_images=0,
                    output_path=str(bundle_output),
                    message=str(exc),
                )
            )
            continue
        bundle_results.append(
            BatchPrintSheetsResult(
                folder_name=bundle_folder.name,
                success=response.success,
                total_images=response.total_images,
                output_path=response.output_path,
                output_files=response.output_files,
                pdfs=response.pdfs,
                images_skipped=response.images_skipped,
                message=response.message,
            )
        )
    generated_folders = sum(1 for result in bundle_results if result.success)

    return BatchPrintSheetsResponse(
        success=True,
        processed_folders=len(plan.bundles),
        generated_folders=generated_folders,
        total_detected_folders=len(plan.detected_bundles),
        selected_folders=len(plan.bundles),
        bundle_results=bundle_results,
        created_output_root_path=str(plan.created_root),
        message=(
            f"Detected {len(plan.detected_bundles)} eligible folder(s) under the parent. "
            f"Processed {len(plan.bundles)} selected folder(s). "
            f"Made print sheets for {generated_folders} folder(s)."
        ),
    )


def _upscale_bundles(
    payload: BatchUpscaleRequest,
    plan: _BatchPlan,
    progress: Progress = NO_PROGRESS,
) -> BatchUpscaleResponse:
    bundle_results: list[BatchUpscaleResult] = []
    for number, bundle_folder in enumerate(plan.bundles, start=1):
        progress.bundle(number, bundle_folder.name)
        bundle_results.append(
            _upscale_batch_result(
                bundle_folder=bundle_folder,
                created_root=plan.created_root,
                scale=payload.scale,
                save_as=payload.save_as,
                dpi=payload.dpi,
                progress=progress,
            )
        )
    generated_folders = sum(1 for result in bundle_results if result.total_images > 0)

    return BatchUpscaleResponse(
        success=True,
        scale=payload.scale,
        save_as=payload.save_as,
        processed_folders=len(plan.bundles),
        generated_folders=generated_folders,
        total_detected_folders=len(plan.detected_bundles),
        selected_folders=len(plan.bundles),
        bundle_results=bundle_results,
        created_output_root_path=str(plan.created_root),
        dpi=payload.dpi,
        image_sizes=ImageSizes.merged([result.image_sizes for result in bundle_results]),
        message=(
            f"Detected {len(plan.detected_bundles)} eligible folder(s) under the parent. "
            f"Processed {len(plan.bundles)} selected folder(s). "
            f"{'Saved' if payload.scale == 1 else 'Upscaled'} images for {generated_folders} folder(s)."
        ),
    )


@dataclass(frozen=True, slots=True)
class _UpscaleSources:
    """A bundle's images to upscale: loose, or by format folder."""

    loose: list[Path]
    by_format: dict[str, list[Path]]
    # Format folders holding images that are left out because images are loose
    # beside them: the loose ones are used, never both.
    skipped_folders: list[str] = field(default_factory=list)

    @property
    def skipped_folders_note(self) -> str:
        if not self.skipped_folders:
            return ""
        names = " and ".join(self.skipped_folders) if len(self.skipped_folders) < 3 else ", ".join(self.skipped_folders)
        return (
            f"Left out the images in {names}: this bundle has images loose in its folder, so only those "
            "were upscaled. To upscale the folders' images, move the loose ones out."
        )


def _upscale_sources(folder_path: str) -> _UpscaleSources:
    """The images to upscale in ``folder_path``: those loose in it, each to
    be saved as PNG and JPG, or else those of every format folder, each to be
    saved in its folder's format.

    Raises ValueError, with a message for the user, when there are none.
    """
    try:
        scan_result = scan_folder(folder_path)
        if not scan_result["valid"]:
            raise ValueError(str(scan_result["message"]))
        folder = resolve_folder_path(folder_path)
        loose = list_supported_image_paths(folder)
        if loose:
            skipped = [
                format_folder.name
                for folders in list_format_folders(folder).values()
                for format_folder in folders
                if list_supported_image_paths(format_folder)
            ]
            return _UpscaleSources(loose=loose, by_format={}, skipped_folders=skipped)
        return _UpscaleSources(
            loose=[],
            by_format={
                image_format: [path for format_folder in folders for path in list_supported_image_paths(format_folder)]
                for image_format, folders in list_format_folders(folder).items()
            },
        )
    except OSError as exc:
        raise ValueError(f"Unable to access folder: {exc}") from exc


def _upscale_single_folder(
    *,
    folder_path: str,
    output_path: str,
    scale: int,
    dpi: int | None,
    save_as: str = "both",
    sources: _UpscaleSources | None = None,
    progress: Progress = NO_PROGRESS,
) -> UpscaleResponse:
    """Upscale one bundle's images, or ``sources`` when already listed, into
    ``output_path``/PNG and /JPG, or only the one ``save_as`` names. At scale 1
    they keep their size, and only their format changes.

    Raises ValueError, with a message for the user, when there is nothing to
    upscale or the files can't be saved.
    """
    if sources is None:
        sources = _upscale_sources(folder_path)

    output_dir = Path(output_path).expanduser()
    # Where they go, as the files are sorted into folders by format.
    folders = {"both": "the PNG and JPG folders", "png": "the PNG folder", "jpg": "the JPG folder"}[save_as]
    step = f"Upscaling images {scale}x into {folders}" if scale > 1 else f"Saving images into {folders}"
    options = {
        "scale": scale,
        "dpi": dpi,
        "report": lambda done, total: progress.step(step, done, total),
    }
    try:
        if sources.by_format and save_as == "both":
            summary = upscale_format_folders(sources.by_format, output_dir, **options)
        elif sources.by_format:
            # One format from a bundle with format folders: from its folder of
            # that format, or else from the others.
            paths = sources.by_format.get(save_as) or [
                path for folder_paths in sources.by_format.values() for path in folder_paths
            ]
            summary = upscale_images(paths, output_dir, formats=(save_as,), **options)
        else:
            formats = BOTH_FORMATS if save_as == "both" else (save_as,)
            summary = upscale_images(sources.loose, output_dir, formats=formats, **options)
    except OSError as exc:
        raise ValueError(f"Couldn't save the images: {exc}") from exc

    return UpscaleResponse(
        success=bool(summary.upscaled),
        scale=scale,
        save_as=save_as,
        total_images=len(summary.upscaled),
        own_format=summary.own_format,
        output_path=str(summary.output_dir),
        # Blank for a format with nothing saved, as from a bundle with no JPG folder.
        png_folder=str(summary.png_dir) if summary.saved["png"] else "",
        jpg_folder=str(summary.jpg_dir) if summary.saved["jpg"] else "",
        output_files=summary.output_files,
        images_skipped=len(summary.unreadable),
        too_large_files=summary.too_large,
        same_name_files=summary.same_name,
        skipped_folders_note=sources.skipped_folders_note,
        dpi=dpi,
        # Read back from the files, so the answer is what the files say.
        image_sizes=ImageSizes.from_summary(summarize_image_facts(map(Path, summary.output_files))),
        message=" ".join(filter(None, [summary.user_message, sources.skipped_folders_note])),
    )


def _upscale_batch_result(
    *,
    bundle_folder: Path,
    created_root: Path,
    scale: int,
    dpi: int | None,
    save_as: str = "both",
    progress: Progress = NO_PROGRESS,
) -> BatchUpscaleResult:
    bundle_output = _build_batch_bundle_output_path(created_root=created_root, bundle_folder=bundle_folder)
    try:
        response = _upscale_single_folder(
            folder_path=str(bundle_folder),
            output_path=str(bundle_output),
            scale=scale,
            save_as=save_as,
            dpi=dpi,
            progress=progress,
        )
    except ValueError as exc:
        return BatchUpscaleResult(
            folder_name=bundle_folder.name,
            success=False,
            total_images=0,
            output_path=str(bundle_output),
            message=str(exc),
        )

    return BatchUpscaleResult(
        folder_name=bundle_folder.name,
        success=response.success,
        total_images=response.total_images,
        output_path=response.output_path,
        images_skipped=response.images_skipped,
        too_large_files=response.too_large_files,
        same_name_files=response.same_name_files,
        skipped_folders_note=response.skipped_folders_note,
        image_sizes=response.image_sizes,
        message=response.message,
    )


def _generate_cover_collage_batch_result(
    *,
    bundle_folder: Path,
    created_root: Path,
    page_width: float,
    page_height: float,
    export_format: str,
    collage_template,
    image_fit,
    options: _OutputOptions | None = None,
    cover_title: CoverTitleOptions | None = None,
    seed: int | None = None,
    progress: Progress = NO_PROGRESS,
) -> BatchCoverCollageResult:
    bundle_output = _build_batch_bundle_output_path(
        created_root=created_root,
        bundle_folder=bundle_folder,
    )
    generation_response = _generate_cover_collage_for_single_folder(
        folder_path=str(bundle_folder),
        output_path=str(bundle_output),
        page_width=page_width,
        page_height=page_height,
        export_format=export_format,
        collage_template=collage_template,
        image_fit=image_fit,
        options=options,
        cover_title=cover_title,
        seed=seed,
        progress=progress,
    )

    if isinstance(generation_response, JSONResponse):
        content = json.loads(generation_response.body.decode("utf-8"))
        return BatchCoverCollageResult(
            folder_name=bundle_folder.name,
            success=False,
            pages_generated=0,
            total_images=0,
            output_path=str(bundle_output),
            output_files=[],
            message=str(content.get("message", "Unable to generate cover collage.")),
        )

    return BatchCoverCollageResult(
        folder_name=bundle_folder.name,
        success=generation_response.success,
        pages_generated=generation_response.pages_generated,
        total_images=generation_response.total_images,
        output_path=generation_response.output_path,
        output_files=generation_response.output_files,
        message=generation_response.message,
    )


@dataclass(frozen=True, slots=True)
class _ComposedCover:
    pages: list[Image.Image]
    summary: CoverCollageSummary
    geometry: PageGeometry
    seed: int


def _generate_cover_collage_for_single_folder(
    *,
    folder_path: str,
    output_path: str,
    page_width: float,
    page_height: float,
    export_format: str,
    collage_template,
    image_fit,
    selected_cover_images: list[str] | None = None,
    options: _OutputOptions | None = None,
    cover_title: CoverTitleOptions | None = None,
    seed: int | None = None,
    progress: Progress = NO_PROGRESS,
):
    progress.step("Laying out the cover")
    composed = _compose_cover_for_folder(
        folder_path=folder_path,
        page_width=page_width,
        page_height=page_height,
        collage_template=collage_template,
        image_fit=image_fit,
        selected_cover_images=selected_cover_images,
        options=options,
        cover_title=cover_title,
        seed=seed,
    )
    if isinstance(composed, JSONResponse):
        return composed
    output_folder = Path(output_path).expanduser()
    progress.step(f"Saving the cover in {output_folder.name}")
    output_files = export_pages(
        composed.pages,
        output_folder,
        export_format,
        filename_prefix="cover_collage",
        dpi=composed.geometry.dpi,
    )

    return CoverCollageResponse(
        success=bool(output_files),
        total_images=composed.summary.total_images_placed,
        pages_generated=len(output_files),
        output_files=output_files,
        output_path=str(output_folder),
        page_geometry=composed.geometry.description,
        seed=composed.seed,
        message=composed.summary.user_message,
    )


def _compose_cover_for_folder(
    *,
    folder_path: str,
    page_width: float,
    page_height: float,
    collage_template,
    image_fit,
    selected_cover_images: list[str] | None = None,
    options: _OutputOptions | None = None,
    cover_title: CoverTitleOptions | None = None,
    seed: int | None = None,
    longest_side: int | None = None,
) -> _ComposedCover | JSONResponse:
    """A bundle's cover, at the page size or with its longest side ``longest_side``,
    as a preview is. The same seed gives the same cover at either size."""
    resolved_options = options or _OutputOptions()
    try:
        geometry = resolved_options.geometry(page_width=page_width, page_height=page_height)
    except ValueError as exc:
        return JSONResponse(status_code=400, content={"message": str(exc)})

    try:
        input_folder = resolve_folder_path(folder_path)
    except (TypeError, ValueError):
        return JSONResponse(
            status_code=400,
            content={"message": "Invalid folder path."},
        )

    if not input_folder.exists():
        return JSONResponse(status_code=400, content={"message": f"Folder not found: {input_folder}"})
    if not input_folder.is_dir():
        return JSONResponse(status_code=400, content={"message": f"Path is not a folder: {input_folder}"})

    image_paths = [str(path) for path in find_bundle_images(input_folder, recursive=True).paths]
    if not image_paths:
        return JSONResponse(
            status_code=400,
            content={"message": "No supported image files found (.jpg, .jpeg, .png, .webp)."},
        )

    try:
        title = _cover_title(cover_title, input_folder)
    except ValueError as exc:
        return JSONResponse(status_code=400, content={"message": str(exc)})

    if selected_cover_images is not None:
        selected_cover_image_names = set(selected_cover_images)
        image_paths = [
            image_path for image_path in image_paths if Path(image_path).name in selected_cover_image_names
        ]
        if not image_paths:
            return JSONResponse(
                status_code=400,
                content={
                    "message": (
                        "Cover collage include list did not match any supported images in the selected folder. "
                        "Use exact filenames, including extensions."
                    )
                },
            )

    width, height = geometry.width_px, geometry.height_px
    if longest_side is not None:
        scale = min(1.0, longest_side / max(width, height))
        width, height = max(1, round(width * scale)), max(1, round(height * scale))
    used_seed = seed if seed is not None else random.SystemRandom().randrange(2**32)
    pages, summary = compose_cover_collage(
        image_paths,
        page_width=width,
        page_height=height,
        rng=random.Random(used_seed),
        template=collage_template,
        fitting_mode=image_fit,
        background_clean_mode=resolved_options.background_clean_mode,
        background_tolerance=resolved_options.background_tolerance,
        background_feather=resolved_options.background_feather,
        title=title,
    )
    pages = resolved_options.marked(pages)
    return _ComposedCover(pages=pages, summary=summary, geometry=geometry, seed=used_seed)


def _cover_title(options: CoverTitleOptions | None, bundle_folder: Path) -> CoverTitle | None:
    """The title panel's lines and fonts; a null title or count is the bundle's own."""
    if options is None:
        return None
    fonts = {}
    for role, font_id in (("title", options.title_font), ("text", options.text_font)):
        font = find_font(font_id)
        if font is None:
            raise ValueError(f"The {role} font isn't on this computer any more. Choose another.")
        fonts[role] = font
    title = options.title if options.title is not None else title_from_folder_name(bundle_folder.name)
    if options.count is not None:
        count = options.count
    else:
        # As the folder check counts them: the PNG folder's, when the bundle has format folders.
        count = count_line(len(find_bundle_images(bundle_folder).paths))
    return CoverTitle(title, count, options.subtitle, options.licence, fonts["title"], fonts["text"])

def _generate_for_single_folder(
    *,
    folder_path: str,
    output_path: str,
    page_width: float,
    page_height: float,
    margin: float,
    gap: float,
    export_format: str,
    create_video: bool = False,
    video_duration_seconds: float = 15.0,
    video_transition: Literal["none", "crossfade", "flip"] = "none",
    video_filename: str = "preview.mp4",
    include_partial_page: bool = False,
    layout: Literal["grid", "showcase"] = "grid",
    images_per_page: int = DEFAULT_IMAGES_PER_PAGE,
    options: _OutputOptions | None = None,
    progress: Progress = NO_PROGRESS,
):
    resolved_options = options or _OutputOptions()
    try:
        geometry = resolved_options.geometry(page_width=page_width, page_height=page_height)
    except ValueError as exc:
        return _generation_error(output_path=output_path, message=str(exc))

    scan_result = scan_folder(folder_path)
    if not scan_result["valid"]:
        return _generation_error(output_path=output_path, message=str(scan_result["message"]))

    input_folder = Path(folder_path).expanduser()
    image_paths = [str(path) for path in find_bundle_images(input_folder).paths]

    # Every path goes to the composer, which decides what to do with a trailing
    # remainder. Truncating here with build_image_batches would hide the
    # remainder from it, so the summary could not report what was left out --
    # which is the silent data loss this reporting exists to remove. The page
    # output is identical either way when include_partial_page is off.
    cleaning = {
        "background_clean_mode": resolved_options.background_clean_mode,
        "background_tolerance": resolved_options.background_tolerance,
        "background_feather": resolved_options.background_feather,
    }
    progress.step("Laying out the sheets")
    try:
        if layout == "showcase":
            pages, compose_summary = compose_showcase(
                image_paths,
                page_width=geometry.width_px,
                page_height=geometry.height_px,
                margin=margin,
                gap=gap,
                images_per_page=images_per_page,
                **cleaning,
            )
        else:
            pages, compose_summary = compose_image_grids(
                image_paths,
                page_width=geometry.width_px,
                page_height=geometry.height_px,
                margin=margin,
                gap=gap,
                include_partial_page=include_partial_page,
                **cleaning,
            )
    except ValueError as exc:
        # Settings that leave no room for a cell, such as a margin wider than
        # half the page. Reported as the user's to fix, not as a server fault.
        return _generation_error(output_path=output_path, message=str(exc))
    pages = resolved_options.marked(pages)
    output_folder = Path(output_path).expanduser()
    output_files = export_pages(
        pages,
        output_folder,
        export_format,
        dpi=geometry.dpi,
        report=lambda done, total: progress.step(f"Saving the sheets in {output_folder.name}", done, total),
    )
    video_file: str | None = None
    video_created = False
    video_status_message: str | None = None
    if create_video and output_files:
        progress.step("Making the preview video")
        requested_video_path = str((output_folder / video_filename).resolve())
        try:
            video_file = build_preview_video(
                page_paths=output_files,
                output_dir=output_path,
                duration_seconds=video_duration_seconds,
                transition=video_transition,
                filename=video_filename,
            )
            video_status_message = f"Preview video saved to: {video_file}"
        except (RuntimeError, ValueError) as exc:
            video_file = None
            video_status_message = (
                f"Preview video was requested but could not be created ({exc}). "
                f"Expected output path: {requested_video_path}."
            )

        video_created = video_file is not None

    response_message = compose_summary.user_message
    if video_status_message:
        response_message = f"{response_message} {video_status_message}"

    return GenerationResponse(
        success=True,
        total_images=compose_summary.total_images_placed,
        pages_generated=len(output_files),
        output_files=output_files,
        output_path=str(output_folder),
        video_file=video_file,
        video_created=video_created,
        images_dropped=compose_summary.total_images_dropped,
        images_skipped=compose_summary.total_images_skipped,
        backgrounds_cleaned=compose_summary.background_cleaned,
        page_geometry=geometry.description,
        message=response_message,
    )


def _generation_error(*, output_path: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=400,
        content=GenerationResponse(
            success=False,
            total_images=0,
            pages_generated=0,
            output_files=[],
            output_path=output_path,
            video_file=None,
            video_created=False,
            message=message,
        ).model_dump(),
    )


def _resolve_selected_bundle_folders(
    *,
    parent_folder: Path,
    selected_subfolders: list[str],
    bundle_folder_lookup: dict[str, Path],
) -> list[Path]:
    resolved_bundle_folders: list[Path] = []

    for selected_path in selected_subfolders:
        candidate_folder = resolve_folder_path(selected_path)

        try:
            candidate_folder.relative_to(parent_folder)
        except ValueError as exc:
            raise HTTPException(
                status_code=400,
                detail=f"Selected folder is not inside the scanned parent folder: {candidate_folder}",
            ) from exc

        if not candidate_folder.exists() or not candidate_folder.is_dir():
            raise HTTPException(
                status_code=400,
                detail=f"Selected folder does not exist or is not a directory: {candidate_folder}",
            )

        if is_generated_output_folder(candidate_folder):
            raise HTTPException(
                status_code=400,
                detail=(
                    "Selected folder points to a generated-output directory and cannot be "
                    f"used as a source folder: {candidate_folder}"
                ),
            )

        matched_folder = bundle_folder_lookup.get(str(candidate_folder))
        if matched_folder is None:
            raise HTTPException(
                status_code=400,
                detail=f"Selected folder was not part of the detected child folders: {candidate_folder}",
            )

        resolved_bundle_folders.append(matched_folder)

    return resolved_bundle_folders


def _build_batch_bundle_output_path(*, created_root: Path, bundle_folder: Path) -> Path:
    """Mirror batch page-generation outputs under `<created root>/<source folder name>`."""
    return created_root / bundle_folder.name
