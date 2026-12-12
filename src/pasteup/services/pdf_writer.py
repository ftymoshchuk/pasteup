"""A small PDF writer: JPEG images placed on pages, thin lines and a line of text.

Print sheets need little of PDF: pages of a given size in points, images drawn
at a given size and place, a rectangle stroked round each, and a note in a
standard font. That much is written here rather than taken from a PDF library,
as the exporter and ``dpi_stamp`` write their files' bytes themselves.

Objects go to the file as they are made, so an image is written once, as soon
as it is ready, and only its number is kept: a bundle of a hundred images never
has more than one of them in memory. The page tree, which lists every page,
comes last, and the cross-reference table after it gives every object's place.

Images are embedded as JPEG (``DCTDecode``), the bytes exactly as given: PDF
readers decode them as they would a ``.jpg`` file.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

POINTS_PER_INCH = 72.0

# Fixed object numbers; the rest are given out in order from 4.
_CATALOG, _PAGES, _FONT = 1, 2, 3
_FONT_NAME = "F1"


@dataclass(frozen=True, slots=True)
class PdfImage:
    """An image written to the file, to be drawn on pages by its ``name``."""

    object_number: int
    name: str
    width_px: int
    height_px: int


def number(value: float) -> str:
    """A number as PDF writes it: no exponent, at most three decimals."""
    text = f"{value:.3f}".rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def literal_string(text: str) -> str:
    """``text`` as a PDF string in the standard fonts' encoding.

    Only ASCII is kept; anything else becomes ``?``. The notes drawn with it
    are Pasteup's own words, so nothing is lost.
    """
    ascii_text = text.encode("ascii", "replace").decode("ascii")
    escaped = ascii_text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    return f"({escaped})"


def _text_string(text: str) -> str:
    """Any text, for the document's information: UTF-16 with its byte-order mark, in hex."""
    return "<FEFF" + text.encode("utf-16-be").hex().upper() + ">"


class PdfWriter:
    """Writes one PDF to ``path``; ``close`` finishes it.

    Use it as a context manager, or call ``close``. A writer closed after an
    error, by ``abandon``, leaves an unfinished file for its caller to delete.
    """

    def __init__(self, path: str | Path, *, title: str = "", producer: str = "") -> None:
        self.path = Path(path)
        self._file: BinaryIO = open(self.path, "wb")
        self._offsets: dict[int, int] = {}
        self._next_object = _FONT + 1
        self._page_objects: list[int] = []
        self._title = title
        self._producer = producer
        self._closed = False
        # The binary comment tells file-transfer tools the file is not text.
        self._file.write(b"%PDF-1.6\n%\xe2\xe3\xcf\xd3\n")

    def __enter__(self) -> PdfWriter:
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        if exc_type is None:
            self.close()
        else:
            self.abandon()

    @property
    def page_count(self) -> int:
        return len(self._page_objects)

    def add_jpeg(self, data: bytes, width_px: int, height_px: int) -> PdfImage:
        """Write a baseline RGB JPEG, to draw with ``draw_image``."""
        object_number = self._new_object()
        self._write_stream(
            object_number,
            (
                f"/Type /XObject /Subtype /Image /Width {width_px} /Height {height_px} "
                "/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode"
            ),
            data,
        )
        return PdfImage(object_number, f"Im{object_number}", width_px, height_px)

    def add_page(
        self,
        width_pt: float,
        height_pt: float,
        content: str,
        images: list[PdfImage],
    ) -> None:
        """A page ``width_pt`` x ``height_pt`` points, drawn by ``content``.

        ``content`` is built from ``draw_image``, ``stroke_rectangle`` and
        ``draw_text``; ``images`` are those it draws.
        """
        content_object = self._new_object()
        self._write_stream(content_object, "", content.encode("ascii"))

        page_object = self._new_object()
        xobjects = " ".join(f"/{image.name} {image.object_number} 0 R" for image in images)
        self._write_object(
            page_object,
            (
                f"<< /Type /Page /Parent {_PAGES} 0 R "
                f"/MediaBox [0 0 {number(width_pt)} {number(height_pt)}] "
                f"/Resources << /XObject << {xobjects} >> /Font << /{_FONT_NAME} {_FONT} 0 R >> >> "
                f"/Contents {content_object} 0 R >>"
            ),
        )
        self._page_objects.append(page_object)

    def close(self) -> None:
        if self._closed:
            return
        # The standard font the notes use: every PDF reader has it, so nothing is embedded.
        self._write_object(
            _FONT,
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        )
        kids = " ".join(f"{page} 0 R" for page in self._page_objects)
        self._write_object(_PAGES, f"<< /Type /Pages /Kids [{kids}] /Count {len(self._page_objects)} >>")
        # Print at actual size: print dialogs that read it start from 100%, not "fit to page".
        self._write_object(
            _CATALOG,
            f"<< /Type /Catalog /Pages {_PAGES} 0 R /ViewerPreferences << /PrintScaling /None >> >>",
        )
        info_object = self._new_object()
        info = []
        if self._title:
            info.append(f"/Title {_text_string(self._title)}")
        if self._producer:
            info.append(f"/Producer {_text_string(self._producer)}")
        self._write_object(info_object, "<< " + " ".join(info) + " >>")

        size = self._next_object
        xref_offset = self._file.tell()
        lines = [f"xref\n0 {size}\n", "0000000000 65535 f \n"]
        for object_number in range(1, size):
            lines.append(f"{self._offsets[object_number]:010d} 00000 n \n")
        lines.append(f"trailer\n<< /Size {size} /Root {_CATALOG} 0 R /Info {info_object} 0 R >>\n")
        lines.append(f"startxref\n{xref_offset}\n%%EOF\n")
        self._file.write("".join(lines).encode("ascii"))
        self._file.close()
        self._closed = True

    def abandon(self) -> None:
        """Stop without finishing the file."""
        if not self._closed:
            self._file.close()
            self._closed = True

    def _new_object(self) -> int:
        object_number = self._next_object
        self._next_object += 1
        return object_number

    def _write_object(self, object_number: int, body: str) -> None:
        self._offsets[object_number] = self._file.tell()
        self._file.write(f"{object_number} 0 obj\n{body}\nendobj\n".encode("ascii"))

    def _write_stream(self, object_number: int, entries: str, data: bytes) -> None:
        self._offsets[object_number] = self._file.tell()
        dictionary = " ".join(filter(None, [entries, f"/Length {len(data)}"]))
        self._file.write(f"{object_number} 0 obj\n<< {dictionary} >>\nstream\n".encode("ascii"))
        self._file.write(data)
        self._file.write(b"\nendstream\nendobj\n")


def draw_image(image: PdfImage, x: float, y: float, width: float, height: float, *, turned: bool = False) -> str:
    """Draw ``image`` filling the box at ``x``, ``y`` (its lower left corner, in
    points from the page's lower left) ``width`` x ``height``.

    ``turned`` draws it a quarter turn anticlockwise, so its width runs up the
    box: the box is then as wide as the image is tall.
    """
    if turned:
        # The image's width goes up the box, and its height from right to left.
        matrix = f"0 {number(height)} {number(-width)} 0 {number(x + width)} {number(y)}"
    else:
        matrix = f"{number(width)} 0 0 {number(height)} {number(x)} {number(y)}"
    return f"q {matrix} cm /{image.name} Do Q\n"


def stroke_rectangle(
    x: float, y: float, width: float, height: float, *, gray: float = 0.6, line_width: float = 0.5, dash: float = 3.0
) -> str:
    """A thin dashed rectangle, for cutting along."""
    return (
        f"q {number(gray)} G {number(line_width)} w [{number(dash)} {number(dash * 0.66)}] 0 d "
        f"{number(x)} {number(y)} {number(width)} {number(height)} re S Q\n"
    )


def draw_text(text: str, x: float, y: float, *, size: float = 7.0, gray: float = 0.45) -> str:
    """One line of Helvetica, its baseline starting at ``x``, ``y``."""
    return f"q BT {number(gray)} g /{_FONT_NAME} {number(size)} Tf {number(x)} {number(y)} Td {literal_string(text)} Tj ET Q\n"
