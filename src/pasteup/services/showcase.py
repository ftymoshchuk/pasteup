"""Showcase sheets: every image of a bundle side by side, filling each page.

The 4x3 grid gives each image the same cell, which suits images of one shape.
Clip art comes in every shape, and on a square page the grid's cells are tall,
so a wide piece floats in white; images that don't fill a last page are left
out unless asked for.

Here each page is laid out in rows, as a justified photo gallery is: the
images in a row share a height and together span the page's width. The row
count, and the order of the images within the page, are the ones that cover
most of the page with rows of even height and no piece dwarfed by the rest.
The same is tried in columns, as a masonry wall, which win where pieces stack
better than they line up. Images are shared out evenly over the fewest pages
that hold them, so 14 make two pages of 7 rather than 12 and 2. Nothing is
cropped, nothing overlaps, and every image is placed.

Each image is first trimmed to its content: a cutout to the pixels it shows,
an image on white to what isn't near-white. Clip art files often carry a wide
margin of their own, and left in, it would make the space between pieces
uneven, and wider than the gap.
"""

from __future__ import annotations

import logging
import math
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from PIL import Image, ImageChops, UnidentifiedImageError

from mullion import (
    DEFAULT_TOLERANCE,
    BackgroundCleanMode,
    clean_background,
    open_path,
)

from pasteup.services.grid_composer import ComposeSummary

logger = logging.getLogger(__name__)

DEFAULT_IMAGES_PER_PAGE = 12
MAX_IMAGES_PER_PAGE = 30
PAGE_COLOR = (255, 255, 255)
# Alpha at or below this is a cutout's soft halo, not content, for trimming.
_ALPHA_CONTENT_THRESHOLD = 8
# On an opaque image, a pixel whose brightness is this far from white is content.
_WHITE_CONTENT_THRESHOLD = 12


@dataclass(frozen=True, slots=True)
class Placement:
    """Where image ``index`` of a page goes, in whole pixels."""

    index: int
    x: int
    y: int
    width: int
    height: int


@dataclass(frozen=True, slots=True)
class PageLayout:
    placements: list[Placement]
    # How much of the area inside the margins the images' block covers, 0-1.
    fill: float
    # The thinnest row (or column) over the thickest, 0-1: 1 when all match.
    evenness: float = 1.0
    columns: bool = False


def split_into_pages(count: int, per_page: int) -> list[range]:
    """Indexes ``0..count`` in the fewest pages of at most ``per_page``,
    shared out evenly: page sizes differ by one at most, larger ones first."""
    if count <= 0:
        return []
    per_page = max(1, per_page)
    pages = math.ceil(count / per_page)
    base, extra = divmod(count, pages)
    ranges, start = [], 0
    for page in range(pages):
        size = base + (1 if page < extra else 0)
        ranges.append(range(start, start + size))
        start += size
    return ranges


def layout_page(
    aspects: Sequence[float],
    *,
    page_width: int,
    page_height: int,
    margin: float,
    gap: float,
) -> PageLayout:
    """Lay ``aspects`` (width / height of each image) out in rows, or columns.

    For each order tried (the given one, then a fixed set of reshuffles), every
    row count is tried, each with the images shared between the rows so the
    rows come out as nearly the same height as that order allows. The layout
    whose block of images covers most of the page, with rows of even height,
    wins; a reshuffle only when it does noticeably better, so the given order
    is kept where it does well. Tall pieces can stack better than they line up,
    so the same is tried in columns, which win when they do clearly better.
    Room the images can't take is spread between them, up to a limit, and the
    rest left evenly round the edges.
    """
    inner_width = page_width - 2 * margin
    inner_height = page_height - 2 * margin
    if inner_width <= 0 or inner_height <= 0:
        raise ValueError("The margin leaves no room on the page. Make it smaller, or the page bigger.")
    if not aspects:
        return PageLayout([], 0.0)

    rows = _search(aspects, inner_width, inner_height, gap)
    # Columns are rows of a page turned on its side.
    columns = _search([1 / aspect for aspect in aspects], inner_height, inner_width, gap)
    if rows is None and columns is None:
        raise ValueError("The gap leaves no room for the images. Make it smaller, or the page bigger.")

    if rows is not None and (columns is None or columns.score <= rows.score + _COLUMNS_MIN_GAIN):
        return PageLayout(_place(rows, aspects, inner_width, inner_height, margin, gap), rows.fill, rows.evenness)

    turned = _place(columns, [1 / aspect for aspect in aspects], inner_height, inner_width, margin, gap)
    placements = [Placement(p.index, p.y, p.x, p.height, p.width) for p in turned]
    return PageLayout(sorted(placements, key=lambda p: (p.y, p.x)), columns.fill, columns.evenness, columns=True)


def _search(aspects: Sequence[float], inner_width: float, inner_height: float, gap: float) -> _Rows | None:
    order = list(range(len(aspects)))
    best = _best_rows(order, aspects, inner_width, inner_height, gap)
    # Seeded, so the same images always get the same sheet.
    shuffler = random.Random(len(aspects))
    for _ in range(_REORDER_TRIES if len(aspects) > 2 else 0):
        shuffler.shuffle(order)
        candidate = _best_rows(order, aspects, inner_width, inner_height, gap)
        if candidate is not None and (best is None or candidate.score > best.score + _REORDER_MIN_GAIN):
            best = candidate
    return best


def _place(
    best: _Rows, aspects: Sequence[float], inner_width: float, inner_height: float, margin: float, gap: float
) -> list[Placement]:
    placements: list[Placement] = []
    row_gap, top = _spread(inner_height - best.block_height, len(best.rows), gap)
    top += margin
    for row, height in zip(best.rows, best.heights):
        row_width = sum(aspects[i] for i in row) * height + gap * (len(row) - 1)
        item_gap, left = _spread(inner_width - row_width, len(row), gap)
        left += margin
        for i in row:
            width = aspects[i] * height
            # Edges are rounded, not sizes, so neighbours never meet or overlap.
            x0, x1 = round(left), round(left + width)
            y0, y1 = round(top), round(top + height)
            placements.append(Placement(i, x0, y0, max(1, x1 - x0), max(1, y1 - y0)))
            left += width + item_gap
        top += height + row_gap
    return placements


# Reshuffles tried per page, and how much more of the page one must cover to
# be used instead of the order the images came in.
_REORDER_TRIES = 24
_REORDER_MIN_GAIN = 0.02
# How much better columns must do to be used: rows read more naturally.
_COLUMNS_MIN_GAIN = 0.03
# How much uneven rows count against coverage; 0 ignores them.
EVENNESS_WEIGHT = 1.0
# How much a piece much smaller than the rest counts against coverage.
SIZE_EVENNESS_WEIGHT = 1.0
# Room left over goes between images first, widening a gap to at most this many
# times its size, and the rest evenly round the edges.
_MAX_GAP_GROWTH = 3


@dataclass(frozen=True, slots=True)
class _Rows:
    rows: list[list[int]]
    heights: list[float]
    block_height: float
    fill: float
    # The smallest piece's area over the median piece's, 0-1.
    size_evenness: float = 1.0

    @property
    def evenness(self) -> float:
        return min(self.heights) / max(self.heights)

    @property
    def score(self) -> float:
        """Coverage, marked down for rows of uneven height and for a piece
        dwarfed by the rest: a row of two pieces twice the size of the others,
        or a banner shrunk to a sliver in a column of flowers, reads as a
        mistake, not a showcase."""
        return self.fill * self.evenness**EVENNESS_WEIGHT * self.size_evenness**SIZE_EVENNESS_WEIGHT


def _best_rows(
    order: Sequence[int], aspects: Sequence[float], inner_width: float, inner_height: float, gap: float
) -> _Rows | None:
    """The row count, for images in ``order``, whose rows cover most of the page."""
    ordered = [aspects[i] for i in order]
    best: _Rows | None = None
    for row_count in range(1, len(order) + 1):
        rows = [[order[i] for i in row] for row in _balanced_rows(ordered, row_count)]
        natural_heights = []
        for row in rows:
            room = inner_width - gap * (len(row) - 1)
            if room <= 0:
                break
            natural_heights.append(room / sum(aspects[i] for i in row))
        else:
            gaps_down = gap * (len(rows) - 1)
            if gaps_down >= inner_height:
                continue
            # Rows that span the width but run past the bottom are shrunk
            # together until they fit, which leaves room at the sides instead.
            scale = min(1.0, (inner_height - gaps_down) / sum(natural_heights))
            heights = [height * scale for height in natural_heights]
            block_height = sum(heights) + gaps_down
            block_width = max(
                sum(aspects[i] for i in row) * height + gap * (len(row) - 1) for row, height in zip(rows, heights)
            )
            fill = (block_width * block_height) / (inner_width * inner_height)
            # Fewer rows win a tie: their images are bigger.
            areas = sorted(aspects[i] * height**2 for row, height in zip(rows, heights) for i in row)
            size_evenness = min(1.0, areas[0] / areas[len(areas) // 2])
            candidate = _Rows(rows, heights, block_height, fill, size_evenness)
            if best is None or candidate.score > best.score + 1e-9:
                best = candidate
    return best


def _spread(room: float, count: int, gap: float) -> tuple[float, float]:
    """Share ``room`` left along a line of ``count`` images: the gap between
    them, grown by an even share but no more than ``_MAX_GAP_GROWTH`` times,
    and the space before the first, which is also the space after the last."""
    room = max(0.0, room)
    if count < 2:
        return gap, room / 2
    growth = min(room / (count + 1), gap * (_MAX_GAP_GROWTH - 1))
    return gap + growth, (room - growth * (count - 1)) / 2


def _balanced_rows(aspects: Sequence[float], row_count: int) -> list[list[int]]:
    """Indexes split, in order, into ``row_count`` rows whose summed aspects
    are as even as possible: rows that span the same width then come out
    nearly the same height."""
    count = len(aspects)
    row_count = min(row_count, count)
    prefix = [0.0]
    for aspect in aspects:
        prefix.append(prefix[-1] + aspect)
    target = prefix[-1] / row_count

    # cost[r][i]: the best split of the first i images into r rows.
    infinity = float("inf")
    cost = [[infinity] * (count + 1) for _ in range(row_count + 1)]
    cut = [[0] * (count + 1) for _ in range(row_count + 1)]
    cost[0][0] = 0.0
    for rows in range(1, row_count + 1):
        for end in range(rows, count - (row_count - rows) + 1):
            for start in range(rows - 1, end):
                if cost[rows - 1][start] == infinity:
                    continue
                candidate = cost[rows - 1][start] + (prefix[end] - prefix[start] - target) ** 2
                if candidate < cost[rows][end]:
                    cost[rows][end], cut[rows][end] = candidate, start

    rows_found: list[list[int]] = []
    end = count
    for rows in range(row_count, 0, -1):
        start = cut[rows][end]
        rows_found.append(list(range(start, end)))
        end = start
    return list(reversed(rows_found))


def content_box(image: Image.Image) -> tuple[int, int, int, int]:
    """The box around what ``image`` shows: for a cutout, its pixels that
    aren't (nearly) transparent; for an opaque image, those not near white.
    The whole image when nothing stands out."""
    if image.mode == "RGBA" and image.getchannel("A").getextrema()[0] < 255:
        box = image.getchannel("A").point(lambda alpha: 255 if alpha > _ALPHA_CONTENT_THRESHOLD else 0).getbbox()
    else:
        distance = ImageChops.difference(image.convert("RGB"), Image.new("RGB", image.size, PAGE_COLOR))
        box = distance.convert("L").point(lambda value: 255 if value > _WHITE_CONTENT_THRESHOLD else 0).getbbox()
    return box or (0, 0, image.width, image.height)


def compose_showcase(
    image_paths: Sequence[str],
    page_width: float,
    page_height: float,
    margin: float,
    gap: float,
    *,
    images_per_page: int = DEFAULT_IMAGES_PER_PAGE,
    background_clean_mode: BackgroundCleanMode | str = BackgroundCleanMode.OFF,
    background_tolerance: int = DEFAULT_TOLERANCE,
    background_feather: int = 1,
) -> tuple[list[Image.Image], ComposeSummary]:
    """Every readable image of ``image_paths`` on white pages, side by side.

    Images are read twice, once to measure and once to place, rather than
    held in memory between: upscaled clip art can be tens of megapixels each.
    """
    width, height = int(round(page_width)), int(round(page_height))
    if width <= 0 or height <= 0:
        raise ValueError("Page width and height must be greater than zero.")
    if not 1 <= images_per_page <= MAX_IMAGES_PER_PAGE:
        raise ValueError(f"Images per page must be between 1 and {MAX_IMAGES_PER_PAGE}.")
    clean_mode = BackgroundCleanMode(str(background_clean_mode))

    def load(path: str) -> tuple[Image.Image, bool]:
        image = open_path(path, keep_alpha=True)
        cleaned = False
        if clean_mode is not BackgroundCleanMode.OFF:
            image, result = clean_background(
                image,
                mode=clean_mode,
                tolerance=background_tolerance,
                feather=background_feather,
                matte=PAGE_COLOR,
            )
            cleaned = result.cleaned
        image = image.convert("RGBA")
        return image.crop(content_box(image)), cleaned

    readable: list[tuple[str, float]] = []
    skipped: list[str] = []
    cleaned_count = 0
    for path in image_paths:
        try:
            trimmed, cleaned = load(path)
        except (FileNotFoundError, PermissionError, OSError, UnidentifiedImageError, ValueError) as exc:
            skipped.append(path)
            logger.warning("Skipping unreadable image '%s': %s", path, exc)
            continue
        readable.append((path, trimmed.width / trimmed.height))
        cleaned_count += cleaned

    pages: list[Image.Image] = []
    for page_range in split_into_pages(len(readable), images_per_page):
        on_page = [readable[i] for i in page_range]
        layout = layout_page(
            [aspect for _, aspect in on_page], page_width=width, page_height=height, margin=margin, gap=gap
        )
        page = Image.new("RGB", (width, height), PAGE_COLOR)
        for placement in layout.placements:
            trimmed, _ = load(on_page[placement.index][0])
            tile = trimmed.resize((placement.width, placement.height), Image.Resampling.LANCZOS)
            page.paste(tile, (placement.x, placement.y), tile)
        pages.append(page)

    summary = ComposeSummary(
        total_input_files=len(image_paths),
        total_images_placed=len(readable),
        total_images_skipped=len(skipped),
        pages_generated=len(pages),
        skipped_files=[Path(path).name for path in skipped],
        background_cleaned=cleaned_count,
    )
    return pages, summary
