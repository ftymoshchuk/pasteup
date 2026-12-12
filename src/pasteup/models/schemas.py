from pathlib import Path
from typing import Any, Literal

from mullion import DEFAULT_TOLERANCE, BackgroundCleanMode
from pasteup.services.cover_collage import CoverCollageFittingMode, CoverCollageTemplate
from pasteup.services.fonts import DEFAULT_TEXT_FONT, DEFAULT_TITLE_FONT
from pasteup.services.image_facts import ImageFacts, SizeSummary, merge_summaries
from pasteup.services.upscaler import SCALE_FACTORS
from pasteup.services.showcase import DEFAULT_IMAGES_PER_PAGE, MAX_IMAGES_PER_PAGE
from mullion import DEFAULT_DPI

from pydantic import AliasChoices, BaseModel, Field, field_validator

# The preview is encoded at a real frame rate, so its length sets the encoding
# work. Two minutes is well past any listing site's limit (Etsy's is 15 s).
MAX_VIDEO_DURATION_SECONDS = 120


def _normalize_optional_string_list(value: object, *, field_name: str) -> list[str] | None:
    if value is None:
        return None
    if not isinstance(value, list):
        raise ValueError(f"{field_name} must be a list of strings.")

    normalized_values: list[str] = []
    seen_values: set[str] = set()
    for item in value:
        if not isinstance(item, str):
            raise ValueError(f"{field_name} must contain only strings.")
        normalized_item = item.strip()
        if not normalized_item or normalized_item in seen_values:
            continue
        seen_values.add(normalized_item)
        normalized_values.append(normalized_item)

    return normalized_values


def _validate_video_filename(value: str) -> str:
    """Keep the preview video inside the output folder.

    The name is joined onto the output folder and ffmpeg overwrites whatever is
    already there, so a path in it would let a request replace any file the user
    can write — ``/Users/me/notes.txt`` or ``../../anything.mp4`` alike.
    """
    name = value.strip()
    if name in {"", ".", ".."} or "\\" in name or Path(name).name != name:
        raise ValueError("video_filename must be a plain file name, without folders.")
    if Path(name).suffix.lower() != ".mp4":
        raise ValueError("video_filename must end in .mp4.")
    return name


class BackgroundCleanOptions(BaseModel):
    """Background cleaning, for every request that places images on a page."""

    background_clean_mode: BackgroundCleanMode = Field(
        default=BackgroundCleanMode.OFF,
        description=(
            "'flatten' turns an edge-connected near-white background pure white; "
            "'transparent' makes it transparent; 'off' leaves images untouched."
        ),
    )
    background_tolerance: int = Field(
        default=DEFAULT_TOLERANCE,
        ge=0,
        le=255,
        description="Minimum channel value counted as background. Higher is stricter.",
    )
    background_feather: int = Field(
        default=1,
        ge=0,
        le=25,
        description="Mask softening in pixels; removes halos on anti-aliased edges.",
    )

    @field_validator("background_clean_mode", mode="before")
    @classmethod
    def normalize_background_clean_mode(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower()
        return value


class OutputQualityOptions(BackgroundCleanOptions):
    """Print-resolution and background-cleaning options.

    Shared by every request that produces a page, so the four builders cannot
    drift into supporting different subsets of the same feature.
    """

    dpi: int = Field(
        default=DEFAULT_DPI,
        gt=0,
        le=1200,
        description=(
            "Resolution stamped into exported files. Without it a 3000x4000 page "
            "reads as 41.7x55.6in at the 72 DPI default rather than 10x13.3in."
        ),
    )
    page_unit: Literal["px", "in", "mm"] = Field(
        default="px",
        description="Unit for page_width/page_height. Converted to pixels at dpi.",
    )
    watermark: str = Field(
        default="",
        max_length=100,
        description=(
            "Text put in the bottom right corner of every sheet and cover, such as a shop's name, "
            "to mark them as the seller's. Empty for none. Print sheets are never marked."
        ),
    )

    @field_validator("watermark", mode="before")
    @classmethod
    def strip_watermark(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class JobStatus(BaseModel):
    status: str


class ScanRequest(BaseModel):
    folder_path: str
    output_folder_path: str | None = Field(
        default=None,
        description=(
            "Where results will be saved. When it is inside the scanned folder, as a "
            "'-Done-' folder can be, it is left out of the folders offered as bundles."
        ),
    )


class ScanSubfolder(BaseModel):
    display_name: str
    full_path: str


class ImageSize(BaseModel):
    width: int = Field(description="Pixels across, as the image is shown.")
    height: int = Field(description="Pixels down, as the image is shown.")
    dpi: int | None = Field(description="The DPI the file carries, or null when it carries none.")

    @classmethod
    def from_facts(cls, facts: ImageFacts) -> "ImageSize":
        return cls(width=facts.width, height=facts.height, dpi=facts.dpi)


class DpiCount(BaseModel):
    dpi: int | None = Field(description="A DPI, or null for files that carry none.")
    files: int


class ImageSizes(BaseModel):
    """Sizes and DPIs read from image files: the smallest and largest by pixels."""

    files: int = Field(description="Files measured.")
    smallest: ImageSize
    largest: ImageSize
    dpi: list[DpiCount] = Field(description="How many files carry each DPI, the most common first.")

    @classmethod
    def from_summary(cls, summary: SizeSummary | None) -> "ImageSizes | None":
        if summary is None:
            return None
        return cls(
            files=summary.files,
            smallest=ImageSize.from_facts(summary.smallest),
            largest=ImageSize.from_facts(summary.largest),
            dpi=[DpiCount(dpi=dpi, files=files) for dpi, files in summary.dpi_counts],
        )

    @classmethod
    def merged(cls, sizes: "list[ImageSizes | None]") -> "ImageSizes | None":
        """One of several, as of a batch's bundles together."""
        return cls.from_summary(merge_summaries(size.to_summary() for size in sizes if size is not None))

    def to_summary(self) -> SizeSummary:
        return SizeSummary(
            files=self.files,
            smallest=ImageFacts(self.smallest.width, self.smallest.height, self.smallest.dpi),
            largest=ImageFacts(self.largest.width, self.largest.height, self.largest.dpi),
            dpi_counts=tuple((count.dpi, count.files) for count in self.dpi),
        )


class ScanResponse(BaseModel):
    valid: bool
    image_count: int
    sample_files: list[str]
    estimated_pages: int
    available_subfolders: list[ScanSubfolder] = Field(default_factory=list)
    message: str
    image_folders: list[str] = Field(
        default_factory=list,
        description=(
            "The format folders the images were found in, such as ['PNG Files'], when the "
            "bundle keeps them there rather than loose. Empty for loose images."
        ),
    )
    image_sizes: ImageSizes | None = Field(
        default=None,
        description="The sizes and DPIs of the images found, read from their files. Null when none was found.",
    )
    suggested_title: str | None = Field(
        default=None, description="The cover's title from the folder's name, without its number."
    )
    suggested_count: str | None = Field(default=None, description="The cover's count line, as '40 Clipart'.")


class BrowseFolderRequest(BaseModel):
    folder_path: str = Field(default="", description="The folder to list. Blank lists the home folder.")


class FolderLink(BaseModel):
    name: str
    path: str


class BrowseFolderResponse(BaseModel):
    path: str = Field(description="The folder listed: the one asked for, or the nearest that could be listed.")
    parent_path: str | None = Field(description="The folder above it; null at the top of a drive.")
    breadcrumbs: list[FolderLink] = Field(description="Each folder from the top of the drive down to this one.")
    folders: list[FolderLink] = Field(description="The folders inside, without hidden ones, __MACOSX or ---Created---.")
    image_count: int = Field(description="Supported images directly inside, as the scan counts them.")
    places: list[FolderLink] = Field(description="Shortcuts: home, its standard folders, and drives on Windows.")
    message: str = Field(description="Why another folder was listed than the one asked for; empty otherwise.")
    missing: bool = Field(
        default=False,
        description="True when the folder asked for doesn't exist, rather than couldn't be opened.",
    )


class PickFolderRequest(BaseModel):
    start_path: str = Field(
        default="",
        max_length=4096,
        description=(
            "Where the window opens: this folder, or the nearest one above it that exists. "
            "Blank opens the home folder."
        ),
    )
    title: str = Field(default="Choose a folder", max_length=200, description="The window's title or prompt.")


class PickFolderResponse(BaseModel):
    status: Literal["chosen", "cancelled", "unavailable", "busy"] = Field(
        description=(
            "chosen: a folder was chosen, in `path`. cancelled: the window was closed without one. "
            "busy: a window is open already. unavailable: no window can be shown for this browser, "
            "so the folder browser (browse-folder) is the way to pick one."
        ),
    )
    path: str = Field(default="", description="The folder chosen; empty unless status is chosen.")
    message: str = Field(default="", description="Why no folder was chosen, when there is more to say.")


class OpenFolderRequest(BaseModel):
    folder_path: str = Field(max_length=4096, description="The folder to open in the file manager.")


class OpenFolderResponse(BaseModel):
    status: Literal["opened", "missing", "unavailable"] = Field(
        description=(
            "opened: the file manager was asked to show it. missing: there is no folder there, "
            "as before the first images are saved in it. unavailable: no file manager can be "
            "opened for this browser, which is on another computer, or on this one."
        ),
    )
    message: str = Field(default="", description="Why it wasn't opened.")


class SelectedBatchFolderValidationRequest(BaseModel):
    parent_folder_path: str
    selected_subfolders: list[str] = Field(
        validation_alias=AliasChoices("selected_subfolders", "selected_subfolder_paths"),
    )

    @field_validator("selected_subfolders", mode="before")
    @classmethod
    def normalize_selected_subfolders(cls, value: object) -> list[str]:
        if not isinstance(value, list):
            raise ValueError("selected_subfolders must be a list of paths.")

        normalized_paths: list[str] = []
        seen_paths: set[str] = set()
        for item in value:
            if not isinstance(item, str):
                raise ValueError("selected_subfolders must contain only strings.")
            normalized_item = item.strip()
            if not normalized_item or normalized_item in seen_paths:
                continue
            seen_paths.add(normalized_item)
            normalized_paths.append(normalized_item)

        return normalized_paths


class SelectedBatchFolderScanResult(BaseModel):
    display_name: str
    full_path: str
    valid: bool
    image_count: int
    sample_files: list[str]
    estimated_pages: int
    message: str


class SelectedBatchFolderValidationResponse(BaseModel):
    parent_folder_path: str
    selected_folders: int
    valid_selected_folders: int
    invalid_selected_folders: int
    scanned_folders: list[SelectedBatchFolderScanResult]
    skipped_folders: list[SelectedBatchFolderScanResult]
    message: str


class GenerationRequest(OutputQualityOptions):
    folder_path: str
    output_path: str
    page_width: float = Field(gt=0)
    page_height: float = Field(gt=0)
    gap: float = Field(ge=0)
    margin: float = Field(ge=0)
    format: Literal["PNG", "JPG"]
    include_partial_page: bool = Field(
        default=False,
        description=(
            "Render a final page whose cells are not all filled. Off preserves the "
            "existing behaviour of leaving trailing images out; either way the count "
            "is reported rather than dropped silently."
        ),
    )
    layout: Literal["grid", "showcase"] = Field(
        default="grid",
        description=(
            "'grid': twelve images to a page, each in a cell of a 4x3 grid. 'showcase': "
            "every image, trimmed to its content and laid out in rows that fill the page, "
            "shared evenly over as few pages as hold `images_per_page` each; "
            "`include_partial_page` doesn't apply."
        ),
    )
    images_per_page: int = Field(
        default=DEFAULT_IMAGES_PER_PAGE,
        ge=1,
        le=MAX_IMAGES_PER_PAGE,
        description="For the showcase layout: the most images a page holds.",
    )
    create_video: bool = Field(
        default=False,
        validation_alias=AliasChoices("create_video", "create_preview_video"),
    )
    video_duration_seconds: float = Field(
        default=15.0,
        gt=0,
        le=MAX_VIDEO_DURATION_SECONDS,
        validation_alias=AliasChoices("video_duration_seconds", "duration_seconds"),
    )
    video_transition: Literal["none", "crossfade", "flip"] = Field(
        default="none",
        validation_alias=AliasChoices("video_transition", "transition"),
    )
    video_filename: str = "preview.mp4"

    @field_validator("format", mode="before")
    @classmethod
    def normalize_format(cls, value: str) -> str:
        if isinstance(value, str):
            return value.upper()
        return value

    @field_validator("video_filename")
    @classmethod
    def validate_video_filename(cls, value: str) -> str:
        return _validate_video_filename(value)


class GenerationResponse(BaseModel):
    success: bool
    total_images: int
    pages_generated: int
    output_files: list[str]
    output_path: str
    video_file: str | None = None
    video_created: bool = False
    images_dropped: int = 0
    images_skipped: int = 0
    backgrounds_cleaned: int = 0
    page_geometry: str | None = None
    message: str


class CoverTitleOptions(BaseModel):
    """The title panel over the cover's centre. Empty lines are left out."""

    title: str | None = Field(
        default=None,
        max_length=200,
        description="The title. Null takes it from the bundle's folder name, without its number.",
    )
    count: str | None = Field(
        default=None, max_length=100, description="The count line. Null gives the bundle's images, as '40 Clipart'."
    )
    subtitle: str = Field(default="Clipart Bundle", max_length=100)
    licence: str = Field(default="Commercial License", max_length=100)
    title_font: str = Field(default=DEFAULT_TITLE_FONT, description="A font id from GET /api/jobs/fonts.")
    text_font: str = Field(default=DEFAULT_TEXT_FONT, description="A font id from GET /api/jobs/fonts.")


# A cover's images are chosen at random; the same seed chooses the same ones.
SEED_FIELD = Field(
    default=None,
    ge=0,
    lt=2**32,
    description="Chooses the cover's images. The same seed gives the same cover; null picks a new one.",
)


class FontOption(BaseModel):
    id: str
    name: str = Field(description="The family, and its style unless Regular.")
    source: Literal["bundled", "installed"]


class FontListResponse(BaseModel):
    fonts: list[FontOption]
    default_title_font: str
    default_text_font: str


class CoverCollageGenerationRequest(OutputQualityOptions):
    folder_path: str
    output_path: str
    page_width: float = Field(gt=0)
    page_height: float = Field(gt=0)
    format: Literal["PNG", "JPG"]
    collage_template: CoverCollageTemplate = CoverCollageTemplate.RANDOMIZED_GRID
    image_fit: CoverCollageFittingMode = CoverCollageFittingMode.COVER
    selected_cover_images: list[str] | None = None
    cover_title: CoverTitleOptions | None = Field(default=None, description="Null makes a cover with no title.")
    seed: int | None = SEED_FIELD

    @field_validator("format", mode="before")
    @classmethod
    def normalize_format(cls, value: str) -> str:
        if isinstance(value, str):
            return value.upper()
        return value

    @field_validator("selected_cover_images", mode="before")
    @classmethod
    def normalize_selected_cover_images(cls, value: object) -> list[str] | None:
        return _normalize_optional_string_list(value, field_name="selected_cover_images")


class CoverCollageResponse(BaseModel):
    success: bool
    total_images: int
    pages_generated: int
    output_files: list[str]
    output_path: str
    page_geometry: str | None = None
    seed: int | None = Field(default=None, description="The seed the cover was made with, to make it again.")
    message: str


class CoverPreviewResponse(BaseModel):
    image: str = Field(description="The cover, small, as a data: URL of a JPEG.")
    width: int
    height: int
    seed: int = Field(description="Send it with the cover request to save exactly this cover.")
    total_images: int
    message: str


class BatchCoverCollageGenerationRequest(OutputQualityOptions):
    parent_folder_path: str
    created_output_root_path: str = Field(
        validation_alias=AliasChoices("created_output_root_path", "output_root_path"),
    )
    selected_subfolders: list[str] = Field(
        validation_alias=AliasChoices("selected_subfolders", "selected_subfolder_paths"),
    )
    page_width: float = Field(gt=0)
    page_height: float = Field(gt=0)
    format: Literal["PNG", "JPG"]
    collage_template: CoverCollageTemplate = CoverCollageTemplate.RANDOMIZED_GRID
    image_fit: CoverCollageFittingMode = CoverCollageFittingMode.COVER
    cover_title: CoverTitleOptions | None = Field(
        default=None, description="As for one bundle; a null title or count is each bundle's own."
    )
    seed: int | None = SEED_FIELD

    @field_validator("selected_subfolders", mode="before")
    @classmethod
    def normalize_selected_subfolders(cls, value: object) -> list[str]:
        if not isinstance(value, list):
            raise ValueError("selected_subfolders must be a list of paths.")

        normalized_paths: list[str] = []
        seen_paths: set[str] = set()
        for item in value:
            if not isinstance(item, str):
                raise ValueError("selected_subfolders must contain only strings.")
            normalized_item = item.strip()
            if not normalized_item or normalized_item in seen_paths:
                continue
            seen_paths.add(normalized_item)
            normalized_paths.append(normalized_item)

        return normalized_paths

    @field_validator("format", mode="before")
    @classmethod
    def normalize_format(cls, value: str) -> str:
        if isinstance(value, str):
            return value.upper()
        return value


class BatchCoverCollageResult(BaseModel):
    folder_name: str
    success: bool
    pages_generated: int
    total_images: int
    output_path: str
    output_files: list[str] = Field(default_factory=list)
    message: str


class BatchCoverCollageGenerationResponse(BaseModel):
    success: bool
    processed_folders: int
    generated_folders: int
    total_detected_folders: int
    selected_folders: int
    bundle_results: list[BatchCoverCollageResult]
    created_output_root_path: str
    message: str


class UpscaleOptions(BaseModel):
    """How much bigger, the formats, and the resolution to stamp; shared by both upscale requests."""

    scale: int = Field(
        default=2,
        description="How many times bigger each side becomes: 2, 3 or 4, or 1 to keep the size and change only the format.",
    )
    save_as: Literal["both", "png", "jpg"] = Field(
        default="both",
        description=(
            "both: a PNG and a JPG of each image; a bundle with format folders keeps each image in "
            "its own format. png or jpg: only that format, from the bundle's folder of that format "
            "when it has one."
        ),
    )
    dpi: int | None = Field(
        default=DEFAULT_DPI,
        gt=0,
        le=1200,
        description=(
            "The DPI written into every file. Null keeps each file's own. At scale 1 a file already "
            "in its format keeps its pixels exactly: only the DPI written in it changes."
        ),
    )

    @field_validator("scale")
    @classmethod
    def validate_scale(cls, value: int) -> int:
        if value not in SCALE_FACTORS:
            raise ValueError(f"scale must be one of {', '.join(map(str, SCALE_FACTORS))}.")
        return value


class UpscaleRequest(UpscaleOptions):
    folder_path: str
    output_path: str = Field(description="The bundle's output folder; PNG and JPG folders are made inside it.")


class UpscaleResponse(BaseModel):
    success: bool
    scale: int
    save_as: Literal["both", "png", "jpg"] = "both"
    total_images: int = Field(description="Images upscaled.")
    own_format: bool = Field(
        default=False,
        description=(
            "True when the bundle keeps its PNGs and JPGs in format folders, so each image "
            "was saved only in its own format. False for loose images, each saved as PNG and JPG."
        ),
    )
    output_path: str = Field(description="The output folder, with a PNG and a JPG folder inside.")
    png_folder: str = Field(description="The PNG folder, or blank when no PNG was saved.")
    jpg_folder: str = Field(description="The JPG folder, or blank when no JPG was saved.")
    output_files: list[str]
    images_skipped: int = Field(default=0, description="Files that could not be read as images.")
    too_large_files: list[str] = Field(
        default_factory=list, description="Images left out because upscaled they would pass 100 megapixels."
    )
    same_name_files: list[str] = Field(
        default_factory=list,
        description="Files left out because an image of the same name in another format gave both formats.",
    )
    skipped_folders_note: str = Field(
        default="",
        description=(
            "Blank, or a warning that the bundle's PNG and JPG format folders were left out because "
            "images are loose beside them, and only those were upscaled."
        ),
    )
    dpi: int | None = Field(
        default=DEFAULT_DPI,
        description="The DPI asked for and written into each file, or null when each file kept its own.",
    )
    image_sizes: ImageSizes | None = Field(
        default=None, description="The sizes and DPIs of the files saved, read back from them."
    )
    message: str


class BatchUpscaleRequest(UpscaleOptions):
    parent_folder_path: str
    created_output_root_path: str = Field(
        validation_alias=AliasChoices("created_output_root_path", "output_root_path"),
    )
    selected_subfolders: list[str] = Field(
        validation_alias=AliasChoices("selected_subfolders", "selected_subfolder_paths"),
    )

    @field_validator("selected_subfolders", mode="before")
    @classmethod
    def normalize_selected_subfolders(cls, value: object) -> list[str] | None:
        return _normalize_optional_string_list(value, field_name="selected_subfolders")


class BatchUpscaleResult(BaseModel):
    folder_name: str
    success: bool
    total_images: int
    output_path: str
    images_skipped: int = 0
    too_large_files: list[str] = Field(default_factory=list)
    same_name_files: list[str] = Field(default_factory=list)
    skipped_folders_note: str = ""
    image_sizes: ImageSizes | None = None
    message: str


class BatchUpscaleResponse(BaseModel):
    success: bool
    scale: int
    save_as: Literal["both", "png", "jpg"] = "both"
    processed_folders: int
    generated_folders: int
    total_detected_folders: int
    selected_folders: int
    bundle_results: list[BatchUpscaleResult]
    created_output_root_path: str
    dpi: int | None = Field(default=DEFAULT_DPI, description="The DPI asked for, as for one bundle.")
    image_sizes: ImageSizes | None = Field(
        default=None, description="The sizes and DPIs of the files saved for every bundle together."
    )
    message: str


PaperSize = Literal["letter", "a4"]

# Margin and gap when none is given, in the unit asked for.
PRINT_MARGIN = {"in": 0.25, "mm": 6.0}
PRINT_GAP = {"in": 0.125, "mm": 3.0}


class PrintSheetsOptions(BackgroundCleanOptions):
    """Printable PDFs of a bundle's images at their real size; shared by both print-sheet requests."""

    papers: list[PaperSize] = Field(
        default_factory=lambda: ["letter", "a4"],
        min_length=1,
        description="The paper sizes to make a PDF for: 'letter' (8.5 x 11 in) and 'a4' (210 x 297 mm).",
    )
    dpi: int | None = Field(
        default=None,
        gt=0,
        le=1200,
        description=(
            "Print every image at this DPI: a 900 px wide image at 300 DPI prints 3 in wide. "
            "Null prints each at the DPI saved in it, and at 300 when it carries none."
        ),
    )
    unit: Literal["in", "mm"] = Field(default="in", description="The unit of margin and gap.")
    margin: float | None = Field(
        default=None,
        ge=0,
        le=100,
        description="Blank round each page's edge, which home printers can't print to. Null: 0.25 in, or 6 mm.",
    )
    gap: float | None = Field(
        default=None, ge=0, le=100, description="Space between images, to cut along. Null: 0.125 in, or 3 mm."
    )
    cut_lines: bool = Field(default=False, description="Draw a thin dashed line round each image, to cut along.")
    print_note: bool = Field(
        default=True,
        description="Say in each page's bottom margin to print at 100%, not fit to page, so nothing prints smaller.",
    )

    @field_validator("papers")
    @classmethod
    def without_repeats(cls, value: list[str]) -> list[str]:
        return list(dict.fromkeys(value))

    def margin_points(self) -> float:
        return _points(self.margin if self.margin is not None else PRINT_MARGIN[self.unit], self.unit)

    def gap_points(self) -> float:
        return _points(self.gap if self.gap is not None else PRINT_GAP[self.unit], self.unit)


def _points(value: float, unit: str) -> float:
    return value * 72 if unit == "in" else value / 25.4 * 72


class PrintSheetsRequest(PrintSheetsOptions):
    folder_path: str
    output_path: str = Field(description="The folder the PDFs are saved in.")


class PrintSheetsFile(BaseModel):
    paper: PaperSize
    paper_name: str = Field(description="'US Letter' or 'A4'.")
    file: str
    pages: int
    file_size: int = Field(description="In bytes. Etsy takes files of up to 20 MB.")
    turned_files: list[str] = Field(
        default_factory=list, description="Images too big for this paper upright, so turned a quarter turn to fit."
    )
    shrunk_files: list[str] = Field(
        default_factory=list, description="Images too big for this paper either way, so shrunk to fit."
    )


class PrintSheetsResponse(BaseModel):
    success: bool
    total_images: int = Field(description="Images placed, on every paper.")
    output_path: str
    output_files: list[str] = Field(description="The PDFs, one per paper.")
    pdfs: list[PrintSheetsFile] = Field(default_factory=list)
    images_skipped: int = Field(default=0, description="Files that could not be read as images.")
    skipped_files: list[str] = Field(default_factory=list)
    no_dpi_files: list[str] = Field(
        default_factory=list,
        description="Images that carry no DPI, so printed at 300. Only when each image's own DPI is used.",
    )
    dpi: int | None = Field(default=None, description="The DPI asked for, or null for each image's own.")
    backgrounds_cleaned: int = 0
    message: str


class BatchPrintSheetsRequest(PrintSheetsOptions):
    parent_folder_path: str
    created_output_root_path: str = Field(
        validation_alias=AliasChoices("created_output_root_path", "output_root_path"),
    )
    selected_subfolders: list[str] = Field(
        validation_alias=AliasChoices("selected_subfolders", "selected_subfolder_paths"),
    )

    @field_validator("selected_subfolders", mode="before")
    @classmethod
    def normalize_selected_subfolders(cls, value: object) -> list[str] | None:
        return _normalize_optional_string_list(value, field_name="selected_subfolders")


class BatchPrintSheetsResult(BaseModel):
    folder_name: str
    success: bool
    total_images: int
    output_path: str
    output_files: list[str] = Field(default_factory=list)
    pdfs: list[PrintSheetsFile] = Field(default_factory=list)
    images_skipped: int = 0
    message: str


class BatchPrintSheetsResponse(BaseModel):
    success: bool
    processed_folders: int
    generated_folders: int
    total_detected_folders: int
    selected_folders: int
    bundle_results: list[BatchPrintSheetsResult]
    created_output_root_path: str
    message: str


class BatchGenerationRequest(OutputQualityOptions):
    parent_folder_path: str
    created_output_root_path: str
    selected_subfolders: list[str] | None = Field(
        default=None,
        validation_alias=AliasChoices("selected_subfolders", "selected_subfolder_paths"),
    )
    page_width: float = Field(gt=0)
    page_height: float = Field(gt=0)
    gap: float = Field(ge=0)
    margin: float = Field(ge=0)
    format: Literal["PNG", "JPG"]
    include_partial_page: bool = Field(
        default=False,
        description=(
            "Render a final page whose cells are not all filled. Off preserves the "
            "existing behaviour of leaving trailing images out; either way the count "
            "is reported rather than dropped silently."
        ),
    )
    layout: Literal["grid", "showcase"] = Field(
        default="grid",
        description=(
            "'grid': twelve images to a page, each in a cell of a 4x3 grid. 'showcase': "
            "every image, trimmed to its content and laid out in rows that fill the page, "
            "shared evenly over as few pages as hold `images_per_page` each; "
            "`include_partial_page` doesn't apply."
        ),
    )
    images_per_page: int = Field(
        default=DEFAULT_IMAGES_PER_PAGE,
        ge=1,
        le=MAX_IMAGES_PER_PAGE,
        description="For the showcase layout: the most images a page holds.",
    )
    create_video: bool = Field(
        default=False,
        validation_alias=AliasChoices("create_video", "create_preview_video"),
    )
    video_duration_seconds: float = Field(
        default=15.0,
        gt=0,
        le=MAX_VIDEO_DURATION_SECONDS,
        validation_alias=AliasChoices("video_duration_seconds", "duration_seconds"),
    )
    video_transition: Literal["none", "crossfade", "flip"] = Field(
        default="none",
        validation_alias=AliasChoices("video_transition", "transition"),
    )
    video_filename: str = "preview.mp4"

    @field_validator("selected_subfolders", mode="before")
    @classmethod
    def normalize_selected_subfolders(cls, value: object) -> list[str] | None:
        if value is None:
            return None
        if not isinstance(value, list):
            raise ValueError("selected_subfolders must be a list of paths.")

        normalized_paths: list[str] = []
        seen_paths: set[str] = set()
        for item in value:
            if not isinstance(item, str):
                raise ValueError("selected_subfolders must contain only strings.")
            normalized_item = item.strip()
            if not normalized_item or normalized_item in seen_paths:
                continue
            seen_paths.add(normalized_item)
            normalized_paths.append(normalized_item)

        return normalized_paths

    @field_validator("format", mode="before")
    @classmethod
    def normalize_format(cls, value: str) -> str:
        if isinstance(value, str):
            return value.upper()
        return value

    @field_validator("video_filename")
    @classmethod
    def validate_video_filename(cls, value: str) -> str:
        return _validate_video_filename(value)


class BatchBundleResult(BaseModel):
    folder_name: str
    success: bool
    pages_generated: int
    total_images: int
    output_path: str
    video_file: str | None = None
    video_created: bool = False
    message: str


class BatchGenerationResponse(BaseModel):
    success: bool
    processed_folders: int
    generated_folders: int
    total_detected_folders: int
    selected_folders: int
    bundle_results: list[BatchBundleResult]
    created_output_root_path: str
    message: str


class RunStatus(BaseModel):
    """A job started under /api/jobs/runs, as it stands.

    Once ``status`` is "done", ``result`` is the response the same request gets
    from the endpoint without /runs. "failed" means the run itself stopped, with
    ``error`` saying why; a bundle that fails inside a batch is reported in the
    result, as it is there.
    """

    run_id: str
    kind: Literal["sheets", "cover", "upscale", "print"]
    # False for a single bundle, whose progress is its images.
    batch: bool
    status: Literal["running", "done", "failed"]
    bundles_total: int
    bundles_done: int
    # The bundle being worked on, counted from 1, while the run is going.
    bundle_number: int | None = None
    bundle_name: str | None = None
    # What that bundle is doing, such as "Upscaling images", and how many of
    # its items are done, when they are counted.
    step: str | None = None
    step_done: int | None = None
    step_total: int | None = None
    elapsed_seconds: float
    result: dict[str, Any] | None = None
    error: str | None = None
