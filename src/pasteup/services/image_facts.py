"""An image's size in pixels and the DPI it carries, and a summary of many.

Read from each file's header, without decoding the image: a bundle of a few
hundred images is measured in well under a second. The size is the image as it
is shown, so a phone photo stored on its side reads upright, as upscaling and
the sheets turn it.

The DPI is what the file says, which print software and marketplaces read to
give its size in inches: a PNG's pHYs chunk, a JPEG's JFIF or EXIF density.
Many files carry none (a WebP, a PNG saved for the web), and that is reported as
none rather than guessed, as is a density of 0 or 1, which says nothing. A JPEG
is read here rather than through Pillow's "dpi", which says 72 for one whose
EXIF has no resolution.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

# EXIF orientations that store the image on its side: shown, its width and height swap.
_SIDEWAYS_ORIENTATIONS = {5, 6, 7, 8}
_EXIF_ORIENTATION = 0x0112
_EXIF_X_RESOLUTION, _EXIF_RESOLUTION_UNIT = 0x011A, 0x0128
_EXIF_CENTIMETRES = 3
_JFIF_INCHES, _JFIF_CENTIMETRES = 1, 2
_CM_PER_INCH = 2.54


@dataclass(frozen=True, slots=True)
class ImageFacts:
    width: int
    height: int
    # None when the file carries no resolution.
    dpi: int | None

    @property
    def area(self) -> int:
        return self.width * self.height


@dataclass(frozen=True, slots=True)
class SizeSummary:
    files: int
    smallest: ImageFacts
    largest: ImageFacts
    # How many files carry each DPI (None for none), the most common first.
    dpi_counts: tuple[tuple[int | None, int], ...]


def read_image_facts(path: Path) -> ImageFacts | None:
    """The image's shown size and its DPI, or None when it can't be read as an image."""
    try:
        with Image.open(path) as image:
            width, height = image.size
            exif = image.getexif()
            dpi = _jpeg_dpi(image.info, exif) if image.format == "JPEG" else _dpi_of(image.info.get("dpi"))
            if exif.get(_EXIF_ORIENTATION) in _SIDEWAYS_ORIENTATIONS:
                width, height = height, width
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return None
    return ImageFacts(width=width, height=height, dpi=dpi)


def _dpi_of(value: object) -> int | None:
    # Pillow gives (x, y), as floats for a PNG: 300 DPI is stored per metre and
    # reads back as 299.9994.
    if not isinstance(value, tuple) or not value:
        return None
    return _whole(value[0])


def _jpeg_dpi(info: dict, exif: Image.Exif) -> int | None:
    # The JFIF header first, as Pillow and most viewers read it; then EXIF, whose
    # unit is inches unless it says otherwise.
    density = info.get("jfif_density")
    unit = info.get("jfif_unit")
    if unit in (_JFIF_INCHES, _JFIF_CENTIMETRES) and density:
        return _whole(density[0] * (_CM_PER_INCH if unit == _JFIF_CENTIMETRES else 1))
    resolution = exif.get(_EXIF_X_RESOLUTION)
    if resolution is None:
        return None
    try:
        value = float(resolution)
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    return _whole(value * (_CM_PER_INCH if exif.get(_EXIF_RESOLUTION_UNIT) == _EXIF_CENTIMETRES else 1))


def _whole(value: object) -> int | None:
    try:
        dpi = round(float(value))
    except (TypeError, ValueError, OverflowError):
        return None
    return dpi if dpi > 1 else None


def summarize_image_facts(paths: Iterable[Path]) -> SizeSummary | None:
    """The smallest and largest of the images, by pixels, and the DPIs they carry.

    None when not one of them can be read.
    """
    return summarize_facts(facts for facts in map(read_image_facts, paths) if facts is not None)


def summarize_facts(facts: Iterable[ImageFacts]) -> SizeSummary | None:
    smallest = largest = None
    dpi_counts: Counter[int | None] = Counter()
    files = 0
    for item in facts:
        files += 1
        dpi_counts[item.dpi] += 1
        # The first of equal sizes is kept, so the answer follows the files' order.
        if smallest is None or item.area < smallest.area:
            smallest = item
        if largest is None or item.area > largest.area:
            largest = item
    if smallest is None or largest is None:
        return None
    return SizeSummary(files=files, smallest=smallest, largest=largest, dpi_counts=_ordered(dpi_counts))


def merge_summaries(summaries: Iterable[SizeSummary | None]) -> SizeSummary | None:
    """One summary of several, as of the bundles of a batch together."""
    present = [summary for summary in summaries if summary is not None]
    if not present:
        return None
    dpi_counts: Counter[int | None] = Counter()
    for summary in present:
        dpi_counts.update(dict(summary.dpi_counts))
    return SizeSummary(
        files=sum(summary.files for summary in present),
        smallest=min((summary.smallest for summary in present), key=lambda facts: facts.area),
        largest=max((summary.largest for summary in present), key=lambda facts: facts.area),
        dpi_counts=_ordered(dpi_counts),
    )


def _ordered(dpi_counts: Counter[int | None]) -> tuple[tuple[int | None, int], ...]:
    # Most files first; among equals, a DPI before none, and higher first.
    return tuple(sorted(dpi_counts.items(), key=lambda item: (-item[1], item[0] is None, -(item[0] or 0))))
