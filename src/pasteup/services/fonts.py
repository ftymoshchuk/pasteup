"""Fonts for the cover's title: the two Pasteup ships, and those on the computer.

Pasteup runs on the seller's own computer, so it can draw with every font
installed there, including fonts they bought and installed for their shop. The
two it ships (Caveat and Patrick Hand, under the SIL Open Font License) work
everywhere, and are the defaults.

Fonts are listed by family and style, read from each file with FreeType, once
per run: a Mac has several hundred, which takes a second or two to read. A font
collection (.ttc) holds several faces, each listed on its own. A cover is only
ever drawn with a font from this list, looked up by its id, never with a path
sent by the page.
"""

from __future__ import annotations

import logging
import os
import sys
import threading
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from PIL import ImageFont

logger = logging.getLogger(__name__)

BUNDLED_DIR = Path(__file__).resolve().parents[1] / "static" / "fonts"
_FONT_SUFFIXES = {".ttf", ".otf", ".ttc", ".otc", ".woff2"}
# A collection holds a few faces, rarely more than a dozen; this bounds a broken one.
_MAX_FACES = 64
# Families macOS keeps for its own interface, which it names with a leading dot.
_HIDDEN_PREFIX = "."


@dataclass(frozen=True, slots=True)
class FontChoice:
    id: str
    family: str
    style: str
    source: Literal["bundled", "installed"]
    path: Path
    index: int = 0

    @property
    def name(self) -> str:
        return self.family if self.style in ("Regular", "") else f"{self.family} {self.style}"

    def load(self, size: int) -> ImageFont.FreeTypeFont:
        return ImageFont.truetype(str(self.path), max(1, size), index=self.index)


BUNDLED_FONTS = (
    FontChoice("bundled:caveat-bold", "Caveat", "Bold", "bundled", BUNDLED_DIR / "caveat-latin-700.woff2"),
    FontChoice("bundled:patrick-hand", "Patrick Hand", "Regular", "bundled", BUNDLED_DIR / "patrick-hand-latin-400.woff2"),
)
DEFAULT_TITLE_FONT = BUNDLED_FONTS[0].id
DEFAULT_TEXT_FONT = BUNDLED_FONTS[1].id

_catalogue: dict[str, FontChoice] | None = None
_catalogue_lock = threading.Lock()


def font_folders(platform: str | None = None, environ: os._Environ | dict | None = None) -> list[Path]:
    """Where this system keeps installed fonts: the system's, then the user's own."""
    platform = platform or sys.platform
    environ = os.environ if environ is None else environ
    home = Path(environ.get("HOME") or Path.home())
    if platform == "darwin":
        return [
            Path("/System/Library/Fonts"),
            Path("/Library/Fonts"),
            home / "Library" / "Fonts",
        ]
    if platform == "win32":
        folders = [Path(environ.get("WINDIR", r"C:\Windows")) / "Fonts"]
        if environ.get("LOCALAPPDATA"):
            folders.append(Path(environ["LOCALAPPDATA"]) / "Microsoft" / "Windows" / "Fonts")
        return folders
    data_home = Path(environ.get("XDG_DATA_HOME") or home / ".local" / "share")
    return [Path("/usr/share/fonts"), Path("/usr/local/share/fonts"), data_home / "fonts", home / ".fonts"]


def list_fonts(*, refresh: bool = False) -> list[FontChoice]:
    """The bundled fonts first, then the installed ones by family and style."""
    return list(_load_catalogue(refresh).values())


def find_font(font_id: str) -> FontChoice | None:
    return _load_catalogue(False).get(font_id)


def _load_catalogue(refresh: bool) -> dict[str, FontChoice]:
    global _catalogue
    with _catalogue_lock:
        if _catalogue is None or refresh:
            _catalogue = _build_catalogue(font_folders())
        return _catalogue


def _build_catalogue(folders: list[Path]) -> dict[str, FontChoice]:
    catalogue = {font.id: font for font in BUNDLED_FONTS}
    seen = {(font.family, font.style) for font in BUNDLED_FONTS}
    installed: list[FontChoice] = []
    for path in _font_files(folders):
        for face in _faces(path):
            # The same face is often installed twice (system and user, or two formats).
            if (face.family, face.style) not in seen:
                seen.add((face.family, face.style))
                installed.append(face)
    installed.sort(key=lambda face: (face.family.casefold(), face.style.casefold()))
    catalogue.update((face.id, face) for face in installed)
    return catalogue


def _font_files(folders: list[Path]) -> Iterator[Path]:
    for folder in folders:
        if not folder.is_dir():
            continue
        # Fonts sit in nested folders on Linux, and in "Supplemental" on a Mac.
        for root, dirs, files in os.walk(folder, followlinks=False):
            dirs.sort()
            for name in sorted(files):
                if Path(name).suffix.lower() in _FONT_SUFFIXES:
                    yield Path(root) / name


def _faces(path: Path) -> Iterator[FontChoice]:
    for index in range(_MAX_FACES):
        try:
            font = ImageFont.truetype(str(path), 24, index=index)
            family, style = font.getname()
        except (OSError, ValueError):
            # Past a collection's last face, or not a font FreeType can draw
            # at any size (colour emoji are bitmaps of fixed sizes).
            return
        if family and not family.startswith(_HIDDEN_PREFIX):
            yield FontChoice(f"installed:{path}#{index}", family, style or "Regular", "installed", path, index)
        if path.suffix.lower() not in (".ttc", ".otc"):
            return
