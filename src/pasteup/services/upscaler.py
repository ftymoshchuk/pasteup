"""Upscaling: every image of a bundle made bigger, saved as PNG and as JPG.

Images loose in a bundle are each saved in both formats, or in the one asked
for. A bundle that keeps its formats in folders of their own ("PNG Files"
beside "JPG Files") is copied folder by folder instead, each image in its own
format, since it already has both.

At scale 1 the images keep their size and only their format changes: this is
how a bundle of PNGs gets a JPG of each. An image already in the format asked
for is then copied as it is, rather than saved again, with only the DPI written
in it changed (services/dpi_stamp.py), so its pixels stay exactly as they were.

The DPI asked for is written into every file. None keeps each file's own: an
image saved again carries the DPI its source had, or none if it had none.

Lanczos resampling makes an image bigger without blocks or jagged edges, but
it can't add detail the image doesn't have, so at 4x clip art comes out soft.
Pillow premultiplies alpha as it resamples, so a cutout's edge doesn't pick
up a dark fringe from the transparent pixels around it.
"""

from __future__ import annotations

import logging
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Mapping, Sequence

from PIL import Image

from mullion import flatten_onto, open_path, validate_dpi
from pasteup.services.dpi_stamp import format_of, png_dpi, with_dpi
from pasteup.services.image_facts import read_image_facts

logger = logging.getLogger(__name__)

# 1 keeps the size, for changing only the format.
SCALE_FACTORS = (1, 2, 3, 4)
# As for pages (MAX_PAGE_MEGAPIXELS in routes/jobs.py): an image is held in
# memory several times over while it is resampled and saved, and a 3000 px
# image at 4x is already 144 MP.
MAX_UPSCALED_MEGAPIXELS = 100
# Files sharing a name, as art.png and art.jpg often do, would be saved over
# each other, so one gives both formats: lossless and maybe transparent first.
_SOURCE_PREFERENCE = {".png": 0, ".webp": 1, ".jpg": 2, ".jpeg": 2}


class _TooLarge(Exception):
    pass


# The formats an image is saved in: "png", "jpg" or both.
BOTH_FORMATS = ("png", "jpg")
# A file's own format, for copying it as it is when only the format changes.
_FORMAT_OF_SUFFIX = {".png": "png", ".jpg": "jpg", ".jpeg": "jpg"}


@dataclass
class UpscaleSummary:
    scale: int
    output_dir: Path
    # Each image saved only in its own format, as from a bundle's format folders.
    own_format: bool = False
    # The formats every image is saved in, unless own_format.
    formats: tuple[str, ...] = BOTH_FORMATS
    upscaled: list[str] = field(default_factory=list)
    output_files: list[str] = field(default_factory=list)
    unreadable: list[str] = field(default_factory=list)
    too_large: list[str] = field(default_factory=list)
    same_name: list[str] = field(default_factory=list)
    # Files saved, by format.
    saved: dict[str, int] = field(default_factory=lambda: dict.fromkeys(BOTH_FORMATS, 0))

    @property
    def png_dir(self) -> Path:
        return self.output_dir / "PNG"

    @property
    def jpg_dir(self) -> Path:
        return self.output_dir / "JPG"

    @property
    def user_message(self) -> str:
        if self.scale == 1:
            done = f"Saved {len(self.upscaled)} image(s) at the same size"
        else:
            done = f"Upscaled {len(self.upscaled)} image(s) {self.scale}x"
        if self.own_format:
            counts = " and ".join(f"{count} {image_format.upper()}" for image_format, count in self.saved.items() if count)
            parts = [f"{done}, each in its own format{f': {counts}' if counts else ''}."]
        elif len(self.formats) > 1:
            parts = [f"{done}, each saved as PNG and JPG."]
        else:
            parts = [f"{done}, as {self.formats[0].upper()}."]
        if self.unreadable:
            parts.append(f"Skipped {len(self.unreadable)} unreadable file(s).")
        if self.too_large:
            parts.append(
                f"Left out {len(self.too_large)} image(s) that would pass {MAX_UPSCALED_MEGAPIXELS} MP "
                f"at {self.scale}x: {', '.join(self.too_large)}."
            )
        if self.same_name and self.own_format:
            parts.append(
                f"Left out {len(self.same_name)} file(s) named like another image of the same format, "
                f"which would have been saved over it: {', '.join(self.same_name)}."
            )
        elif self.same_name:
            parts.append(
                f"Left out {len(self.same_name)} file(s) named like an image in another format, "
                f"which gave both formats: {', '.join(self.same_name)}."
            )
        return " ".join(parts)


def upscale_images(
    image_paths: Sequence[Path],
    output_dir: Path,
    *,
    scale: int,
    dpi: int | None,
    formats: Sequence[str] = BOTH_FORMATS,
    report: Callable[[int, int], None] | None = None,
) -> UpscaleSummary:
    """Upscale each image ``scale`` times into ``output_dir``/PNG and /JPG,
    or only the one of those ``formats`` names.

    A file keeps its name, so upscaling again replaces what the last run made.
    The PNG keeps any transparency; the JPG is flattened onto white.
    ``report(done, total)`` is called before the first image and after each.
    """
    resolved_dpi = _check_settings(scale, dpi)
    formats = tuple(image_format for image_format in BOTH_FORMATS if image_format in formats)
    if not formats:
        raise ValueError("Choose PNG, JPG or both to save the images as.")
    summary = UpscaleSummary(scale=scale, output_dir=output_dir, formats=formats)
    sources, summary.same_name = _one_file_per_name(image_paths)
    return _upscale_all([(path, formats) for path in sources], summary, resolved_dpi, report)


def upscale_format_folders(
    images_by_format: Mapping[str, Sequence[Path]],
    output_dir: Path,
    *,
    scale: int,
    dpi: int | None,
    report: Callable[[int, int], None] | None = None,
) -> UpscaleSummary:
    """Upscale a bundle's format folders, each image into the folder of its
    folder's format: ``images_by_format["png"]`` into ``output_dir``/PNG as
    PNGs, ``images_by_format["jpg"]`` into ``output_dir``/JPG as JPGs.
    """
    resolved_dpi = _check_settings(scale, dpi)
    summary = UpscaleSummary(scale=scale, output_dir=output_dir, own_format=True)
    plan: list[tuple[Path, tuple[str, ...]]] = []
    for image_format, paths in images_by_format.items():
        if image_format not in BOTH_FORMATS:
            raise ValueError(f"Unknown format folder: {image_format}")
        sources, same_name = _one_file_per_name(paths)
        summary.same_name.extend(same_name)
        plan.extend((path, (image_format,)) for path in sources)
    return _upscale_all(plan, summary, resolved_dpi, report)


def _check_settings(scale: int, dpi: int | None) -> int | None:
    if scale not in SCALE_FACTORS:
        raise ValueError(f"Scale must be one of {', '.join(map(str, SCALE_FACTORS))}.")
    return None if dpi is None else validate_dpi(dpi)


def _upscale_all(
    plan: Sequence[tuple[Path, tuple[str, ...]]],
    summary: UpscaleSummary,
    dpi: int | None,
    report: Callable[[int, int], None] | None,
) -> UpscaleSummary:
    report = report or _ignore_progress
    report(0, len(plan))
    for done, (path, formats) in enumerate(plan, start=1):
        _upscale_one(path, formats, summary, dpi)
        report(done, len(plan))
    return summary


def _upscale_one(path: Path, formats: tuple[str, ...], summary: UpscaleSummary, dpi: int | None) -> None:
    scale = summary.scale
    # At the same size, a file already in a format asked for is copied as is.
    copied = [f for f in formats if scale == 1 and _FORMAT_OF_SUFFIX.get(path.suffix.lower()) == f]
    try:
        # Read even when it is only copied, so a file that isn't an image is
        # skipped rather than passed on.
        upscaled = _upscale(path, scale) if len(copied) < len(formats) else _check_readable(path)
        # Copies whose DPI can't be set in place are saved again instead.
        copies = {f: _copy(path, summary, f, dpi) for f in copied}
        if upscaled is None and None in copies.values():
            upscaled = _upscale(path, scale)
    except _TooLarge:
        summary.too_large.append(path.name)
        return
    except (OSError, ValueError) as exc:
        summary.unreadable.append(path.name)
        logger.warning("Skipping unreadable image '%s': %s", path, exc)
        return

    # Without a DPI asked for, an image saved again keeps its source's.
    dpi_to_write = dpi if dpi is not None else _own_dpi(path)
    for image_format in formats:
        saved = copies.get(image_format) or _save(upscaled, summary, path.stem, dpi_to_write, image_format)
        summary.output_files.append(saved)
        summary.saved[image_format] += 1
    summary.upscaled.append(path.name)


def _own_dpi(path: Path) -> int | None:
    facts = read_image_facts(path)
    return facts.dpi if facts else None


def _ignore_progress(done: int, total: int) -> None:
    pass


def _one_file_per_name(image_paths: Sequence[Path]) -> tuple[list[Path], list[str]]:
    """The files to upscale, and the names of those left out for sharing a name.

    Names are compared ignoring case, as Mac and Windows file systems do.
    """
    chosen: dict[str, Path] = {}
    for path in image_paths:
        current = chosen.get(path.stem.casefold())
        if current is None or _preference(path) < _preference(current):
            chosen[path.stem.casefold()] = path

    kept = set(chosen.values())
    return [path for path in image_paths if path in kept], [path.name for path in image_paths if path not in kept]


def _preference(path: Path) -> int:
    return _SOURCE_PREFERENCE.get(path.suffix.lower(), len(_SOURCE_PREFERENCE))


def _upscale(path: Path, scale: int) -> Image.Image:
    # The size is read from the header first, so an image too big to upscale
    # is never decoded at all.
    try:
        with Image.open(path) as probe:
            width, height = probe.size
    except Image.DecompressionBombError as exc:
        raise _TooLarge from exc
    if width * height * scale * scale > MAX_UPSCALED_MEGAPIXELS * 1_000_000:
        raise _TooLarge

    # Upright, with any transparency kept as RGBA.
    image = open_path(path, keep_alpha=True)
    if image.getchannel("A").getextrema() == (255, 255):
        # Opaque after all: without an alpha channel the PNG is smaller.
        image = image.convert("RGB")
    if scale == 1:
        return image
    return image.resize((image.width * scale, image.height * scale), Image.Resampling.LANCZOS)


def _check_readable(path: Path) -> None:
    with Image.open(path) as image:
        image.verify()


def _output_path(summary: UpscaleSummary, stem: str, image_format: str) -> Path:
    folder = summary.png_dir if image_format == "png" else summary.jpg_dir
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"{stem}.{image_format}"


def _save(image: Image.Image, summary: UpscaleSummary, stem: str, dpi: int | None, image_format: str) -> str:
    path = _output_path(summary, stem, image_format)
    # No DPI to write leaves the file without one, as its source was.
    if image_format == "png":
        # Not optimize=True, as the exporter's pages are: on a 4x upscale it
        # tripled the time for a file no smaller.
        resolution = {"dpi": (png_dpi(dpi),) * 2} if dpi is not None else {}
        image.save(path, format="PNG", compress_level=6, **resolution)
    else:
        # JPEG has no transparency; the same settings as exported pages.
        resolution = {"dpi": (dpi, dpi)} if dpi is not None else {}
        jpg_image = image if image.mode == "RGB" else flatten_onto(image)
        jpg_image.save(path, format="JPEG", quality=95, optimize=True, subsampling=0, **resolution)
    return str(path)


def _copy(source: Path, summary: UpscaleSummary, image_format: str, dpi: int | None) -> str | None:
    """The file copied as it is, with only its DPI changed when one is asked for.

    None when its DPI can't be set without saving it again, as for a file whose
    name says PNG but which isn't one: saved again, it becomes the PNG its name says.
    """
    if dpi is None:
        path = _output_path(summary, source.stem, image_format)
        shutil.copyfile(source, path)
        return str(path)
    data = source.read_bytes()
    stamped = with_dpi(data, dpi) if format_of(data) == image_format else None
    if stamped is None:
        return None
    path = _output_path(summary, source.stem, image_format)
    path.write_bytes(stamped)
    return str(path)
