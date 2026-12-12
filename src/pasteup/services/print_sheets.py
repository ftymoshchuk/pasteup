"""Print sheets: every image at its real size on US Letter and A4, as PDFs.

Preview sheets show a bundle off: each image is scaled to fill its share of the
page. Print sheets are for the buyer to print and cut out, as junk journal
ephemera, tags and cards are, so each image prints at the size it was made for:
its pixels at the DPI the file carries (300 when it carries none), or at one
DPI given for every image. A 900 x 1500 px tag at 300 DPI prints 3 x 5 in.

An image too big for the paper is turned a quarter turn when that lets it fit,
and only otherwise shrunk, as little as fits; both are reported. Transparent
edges are trimmed, as they print as nothing; white edges are kept, as they may
be the card itself, unless background clean-up makes them transparent.

Pages are filled shelf by shelf, tallest images first: each shelf of images
shares its top edge, so a strip of them comes off the sheet with one straight
cut, and a later, smaller image takes the first gap it fits on any page. Every
image is placed, whole; none overlap.

Each image is read once. It is written into every paper's PDF as soon as it is
ready, and only its place is kept, so memory holds one image at a time however
large the bundle. The PDFs are written beside their final names and renamed
once complete, so a failure never leaves half a PDF behind.
"""

from __future__ import annotations

import io
import logging
import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Sequence

from mullion import (
    DEFAULT_DPI,
    DEFAULT_TOLERANCE,
    MM_PER_INCH,
    NAMED_PAGE_SIZES_MM,
    BackgroundCleanMode,
    clean_background,
    open_path,
)
from PIL import Image, UnidentifiedImageError

from pasteup.services.image_facts import read_image_facts
from pasteup.services.pdf_writer import (
    POINTS_PER_INCH,
    PdfImage,
    PdfWriter,
    draw_image,
    draw_text,
    stroke_rectangle,
)

logger = logging.getLogger(__name__)

PAGE_COLOR = (255, 255, 255)
# Below this, a pixel's alpha is a cutout's soft halo, not something to print.
_ALPHA_CONTENT_THRESHOLD = 8
# Images are embedded no sharper than this, or their own DPI when higher: a
# shrunk image would otherwise carry pixels no printer shows, and Etsy takes
# files of 20 MB at most.
SHARPEST_DPI = 300
JPEG_QUALITY = 90
PRINT_NOTE = "Print at 100% (actual size), not \"fit to page\"."
# The note needs this much bottom margin, in points, to sit clear of the images.
_NOTE_MIN_MARGIN = 10.0
_EPSILON = 1e-6


@dataclass(frozen=True, slots=True)
class Paper:
    key: str
    name: str
    width_pt: float
    height_pt: float


def _paper(key: str, name: str) -> Paper:
    width_mm, height_mm = NAMED_PAGE_SIZES_MM[key]
    return Paper(key, name, width_mm / MM_PER_INCH * POINTS_PER_INCH, height_mm / MM_PER_INCH * POINTS_PER_INCH)


PAPERS: dict[str, Paper] = {paper.key: paper for paper in (_paper("letter", "US Letter"), _paper("a4", "A4"))}


@dataclass(frozen=True, slots=True)
class Fit:
    """An image's box on the paper, in points, and how it got there."""

    width: float
    height: float
    turned: bool = False
    shrunk: bool = False


def fit_on_paper(width: float, height: float, room_width: float, room_height: float) -> Fit:
    """Where an image ``width`` x ``height`` points goes in a room that size:
    as it is, else turned, else shrunk (turned if that shrinks it less)."""
    if width <= room_width + _EPSILON and height <= room_height + _EPSILON:
        return Fit(width, height)
    if height <= room_width + _EPSILON and width <= room_height + _EPSILON:
        return Fit(height, width, turned=True)
    upright = min(room_width / width, room_height / height)
    turned = min(room_width / height, room_height / width)
    if turned > upright + _EPSILON:
        return Fit(height * turned, width * turned, turned=True, shrunk=True)
    return Fit(width * upright, height * upright, shrunk=True)


@dataclass(frozen=True, slots=True)
class Placement:
    """Box ``index`` of a page, its top left ``x``, ``y`` points from the top
    left of the room inside the margins."""

    index: int
    x: float
    y: float
    width: float
    height: float


@dataclass(slots=True)
class _Shelf:
    top: float
    height: float
    used: float


@dataclass(slots=True)
class _Page:
    shelves: list[_Shelf] = field(default_factory=list)
    placements: list[Placement] = field(default_factory=list)

    @property
    def used_height(self) -> float:
        last = self.shelves[-1]
        return last.top + last.height


def pack(boxes: Sequence[tuple[float, float]], room_width: float, room_height: float, gap: float) -> list[list[Placement]]:
    """Share ``boxes`` (width, height, each already fitting the room) out over
    as few pages as hold them, shelf by shelf, tallest first.

    Each box goes on the first shelf, on any page, with room for it beside the
    boxes already there; else on a new shelf on the first page with room below;
    else on a new page. Shelves are filled from the left and boxes sit at the
    top of theirs.
    """
    order = sorted(range(len(boxes)), key=lambda i: (-boxes[i][1], -boxes[i][0], i))
    pages: list[_Page] = []
    for index in order:
        width, height = boxes[index]
        if not (_on_a_shelf(pages, index, width, height, room_width, gap) or _on_a_new_shelf(pages, index, width, height, room_height, gap)):
            page = _Page()
            page.shelves.append(_Shelf(top=0.0, height=height, used=width))
            page.placements.append(Placement(index, 0.0, 0.0, width, height))
            pages.append(page)
    return [sorted(page.placements, key=lambda p: (p.y, p.x)) for page in pages]


def _on_a_shelf(pages: list[_Page], index: int, width: float, height: float, room_width: float, gap: float) -> bool:
    for page in pages:
        for shelf in page.shelves:
            x = shelf.used + gap
            if x + width <= room_width + _EPSILON and height <= shelf.height + _EPSILON:
                page.placements.append(Placement(index, x, shelf.top, width, height))
                shelf.used = x + width
                return True
    return False


def _on_a_new_shelf(pages: list[_Page], index: int, width: float, height: float, room_height: float, gap: float) -> bool:
    for page in pages:
        top = page.used_height + gap
        if top + height <= room_height + _EPSILON:
            page.shelves.append(_Shelf(top=top, height=height, used=width))
            page.placements.append(Placement(index, 0.0, top, width, height))
            return True
    return False


@dataclass(frozen=True, slots=True)
class PrintSheetFile:
    paper: Paper
    path: str
    pages: int
    file_size: int
    # Images too big for this paper, by name: turned to fit, or shrunk.
    turned_files: list[str]
    shrunk_files: list[str]


@dataclass(frozen=True, slots=True)
class PrintSheetsSummary:
    files: list[PrintSheetFile]
    images_placed: int
    skipped_files: list[str]
    # Images that carry no DPI, so printed at 300; only when each image's own DPI is used.
    no_dpi_files: list[str]
    backgrounds_cleaned: int

    @property
    def user_message(self) -> str:
        if not self.files:
            return "No print sheets were made: none of the images could be read."
        made = " and ".join(f"{sheet.paper.name} ({_pages(sheet.pages)})" for sheet in self.files)
        message = f"Made print sheets of {_images(self.images_placed)} for {made}."
        if self.skipped_files:
            message += f" Skipped {_images(len(self.skipped_files), 'file')} that couldn't be read."
        return message


def _pages(count: int) -> str:
    return f"{count} page" if count == 1 else f"{count} pages"


def _images(count: int, noun: str = "image") -> str:
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


@dataclass(slots=True)
class _Piece:
    name: str
    # Its real size in points, upright.
    width: float
    height: float
    # Per paper: its box, and the image embedded in that paper's PDF.
    fits: dict[str, Fit] = field(default_factory=dict)
    images: dict[str, PdfImage] = field(default_factory=dict)


def make_print_sheets(
    image_paths: Sequence[str],
    output_dir: str | Path,
    *,
    papers: Sequence[str] = ("letter", "a4"),
    margin: float = 0.25 * POINTS_PER_INCH,
    gap: float = 0.125 * POINTS_PER_INCH,
    dpi: int | None = None,
    cut_lines: bool = False,
    print_note: bool = True,
    title: str = "",
    producer: str = "",
    background_clean_mode: BackgroundCleanMode | str = BackgroundCleanMode.OFF,
    background_tolerance: int = DEFAULT_TOLERANCE,
    background_feather: int = 1,
    report: Callable[[int, int], None] | None = None,
) -> PrintSheetsSummary:
    """A PDF of print sheets per paper in ``papers`` ("letter", "a4"), in ``output_dir``.

    ``margin`` and ``gap`` are in points. ``dpi`` prints every image at that
    DPI; None prints each at its own, or at 300 when it carries none.
    ``report(done, total)`` is told as each image is placed.

    Raises ValueError when the margin leaves no room on a paper, and OSError
    when the PDFs can't be written.
    """
    chosen = [PAPERS[key] for key in dict.fromkeys(papers)]
    if not chosen:
        raise ValueError("Choose at least one paper size.")
    if margin < 0 or gap < 0:
        raise ValueError("The margin and the gap can't be less than zero.")
    rooms = {paper.key: (paper.width_pt - 2 * margin, paper.height_pt - 2 * margin) for paper in chosen}
    if any(width <= 0 or height <= 0 for width, height in rooms.values()):
        raise ValueError("The margin leaves no room on the page. Make it smaller.")
    clean_mode = BackgroundCleanMode(str(background_clean_mode))

    target_dir = Path(output_dir).expanduser()
    target_dir.mkdir(parents=True, exist_ok=True)
    writers: dict[str, PdfWriter] = {}
    try:
        for paper in chosen:
            handle, part_path = tempfile.mkstemp(prefix=f".print_sheets_{paper.key}_", suffix=".pdf.part", dir=target_dir)
            os.close(handle)
            writers[paper.key] = PdfWriter(part_path, title=_document_title(title, paper), producer=producer)

        pieces: list[_Piece] = []
        skipped: list[str] = []
        no_dpi: list[str] = []
        cleaned_count = 0
        for done, path in enumerate(image_paths, start=1):
            try:
                piece, cleaned, carries_dpi = _place_image(
                    path,
                    dpi=dpi,
                    rooms=rooms,
                    writers=writers,
                    clean_mode=clean_mode,
                    tolerance=background_tolerance,
                    feather=background_feather,
                )
            except (OSError, UnidentifiedImageError, ValueError, Image.DecompressionBombError) as exc:
                skipped.append(Path(path).name)
                logger.warning("Skipping unreadable image '%s': %s", path, exc)
            else:
                pieces.append(piece)
                cleaned_count += cleaned
                if not carries_dpi:
                    no_dpi.append(piece.name)
            if report is not None:
                report(done, len(image_paths))

        files: list[PrintSheetFile] = []
        if pieces:
            for paper in chosen:
                writer = writers[paper.key]
                _write_pages(writer, paper, pieces, margin=margin, gap=gap, cut_lines=cut_lines, print_note=print_note)
                writer.close()
                final_path = _free_name(target_dir, f"print_sheets_{paper.key}", ".pdf")
                os.replace(writer.path, final_path)
                files.append(
                    PrintSheetFile(
                        paper=paper,
                        path=str(final_path),
                        pages=writer.page_count,
                        file_size=final_path.stat().st_size,
                        turned_files=[piece.name for piece in pieces if piece.fits[paper.key].turned],
                        shrunk_files=[piece.name for piece in pieces if piece.fits[paper.key].shrunk],
                    )
                )
    finally:
        for writer in writers.values():
            writer.abandon()
            writer.path.unlink(missing_ok=True)

    return PrintSheetsSummary(
        files=files,
        images_placed=len(pieces),
        skipped_files=skipped,
        no_dpi_files=no_dpi,
        backgrounds_cleaned=cleaned_count,
    )


def _document_title(title: str, paper: Paper) -> str:
    return f"{title} - {paper.name}" if title else f"Print sheets - {paper.name}"


def _free_name(folder: Path, stem: str, suffix: str) -> Path:
    """``stem`` + ``suffix`` in ``folder``, or ``stem_2``, ``stem_3``…: never a file that's there."""
    candidate = folder / f"{stem}{suffix}"
    number = 2
    while candidate.exists():
        candidate = folder / f"{stem}_{number}{suffix}"
        number += 1
    return candidate


def _place_image(
    path: str,
    *,
    dpi: int | None,
    rooms: dict[str, tuple[float, float]],
    writers: dict[str, PdfWriter],
    clean_mode: BackgroundCleanMode,
    tolerance: int,
    feather: int,
) -> tuple[_Piece, bool, bool]:
    """Read the image at ``path``, work out its box on every paper, and embed it in each PDF.

    Returns the piece, whether its background was cleaned, and whether the
    file carries a DPI of its own.
    """
    facts = read_image_facts(Path(path))
    carries_dpi = facts is not None and facts.dpi is not None
    piece_dpi = dpi or (facts.dpi if carries_dpi else None) or DEFAULT_DPI

    image = open_path(path, keep_alpha=True)
    cleaned = False
    if clean_mode is not BackgroundCleanMode.OFF:
        image, result = clean_background(image, mode=clean_mode, tolerance=tolerance, feather=feather, matte=PAGE_COLOR)
        cleaned = result.cleaned
    image = image.convert("RGBA")
    image = image.crop(_printed_box(image))
    flat = Image.new("RGB", image.size, PAGE_COLOR)
    flat.paste(image, (0, 0), image)

    piece = _Piece(
        name=Path(path).name,
        width=flat.width / piece_dpi * POINTS_PER_INCH,
        height=flat.height / piece_dpi * POINTS_PER_INCH,
    )
    # The same pixels go in every PDF that shows the image at the same size;
    # each is encoded once.
    encoded: dict[tuple[int, int], bytes] = {}
    sharpest = max(SHARPEST_DPI, piece_dpi)
    for key, (room_width, room_height) in rooms.items():
        fit = fit_on_paper(piece.width, piece.height, room_width, room_height)
        piece.fits[key] = fit
        size = flat.size
        if fit.shrunk:
            # The image's own width on the paper, whichever way it is turned.
            shown_width = fit.height if fit.turned else fit.width
            wanted_width = round(shown_width / POINTS_PER_INCH * sharpest)
            if wanted_width < flat.width:
                size = (max(1, wanted_width), max(1, round(flat.height * wanted_width / flat.width)))
        if size not in encoded:
            pixels = flat if size == flat.size else flat.resize(size, Image.Resampling.LANCZOS)
            encoded[size] = _jpeg(pixels)
        piece.images[key] = writers[key].add_jpeg(encoded[size], *size)
    return piece, cleaned, carries_dpi


def _printed_box(image: Image.Image) -> tuple[int, int, int, int]:
    """The box round what prints: everything but fully transparent edges.
    White edges stay; they may be the card."""
    alpha = image.getchannel("A")
    if alpha.getextrema()[0] == 255:
        return (0, 0, image.width, image.height)
    box = alpha.point(lambda value: 255 if value > _ALPHA_CONTENT_THRESHOLD else 0).getbbox()
    return box or (0, 0, image.width, image.height)


def _jpeg(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    # Baseline, full colour resolution: what every PDF reader and printer takes.
    image.save(buffer, format="JPEG", quality=JPEG_QUALITY, subsampling=0, optimize=True)
    return buffer.getvalue()


def _write_pages(
    writer: PdfWriter,
    paper: Paper,
    pieces: list[_Piece],
    *,
    margin: float,
    gap: float,
    cut_lines: bool,
    print_note: bool,
) -> None:
    room_width, room_height = paper.width_pt - 2 * margin, paper.height_pt - 2 * margin
    boxes = [(piece.fits[paper.key].width, piece.fits[paper.key].height) for piece in pieces]
    for placements in pack(boxes, room_width, room_height, gap):
        content: list[str] = []
        images: list[PdfImage] = []
        for placement in placements:
            piece = pieces[placement.index]
            # PDF measures from the page's bottom left.
            x = margin + placement.x
            y = paper.height_pt - margin - placement.y - placement.height
            image = piece.images[paper.key]
            images.append(image)
            content.append(draw_image(image, x, y, placement.width, placement.height, turned=piece.fits[paper.key].turned))
        if cut_lines:
            for placement in placements:
                x = margin + placement.x
                y = paper.height_pt - margin - placement.y - placement.height
                content.append(stroke_rectangle(x, y, placement.width, placement.height))
        if print_note and margin >= _NOTE_MIN_MARGIN:
            content.append(draw_text(PRINT_NOTE, margin, max(3.0, (margin - 7.0) / 2)))
        writer.add_page(paper.width_pt, paper.height_pt, "".join(content), images)
