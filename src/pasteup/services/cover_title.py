"""The title panel on a cover: the bundle's name, its count, and two small lines.

A centred card over the collage, as clip art listings' main images often have:

    Watercolor Flowers        the title, in the title font, on up to two lines
    40 Clipart                the count, in the text font
    Clipart Bundle            a subtitle
    Commercial License        a small line, in grey

Every size is a fraction of the cover's shorter side, so a small preview looks
exactly like the full-size cover. A line left empty is left out. The title
shrinks until its longest word fits, and the other lines shrink to the panel's
width, so no text is ever cut off.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from pasteup.services.fonts import FontChoice

# Sizes as fractions of the cover's shorter side.
_TITLE_SIZE = 0.085
_COUNT_SIZE = 0.05
_SUBTITLE_SIZE = 0.04
_LICENCE_SIZE = 0.027
_PADDING = 0.045
_MAX_PANEL_WIDTH = 0.78
_MIN_PANEL_WIDTH = 0.46
_BORDER = 0.004
_RADIUS = 0.03
_SHADOW = 0.012
_MAX_TITLE_LINES = 2
_SMALLEST_SHRINK = 0.35
# A long title shrinks to fit; the lines under it shrink with it, down to this,
# so the title stays the biggest line on the panel.
_SMALLEST_TEXT_SHRINK = 0.6

INK = (34, 34, 34)
GREY = (96, 96, 96)
PANEL = (255, 255, 255)

# A bundle's number: "01. Watercolor Flowers", "1 - Watercolor Flowers",
# "01_Watercolor Flowers", "01 Watercolor Flowers". A number that is part of the
# title, as in "12 Days of Christmas" or "2024 Planner", has no separator and no
# leading zero, and is kept.
_LEADING_NUMBER = re.compile(r"^\s*(?:\d+\s*[.)\-_:]+|0\d*\s)\s*")


@dataclass(frozen=True, slots=True)
class CoverTitle:
    title: str
    count: str
    subtitle: str
    licence: str
    title_font: FontChoice
    text_font: FontChoice

    @property
    def is_empty(self) -> bool:
        return not any(line.strip() for line in (self.title, self.count, self.subtitle, self.licence))


def title_from_folder_name(name: str) -> str:
    """The bundle's title from its folder: "01. Watercolor Flowers" gives "Watercolor Flowers"."""
    stripped = _LEADING_NUMBER.sub("", name).strip()
    return stripped or name.strip()


def count_line(image_count: int, noun: str = "Clipart") -> str:
    return f"{image_count} {noun}"


@dataclass(frozen=True, slots=True)
class _Line:
    text: str
    font: ImageFont.FreeTypeFont
    colour: tuple[int, int, int]
    width: int
    # From the top of the text's box to its bottom, as drawn.
    height: int
    # The gap above the line, before the first line none.
    space_above: int


def draw_title_panel(cover: Image.Image, title: CoverTitle) -> Image.Image:
    """The cover with the title panel drawn over its centre."""
    if title.is_empty:
        return cover
    unit = min(cover.size)
    padding = round(unit * _PADDING)
    max_text_width = round(cover.width * _MAX_PANEL_WIDTH) - 2 * padding

    lines = _layout_lines(title, unit, max_text_width)
    text_width = max(line.width for line in lines)
    text_height = sum(line.space_above + line.height for line in lines)
    panel_width = min(round(cover.width * _MAX_PANEL_WIDTH), max(round(cover.width * _MIN_PANEL_WIDTH), text_width + 2 * padding))
    panel_height = text_height + 2 * padding
    left = (cover.width - panel_width) // 2
    top = (cover.height - panel_height) // 2
    box = (left, top, left + panel_width, top + panel_height)

    result = cover.convert("RGBA")
    result = Image.alpha_composite(result, _shadow(result.size, box, unit))
    draw = ImageDraw.Draw(result)
    draw.rounded_rectangle(box, radius=round(unit * _RADIUS), fill=PANEL, outline=INK, width=max(1, round(unit * _BORDER)))

    y = top + padding
    centre = cover.width / 2
    for line in lines:
        y += line.space_above
        # Anchored at the middle of the font's ascender line, so lines centre
        # exactly and sit at the font's own spacing.
        draw.text((centre, y), line.text, font=line.font, fill=line.colour, anchor="ma")
        y += line.height
    return result.convert(cover.mode) if cover.mode != "RGBA" else result


def _layout_lines(title: CoverTitle, unit: int, max_width: int) -> list[_Line]:
    lines: list[_Line] = []
    shrink = 1.0
    if title.title.strip():
        title_size = round(unit * _TITLE_SIZE)
        lines += _title_lines(title.title.strip(), title.title_font, title_size, max_width)
        shrink = max(_SMALLEST_TEXT_SHRINK, min(1.0, lines[0].font.size / title_size))
    for text, size, colour, gap in (
        (title.count, _COUNT_SIZE, INK, 0.5),
        (title.subtitle, _SUBTITLE_SIZE, INK, 0.3),
        (title.licence, _LICENCE_SIZE, GREY, 0.6),
    ):
        if text.strip():
            line = _fitted_line(text.strip(), title.text_font, round(unit * size * shrink), max_width, colour)
            lines.append(_with_space(line, round(line.font.size * gap) if lines else 0))
    return lines


def _title_lines(text: str, font_choice: FontChoice, size: int, max_width: int) -> list[_Line]:
    """The title wrapped onto at most two lines, at the largest size that fits."""
    smallest = max(1, round(size * _SMALLEST_SHRINK))
    while True:
        font = font_choice.load(size)
        wrapped = _wrap(text, font, max_width)
        fits = len(wrapped) <= _MAX_TITLE_LINES and all(_text_width(line, font) <= max_width for line in wrapped)
        if fits or size <= smallest:
            break
        size = max(smallest, round(size * 0.92))
    if len(wrapped) > _MAX_TITLE_LINES:
        # Still too long at the smallest size: the rest joins the last line, shrunk to fit.
        wrapped = [*wrapped[: _MAX_TITLE_LINES - 1], " ".join(wrapped[_MAX_TITLE_LINES - 1 :])]
    lines = []
    for index, line_text in enumerate(wrapped):
        line = _fitted_line(line_text, font_choice, size, max_width, INK)
        lines.append(_with_space(line, round(line.font.size * 0.12) if index else 0))
    return lines


def _wrap(text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    lines: list[str] = []
    for word in text.split():
        if lines and _text_width(f"{lines[-1]} {word}", font) <= max_width:
            lines[-1] = f"{lines[-1]} {word}"
        else:
            lines.append(word)
    return lines


def _fitted_line(text: str, font_choice: FontChoice, size: int, max_width: int, colour: tuple[int, int, int]) -> _Line:
    """One line, shrunk until it fits the panel's width."""
    font = font_choice.load(size)
    width = _text_width(text, font)
    if width > max_width:
        font = font_choice.load(max(1, int(size * max_width / width)))
    # The line's height comes from the font's ascent and descent, not this text's
    # letters, so "Bundle" and "acorn" sit at the same spacing.
    ascent, descent = font.getmetrics()
    return _Line(text, font, colour, _text_width(text, font), ascent + descent, 0)


def _with_space(line: _Line, space_above: int) -> _Line:
    return _Line(line.text, line.font, line.colour, line.width, line.height, space_above)


def _text_width(text: str, font: ImageFont.FreeTypeFont) -> int:
    left, _, right, _ = font.getbbox(text)
    return right - left


def _shadow(size: tuple[int, int], box: tuple[int, int, int, int], unit: int) -> Image.Image:
    """A soft shadow below the panel, so it lifts off a busy collage."""
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    offset = round(unit * _SHADOW)
    left, top, right, bottom = box
    ImageDraw.Draw(layer).rounded_rectangle(
        (left + offset // 2, top + offset, right + offset // 2, bottom + offset),
        radius=round(unit * _RADIUS),
        fill=(0, 0, 0, 70),
    )
    return layer.filter(ImageFilter.GaussianBlur(max(1, offset)))
