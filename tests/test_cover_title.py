"""The cover's title panel, the fonts it can use, and previewing a cover before
saving it (issue #25's title, on today's layouts).

A seller's cover had no title. Now it carries a panel over its centre with the
bundle's title, its count, a subtitle and a small line, in fonts they choose
from Pasteup's own and those installed on the computer, previewed small and
saved exactly as previewed.
"""

import base64
import io
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageChops, ImageStat

from pasteup.main import app
from pasteup.models.schemas import CoverTitleOptions
from pasteup.routes.jobs import _cover_title
from pasteup.services import fonts
from pasteup.services.cover_title import CoverTitle, _layout_lines, draw_title_panel, title_from_folder_name
from pasteup.services.fonts import BUNDLED_FONTS, DEFAULT_TEXT_FONT, DEFAULT_TITLE_FONT, find_font

client = TestClient(app)


def _bundle(folder: Path, count: int = 9) -> Path:
    folder.mkdir(parents=True)
    for index in range(count):
        Image.new("RGB", (300, 300), (40 + index * 20, 120, 200 - index * 15)).save(folder / f"art {index:02}.png")
    return folder


def _title(text="Watercolor Flowers", count="9 Clipart", subtitle="Clipart Bundle", licence="Commercial License"):
    return CoverTitle(text, count, subtitle, licence, find_font(DEFAULT_TITLE_FONT), find_font(DEFAULT_TEXT_FONT))


def _cover_request(folder: Path, output: Path, **overrides) -> dict:
    return {
        "folder_path": str(folder),
        "output_path": str(output),
        "page_width": 600,
        "page_height": 600,
        "format": "PNG",
        "dpi": 300,
        "collage_template": "randomized-grid",
        **overrides,
    }


def _image(data_url: str) -> Image.Image:
    return Image.open(io.BytesIO(base64.b64decode(data_url.split(",", 1)[1]))).convert("RGB")


# The title from the folder


@pytest.mark.parametrize(
    ("folder", "title"),
    [
        ("01. Watercolor Flowers", "Watercolor Flowers"),
        ("1 - Spooky Halloween", "Spooky Halloween"),
        ("01_Boho Rainbows", "Boho Rainbows"),
        ("01 Watercolor Flowers", "Watercolor Flowers"),
        ("3) Cats", "Cats"),
        # A number that is part of the title stays.
        ("12 Days of Christmas", "12 Days of Christmas"),
        ("2024 Planner", "2024 Planner"),
        ("Plain Name", "Plain Name"),
    ],
)
def test_the_title_is_the_folders_name_without_its_number(folder: str, title: str) -> None:
    assert title_from_folder_name(folder) == title


def test_a_null_title_and_count_are_the_bundles_own(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path / "07. Boho Rainbows", count=5)

    title = _cover_title(CoverTitleOptions(), bundle)

    assert (title.title, title.count, title.subtitle, title.licence) == (
        "Boho Rainbows",
        "5 Clipart",
        "Clipart Bundle",
        "Commercial License",
    )
    assert (title.title_font.id, title.text_font.id) == (DEFAULT_TITLE_FONT, DEFAULT_TEXT_FONT)
    assert _cover_title(None, bundle) is None


# The panel


def test_the_panel_sits_over_the_centre_and_leaves_the_edges(tmp_path: Path) -> None:
    cover = Image.new("RGB", (900, 900), (200, 60, 60))

    titled = draw_title_panel(cover, _title())

    assert titled.size == cover.size and titled.mode == "RGB"
    assert titled.getpixel((450, 450)) != cover.getpixel((450, 450))
    for corner in ((5, 5), (894, 5), (5, 894), (894, 894)):
        assert titled.getpixel(corner) == cover.getpixel(corner)


def test_empty_lines_are_left_out_and_no_title_draws_nothing() -> None:
    cover = Image.new("RGB", (600, 600), (200, 60, 60))

    assert draw_title_panel(cover, _title("", "", "", "")) is cover
    assert [line.text for line in _layout_lines(_title(count="", licence=""), 600, 400)] == [
        "Watercolor Flowers",
        "Clipart Bundle",
    ]


def test_a_long_title_fits_on_two_lines_and_stays_the_biggest() -> None:
    long = _title("Spooky Halloween Watercolor Pumpkins and Ghosts Mega Bundle With Extras", "120 Clipart")

    lines = _layout_lines(long, 1000, 600)

    title_lines = [line for line in lines if line.font.path == str(BUNDLED_FONTS[0].path)]
    assert len(title_lines) <= 2
    assert all(line.width <= 600 for line in lines)
    assert min(line.font.size for line in title_lines) > max(line.font.size for line in lines if line not in title_lines)


# Fonts


def test_pasteups_own_fonts_draw() -> None:
    for font in BUNDLED_FONTS:
        assert font.load(40).getname() == (font.family, font.style)


@pytest.mark.parametrize(
    ("platform", "environ", "expected"),
    [
        ("darwin", {"HOME": "/Users/ann"}, ["/System/Library/Fonts", "/Library/Fonts", "/Users/ann/Library/Fonts"]),
        (
            "win32",
            {"WINDIR": r"C:\Windows", "LOCALAPPDATA": r"C:\Users\ann\AppData\Local", "HOME": "/x"},
            [r"C:\Windows/Fonts", r"C:\Users\ann\AppData\Local/Microsoft/Windows/Fonts"],
        ),
        (
            "linux",
            {"HOME": "/home/ann"},
            ["/usr/share/fonts", "/usr/local/share/fonts", "/home/ann/.local/share/fonts", "/home/ann/.fonts"],
        ),
    ],
)
def test_installed_fonts_are_looked_for_where_each_system_keeps_them(platform, environ, expected) -> None:
    assert [folder.as_posix() for folder in fonts.font_folders(platform, environ)] == [
        Path(path).as_posix() for path in expected
    ]


def test_installed_fonts_are_listed_once_and_files_that_arent_fonts_are_skipped(tmp_path: Path) -> None:
    folder = tmp_path / "Fonts"
    (folder / "nested").mkdir(parents=True)
    # Pasteup's own face installed again, under another file name: listed once.
    shutil.copy(BUNDLED_FONTS[1].path, folder / "nested" / "PatrickHand.ttf")
    (folder / "broken.ttf").write_bytes(b"not a font")
    system_fonts = sorted(Path("/usr/share/fonts").rglob("*.ttf"))[:1] if Path("/usr/share/fonts").is_dir() else []
    for path in system_fonts:
        shutil.copy(path, folder / path.name)

    catalogue = fonts._build_catalogue([folder, tmp_path / "missing"])

    names = [font.name for font in catalogue.values()]
    assert names[:2] == [BUNDLED_FONTS[0].name, BUNDLED_FONTS[1].name]
    assert names.count("Patrick Hand") == 1
    assert len(catalogue) == 2 + len(system_fonts)
    for font in list(catalogue.values())[2:]:
        assert font.source == "installed" and font.id == f"installed:{folder / font.path.name}#0"


def test_a_font_the_page_names_must_be_in_the_list() -> None:
    assert find_font(DEFAULT_TITLE_FONT) is BUNDLED_FONTS[0]
    assert find_font("installed:/etc/passwd#0") is None


def test_the_font_list_puts_pasteups_own_first() -> None:
    body = client.get("/api/jobs/fonts").json()

    assert body["fonts"][:2] == [
        {"id": "bundled:caveat-bold", "name": "Caveat Bold", "source": "bundled"},
        {"id": "bundled:patrick-hand", "name": "Patrick Hand", "source": "bundled"},
    ]
    assert (body["default_title_font"], body["default_text_font"]) == (DEFAULT_TITLE_FONT, DEFAULT_TEXT_FONT)
    assert all(font["source"] == "installed" for font in body["fonts"][2:])


# Preview, then save


def test_the_cover_carries_the_title_panel(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path / "01. Watercolor Flowers")
    plain = client.post("/api/jobs/generate-cover-collage", json=_cover_request(bundle, tmp_path / "a", seed=11)).json()
    titled = client.post(
        "/api/jobs/generate-cover-collage", json=_cover_request(bundle, tmp_path / "b", seed=11, cover_title={})
    ).json()

    with Image.open(plain["output_files"][0]) as before, Image.open(titled["output_files"][0]) as after:
        difference = ImageChops.difference(before.convert("RGB"), after.convert("RGB")).getbbox()
    # The same images; only the centre differs, where the panel is.
    assert difference is not None
    left, top, right, bottom = difference
    assert left > 0 and top > 0 and right < 600 and bottom < 600


def test_a_preview_is_small_and_saving_its_seed_gives_that_cover(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path / "01. Watercolor Flowers")
    request = _cover_request(bundle, tmp_path / "out", page_width=1800, page_height=1800, cover_title={})

    preview = client.post("/api/jobs/preview-cover-collage", json=request).json()
    saved = client.post("/api/jobs/generate-cover-collage", json={**request, "seed": preview["seed"]}).json()

    assert (preview["width"], preview["height"]) == (900, 900)
    assert preview["image"].startswith("data:image/jpeg;base64,")
    assert saved["seed"] == preview["seed"]
    with Image.open(saved["output_files"][0]) as full:
        shrunk = full.convert("RGB").resize((900, 900))
    # The same cover, drawn at two sizes: only resampling and JPEG noise differ.
    mean = ImageStat.Stat(ImageChops.difference(_image(preview["image"]), shrunk).convert("L")).mean[0]
    assert mean < 6


def test_the_same_seed_makes_the_same_cover_and_shuffle_another(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path / "bundle", count=14)

    def cover(seed: int, output: str) -> Image.Image:
        body = client.post("/api/jobs/generate-cover-collage", json=_cover_request(bundle, tmp_path / output, seed=seed)).json()
        return Image.open(body["output_files"][0]).convert("RGB")

    assert ImageChops.difference(cover(5, "a"), cover(5, "b")).getbbox() is None
    assert ImageChops.difference(cover(5, "c"), cover(6, "d")).getbbox() is not None


def test_a_font_no_longer_on_the_computer_is_refused(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path / "bundle")
    request = _cover_request(bundle, tmp_path / "out", cover_title={"title_font": "installed:/gone/Font.ttf#0"})

    for route in ("/api/jobs/preview-cover-collage", "/api/jobs/generate-cover-collage"):
        response = client.post(route, json=request)
        assert response.status_code == 400
        assert response.json()["detail"] == "The title font isn't on this computer any more. Choose another."


def test_the_folder_check_suggests_the_title_and_count(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path / "03. Spooky Halloween", count=4)

    body = client.post("/api/jobs/scan-folder", json={"folder_path": str(bundle)}).json()

    assert (body["suggested_title"], body["suggested_count"]) == ("Spooky Halloween", "4 Clipart")


def test_many_bundles_each_get_a_cover_with_a_title(tmp_path: Path) -> None:
    parent = tmp_path / "bundles"
    for name in ("01. One", "02. Two"):
        _bundle(parent / name, count=3)

    response = client.post(
        "/api/jobs/generate-cover-collage-batch",
        json={
            "parent_folder_path": str(parent),
            "created_output_root_path": str(tmp_path / "out"),
            "selected_subfolders": [str(parent / "01. One"), str(parent / "02. Two")],
            "page_width": 600,
            "page_height": 600,
            "format": "PNG",
            "dpi": 300,
            "cover_title": {"subtitle": "Clipart Set"},
        },
    )

    assert response.status_code == 200, response.text
    assert [result["pages_generated"] for result in response.json()["bundle_results"]] == [1, 1]
