"""Setting the DPI written in a PNG or JPEG without touching its pixels.

Saving an image again to change its DPI would decode and re-encode it, which
loses quality for a JPEG, and drops whatever Pillow doesn't carry over (colour
profiles, text, a Photoshop file's own data). So only the bytes that hold the
resolution are changed, and everything else in the file is kept as it was.

A PNG holds its resolution in a pHYs chunk, and may hold it again in EXIF (an
eXIf chunk, as Photoshop, Canva and phones write). A JPEG can hold it in three
places: the JFIF header (most viewers and Pillow), the EXIF resolution
(cameras, macOS), and Photoshop's own resolution block. Different programs
read different ones, so each that is there is set: a PNG copied with only its
pHYs changed still said 72 DPI wherever EXIF was read. A PNG without pHYs gets
one, and a JPEG without a JFIF header gets one; EXIF and Photoshop resolutions
are only changed where the file already has them.

pHYs counts pixels per metre, a whole number, so no DPI is held exactly. The
nearest, 11811 for 300 DPI, reads back as 299.9994: 299 in programs that drop
the decimals, and short of an "at least 300 DPI" check. Pasteup rounds up
instead (``png_pixels_per_metre``), so a PNG reads as a hair over the DPI asked
for, 300.02, which rounded or cut is 300.
"""

from __future__ import annotations

import struct
import zlib

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_METRES_PER_INCH = 0.0254

_SOI = b"\xff\xd8"
_JFIF_ID = b"JFIF\x00"
_EXIF_ID = b"Exif\x00\x00"
_PHOTOSHOP_ID = b"Photoshop 3.0\x00"
_EXIF_X_RESOLUTION, _EXIF_Y_RESOLUTION, _EXIF_RESOLUTION_UNIT = 0x011A, 0x011B, 0x0128
_EXIF_RATIONAL, _EXIF_SHORT = 5, 3
_EXIF_INCHES = 2
_PHOTOSHOP_RESOLUTION_INFO = 0x03ED
_PHOTOSHOP_PIXELS_PER_INCH = 1


def format_of(data: bytes) -> str | None:
    """"png" or "jpg" by the file's own signature, whatever its name says, or None."""
    if data.startswith(PNG_SIGNATURE):
        return "png"
    if data.startswith(_SOI):
        return "jpg"
    return None


def png_pixels_per_metre(dpi: int) -> int:
    """The pixels per metre a PNG holds for ``dpi``: rounded up, so it reads
    back as ``dpi`` or a hair over, never under."""
    return -(-dpi * 10_000 // 254)


def png_dpi(dpi: int) -> float:
    """The DPI to give Pillow when saving a PNG, for the file to hold
    ``png_pixels_per_metre(dpi)``: Pillow rounds what it is given to the nearest."""
    return png_pixels_per_metre(dpi) * _METRES_PER_INCH


def with_dpi(data: bytes, dpi: int) -> bytes | None:
    """``data`` with its DPI set to ``dpi`` and its pixels untouched, or None when
    it isn't a PNG or JPEG laid out as this can follow."""
    if data.startswith(PNG_SIGNATURE):
        return _png_with_dpi(data, dpi)
    if data.startswith(_SOI):
        return _jpeg_with_dpi(data, dpi)
    return None


def _png_with_dpi(data: bytes, dpi: int) -> bytes | None:
    # Every chunk is kept but pHYs, which is written again just after IHDR, as
    # the specification wants it before the image data, and eXIf, whose
    # resolution is set.
    pixels_per_metre = png_pixels_per_metre(dpi)
    phys = _png_chunk(b"pHYs", struct.pack(">IIB", pixels_per_metre, pixels_per_metre, 1))
    parts = [PNG_SIGNATURE]
    position = len(PNG_SIGNATURE)
    wrote_phys = False
    while position + 8 <= len(data):
        (length,) = struct.unpack(">I", data[position : position + 4])
        kind = data[position + 4 : position + 8]
        end = position + 12 + length
        if end > len(data):
            return None
        if kind == b"eXIf":
            # The chunk's body is EXIF's TIFF data as it is in a JPEG, after "Exif\0\0".
            body = bytearray(data[position + 8 : end - 4])
            _set_exif_dpi(body, 0, len(body), dpi)
            parts.append(_png_chunk(kind, bytes(body)))
        elif kind != b"pHYs":
            parts.append(data[position:end])
        if kind == b"IHDR":
            parts.append(phys)
            wrote_phys = True
        position = end
        if kind == b"IEND":
            break
    if not wrote_phys:
        return None
    parts.append(data[position:])
    return b"".join(parts)


def _png_chunk(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))


def _jpeg_with_dpi(data: bytes, dpi: int) -> bytes | None:
    buffer = bytearray(data)
    position = len(_SOI)
    has_jfif = False
    # The header's segments run up to the start of the image data (SOS).
    while position + 4 <= len(buffer):
        if buffer[position] != 0xFF:
            return None
        marker = buffer[position + 1]
        if marker == 0xFF:
            # A fill byte before a marker.
            position += 1
            continue
        if marker == 0x01 or 0xD0 <= marker <= 0xD7:
            # Markers that stand alone, with no length.
            position += 2
            continue
        if marker in (0xDA, 0xD9):
            break
        (length,) = struct.unpack(">H", buffer[position + 2 : position + 4])
        start, end = position + 4, position + 2 + length
        if length < 2 or end > len(buffer):
            return None
        if marker == 0xE0 and buffer[start : start + 5] == _JFIF_ID and length >= 14:
            # version (2 bytes), then units, then the densities across and down.
            struct.pack_into(">BHH", buffer, start + 7, 1, dpi, dpi)
            has_jfif = True
        elif marker == 0xE1 and buffer[start : start + 6] == _EXIF_ID:
            _set_exif_dpi(buffer, start + 6, end, dpi)
        elif marker == 0xED and buffer[start : start + 14] == _PHOTOSHOP_ID:
            _set_photoshop_dpi(buffer, start + 14, end, dpi)
        position = end
    if not has_jfif:
        # Straight after SOI, where JFIF puts it, ahead of any EXIF.
        app0 = b"\xff\xe0" + struct.pack(">H", 16) + _JFIF_ID + struct.pack(">BBBHHBB", 1, 1, 1, dpi, dpi, 0, 0)
        buffer[len(_SOI) : len(_SOI)] = app0
    return bytes(buffer)


def _set_exif_dpi(buffer: bytearray, tiff: int, end: int, dpi: int) -> None:
    """Set IFD0's resolution, where it has one. A malformed block is left alone."""
    order = {b"II": "<", b"MM": ">"}.get(bytes(buffer[tiff : tiff + 2]))
    if order is None or tiff + 8 > end:
        return
    (ifd,) = struct.unpack_from(f"{order}I", buffer, tiff + 4)
    entries = tiff + ifd
    if ifd < 8 or entries + 2 > end:
        return
    (count,) = struct.unpack_from(f"{order}H", buffer, entries)
    for index in range(count):
        entry = entries + 2 + index * 12
        if entry + 12 > end:
            return
        tag, kind, values, value = struct.unpack_from(f"{order}HHII", buffer, entry)
        if tag in (_EXIF_X_RESOLUTION, _EXIF_Y_RESOLUTION) and kind == _EXIF_RATIONAL and values == 1:
            rational = tiff + value
            if tiff + 8 <= rational and rational + 8 <= end:
                struct.pack_into(f"{order}II", buffer, rational, dpi, 1)
        elif tag == _EXIF_RESOLUTION_UNIT and kind == _EXIF_SHORT and values == 1:
            struct.pack_into(f"{order}H", buffer, entry + 8, _EXIF_INCHES)


def _set_photoshop_dpi(buffer: bytearray, position: int, end: int, dpi: int) -> None:
    """Set the ResolutionInfo resource of a Photoshop block, where it has one."""
    while position + 12 <= end and buffer[position : position + 4] == b"8BIM":
        (resource,) = struct.unpack_from(">H", buffer, position + 4)
        # A Pascal string, padded to an even length with its length byte.
        name_length = buffer[position + 6]
        name_size = name_length + 1 + ((name_length + 1) & 1)
        size_at = position + 6 + name_size
        if size_at + 4 > end:
            return
        (size,) = struct.unpack_from(">I", buffer, size_at)
        body = size_at + 4
        if body + size > end:
            return
        if resource == _PHOTOSHOP_RESOLUTION_INFO and size >= 16:
            # Across, then down: a 16.16 fixed-point DPI and its unit, then a display unit.
            fixed = dpi << 16
            struct.pack_into(">IH", buffer, body, fixed, _PHOTOSHOP_PIXELS_PER_INCH)
            struct.pack_into(">IH", buffer, body + 8, fixed, _PHOTOSHOP_PIXELS_PER_INCH)
            return
        position = body + size + (size & 1)
