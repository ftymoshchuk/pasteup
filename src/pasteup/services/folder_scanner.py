"""Service for scanning image folders."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator

from pasteup.services.image_facts import SizeSummary, summarize_image_facts

SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
DEFAULT_SAMPLE_SIZE = 5
IMAGES_PER_PAGE_ESTIMATE = 12
# Batch scanning and validation must reject generated-output folders so the UI only
# offers real source bundles. Keep this list here alongside the discovery helpers to
# avoid reintroducing output directories such as `---Created---` into batch selection.
EXCLUDED_GENERATED_FOLDER_NAMES = frozenset({"---Created---"})
# Never read for images nor offered as bundles, besides hidden folders: Pasteup's
# own output, and __MACOSX, which a zip made on a Mac fills with "._" metadata
# files and which appears when the zip is unpacked anywhere else.
IGNORED_FOLDER_NAMES = EXCLUDED_GENERATED_FOLDER_NAMES | {"__MACOSX"}
# Clip art is often sold with each format in a folder of its own inside the
# bundle: "PNG Files" beside "JPG Files". Such a folder is part of its bundle,
# not a bundle of its own. Named for "png" or "jpg"/"jpeg", in any case, maybe
# plural, maybe followed by "files" or "images".
_FORMAT_FOLDER_NAME = re.compile(r"(?P<format>png|jpe?g)s?(?:[ _-]+(?:files|images))?", re.IGNORECASE)
# Sheets and covers show each item once, from one format folder: PNG first, as
# it keeps the clip art cut out.
FORMAT_FOLDER_PREFERENCE = ("png", "jpg")


@dataclass(frozen=True, slots=True)
class BundleImages:
    """The images a bundle's sheets and covers are made from."""

    paths: list[Path]
    # The format folders they come from, such as ["PNG Files"]; empty when the
    # images are loose in the bundle.
    folder_names: list[str]


def scan_folder(
    folder_path: str,
    sample_size: int = DEFAULT_SAMPLE_SIZE,
    *,
    leave_out: Path | None = None,
    measure: bool = False,
) -> dict[str, object]:
    """Scan a folder for supported image files.

    The images are those directly inside ``folder_path``, or, when it keeps
    them in format folders such as "PNG Files", those of one of them (see
    ``find_bundle_images``). A folder without images lists the folders inside
    it instead, apart from ``leave_out``: where results are saved, which is
    no bundle. ``measure`` also reads each image's size and DPI from its file,
    as ``image_sizes``: for the folder check, not for jobs that list a folder's images.
    """
    normalized_sample_size = max(0, sample_size)

    # A blank path would otherwise resolve to the server's working directory and
    # scan that instead.
    if isinstance(folder_path, str) and not folder_path.strip():
        return _build_response(
            valid=False,
            image_count=0,
            sample_files=[],
            estimated_pages=0,
            available_subfolders=[],
            message="Enter a folder path to scan.",
        )

    try:
        folder = resolve_folder_path(folder_path)
    except (TypeError, ValueError):
        return _build_response(
            valid=False,
            image_count=0,
            sample_files=[],
            estimated_pages=0,
            available_subfolders=[],
            message="Invalid folder path.",
        )

    if not folder.exists():
        return _build_response(
            valid=False,
            image_count=0,
            sample_files=[],
            estimated_pages=0,
            available_subfolders=[],
            message=f"Folder not found: {folder}. Check the path for typos.",
        )

    if not folder.is_dir():
        return _build_response(
            valid=False,
            image_count=0,
            sample_files=[],
            estimated_pages=0,
            available_subfolders=[],
            message=f"Path is not a folder: {folder}",
        )

    bundle_images = find_bundle_images(folder)
    image_names = [path.name for path in bundle_images.paths]

    image_count = len(image_names)
    sample_files = image_names[:normalized_sample_size]

    if image_count == 0:
        available_subfolders = list_child_folder_paths(folder, leave_out=leave_out)
        if available_subfolders:
            return _build_response(
                valid=False,
                image_count=0,
                sample_files=[],
                estimated_pages=0,
                available_subfolders=available_subfolders,
                message=(
                    "No supported image files were found at the top level, "
                    "but direct subfolders are available to scan."
                ),
            )

        return _build_response(
            valid=False,
            image_count=0,
            sample_files=[],
            estimated_pages=0,
            available_subfolders=[],
            message="No supported image files found (.jpg, .jpeg, .png, .webp).",
        )

    estimated_pages = image_count // IMAGES_PER_PAGE_ESTIMATE
    return _build_response(
        valid=True,
        image_count=image_count,
        sample_files=sample_files,
        estimated_pages=estimated_pages,
        available_subfolders=[],
        message=f"Found {image_count} supported image file(s).",
        image_folders=bundle_images.folder_names,
        image_sizes=summarize_image_facts(bundle_images.paths) if measure else None,
    )


def _build_response(
    *,
    valid: bool,
    image_count: int,
    sample_files: list[str],
    estimated_pages: int,
    available_subfolders: list[dict[str, str]],
    message: str,
    image_folders: list[str] | None = None,
    image_sizes: SizeSummary | None = None,
) -> dict[str, object]:
    return {
        "valid": valid,
        "image_count": image_count,
        "sample_files": sample_files,
        "estimated_pages": estimated_pages,
        "available_subfolders": available_subfolders,
        "message": message,
        "image_folders": image_folders or [],
        "image_sizes": image_sizes,
    }


def resolve_folder_path(folder_path: str) -> Path:
    return Path(folder_path).expanduser().resolve(strict=False)


def list_supported_image_paths(folder: Path, *, recursive: bool = False) -> list[Path]:
    iterator: Iterable[Path]
    if recursive:
        iterator = _walk_files(folder)
    else:
        iterator = folder.iterdir()

    return sorted(
        [
            item
            for item in iterator
            if is_image_file_name(item.name) and item.is_file()
        ],
        key=lambda path: (path.name.lower(), path.name, str(path)),
    )


def find_bundle_images(folder: Path, *, recursive: bool = False) -> BundleImages:
    """The images a bundle's sheets and covers are made from.

    Images loose in the bundle, as before. A bundle without any, which keeps
    them in format folders instead, gives those of one format, PNG first, so
    each item appears once rather than as both its PNG and its JPG.
    ``recursive`` also reads folders further down, as covers do.
    """
    if list_supported_image_paths(folder):
        return BundleImages(list_supported_image_paths(folder, recursive=recursive), [])

    by_format = list_format_folders(folder)
    for image_format in FORMAT_FOLDER_PREFERENCE:
        format_folders = by_format.get(image_format, [])
        paths = [
            path
            for format_folder in format_folders
            for path in list_supported_image_paths(format_folder, recursive=recursive)
        ]
        if paths:
            return BundleImages(paths, [format_folder.name for format_folder in format_folders])

    return BundleImages(list_supported_image_paths(folder, recursive=True) if recursive else [], [])


def list_format_folders(folder: Path) -> dict[str, list[Path]]:
    """A bundle's format folders, by format ("png" or "jpg"), in name order."""
    by_format: dict[str, list[Path]] = {}
    for item in sorted(folder.iterdir(), key=lambda path: (path.name.lower(), path.name)):
        image_format = folder_format(item.name)
        if image_format and item.is_dir() and not is_ignored_folder(item):
            by_format.setdefault(image_format, []).append(item)
    return by_format


def folder_format(name: str) -> str | None:
    """"png" or "jpg" for a folder named for that format, such as "PNG Files"."""
    match = _FORMAT_FOLDER_NAME.fullmatch(name.strip())
    if match is None:
        return None
    return "png" if match["format"].lower() == "png" else "jpg"


def is_image_file_name(name: str) -> bool:
    """Whether a file's name makes it one of the images a scan counts.

    Hidden files are left out, as Finder leaves them out. Most of them are the
    "._name" files macOS writes beside files it copies to a drive that can't
    hold their metadata (exFAT, FAT32, some network shares): they carry the
    image's extension but hold no image.
    """
    return not name.startswith(".") and Path(name).suffix.lower() in SUPPORTED_EXTENSIONS


def is_generated_output_folder(folder: Path) -> bool:
    return folder.name in EXCLUDED_GENERATED_FOLDER_NAMES


def is_ignored_folder(folder: Path) -> bool:
    """Whether a folder is never read for images nor offered as a bundle.

    Hidden folders are another program's: on drives a Mac has written to,
    macOS keeps .Spotlight-V100, .Trashes and .fseventsd.
    """
    return folder.name.startswith(".") or folder.name in IGNORED_FOLDER_NAMES


def _walk_files(folder: Path) -> Iterator[Path]:
    """Every file under ``folder``, outside ignored folders."""
    for root, folder_names, file_names in os.walk(folder):
        # Pruned in place, which keeps os.walk out of them.
        folder_names[:] = [name for name in folder_names if not is_ignored_folder(Path(name))]
        yield from (Path(root) / name for name in file_names)


def list_child_folder_paths(folder: Path, *, leave_out: Path | None = None) -> list[dict[str, str]]:
    return [
        {"display_name": path.name, "full_path": str(path)}
        for path in list_bundle_folders(folder, leave_out=leave_out)
    ]


def list_bundle_folders(folder: Path, *, leave_out: Path | None = None) -> list[Path]:
    """The folders inside ``folder`` that can be bundles, in name order.

    ``leave_out`` is where results are saved, by path whatever its name: an
    output folder inside the one scanned, such as "-Done-", is no bundle.
    """
    left_out = leave_out.expanduser().resolve(strict=False) if leave_out else None
    return sorted(
        (
            resolved
            for item in folder.iterdir()
            if item.is_dir() and not is_ignored_folder(item)
            and (resolved := item.resolve(strict=False)) != left_out
        ),
        key=lambda path: (path.name.lower(), path.name, str(path)),
    )
