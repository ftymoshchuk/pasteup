"""Showcase sheets (#24): every image side by side, filling each page.

The 4x3 grid gives each image the same cell; on a square page the cells are
tall, wide pieces float in white, and images that don't fill a last page are
left out by default. A showcase places every image, whole, in rows that fill
the page, shared evenly over the fewest pages that hold them.
"""

import random
from itertools import combinations
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from pasteup.main import app
from pasteup.services.showcase import compose_showcase, content_box, layout_page, split_into_pages

client = TestClient(app)

PAGE, MARGIN, GAP = 3000, 60, 30
RED = (220, 40, 40)


def _clip_art_shapes(count: int, seed: int) -> list[float]:
    """Width / height of trimmed clip art: mostly squarish, some tall, some wide."""
    rng = random.Random(seed)
    return [
        rng.choice([rng.uniform(0.75, 1.3), rng.uniform(0.45, 0.75), rng.uniform(1.3, 2.2)]) for _ in range(count)
    ]


def _cutout(path: Path, size: tuple[int, int], padding: int = 0) -> None:
    """A red shape on a transparent canvas, with ``padding`` of nothing round it."""
    image = Image.new("RGBA", (size[0] + 2 * padding, size[1] + 2 * padding), (0, 0, 0, 0))
    image.paste(RED + (255,), (padding, padding, padding + size[0], padding + size[1]))
    image.save(path)


@pytest.mark.parametrize(
    ("count", "per_page", "sizes"),
    [
        (0, 12, []),
        (1, 12, [1]),
        (12, 12, [12]),
        (13, 12, [7, 6]),
        (14, 12, [7, 7]),
        (40, 12, [10, 10, 10, 10]),
        (25, 12, [9, 8, 8]),
        (5, 1, [1, 1, 1, 1, 1]),
    ],
)
def test_images_are_shared_evenly_over_the_fewest_pages(count: int, per_page: int, sizes: list[int]) -> None:
    pages = split_into_pages(count, per_page)

    assert [len(page) for page in pages] == sizes
    assert [i for page in pages for i in page] == list(range(count))


@pytest.mark.parametrize("count", [1, 2, 5, 7, 12, 13, 40])
def test_every_image_is_placed_once_whole_and_apart(count: int) -> None:
    for seed in range(15):
        shapes = _clip_art_shapes(count, seed)
        for page in split_into_pages(count, 12):
            aspects = [shapes[i] for i in page]
            layout = layout_page(aspects, page_width=PAGE, page_height=PAGE, margin=MARGIN, gap=GAP)

            assert sorted(p.index for p in layout.placements) == list(range(len(aspects)))
            for p in layout.placements:
                # Inside the margins.
                assert MARGIN - 1 <= p.x and p.x + p.width <= PAGE - MARGIN + 1
                assert MARGIN - 1 <= p.y and p.y + p.height <= PAGE - MARGIN + 1
                # Its own shape, so nothing is cropped or stretched.
                assert p.width / p.height == pytest.approx(aspects[p.index], rel=0.02, abs=2 / p.height)
            for a, b in combinations(layout.placements, 2):
                apart_x = a.x + a.width + GAP - 1 <= b.x or b.x + b.width + GAP - 1 <= a.x
                apart_y = a.y + a.height + GAP - 1 <= b.y or b.y + b.height + GAP - 1 <= a.y
                assert apart_x or apart_y, (a, b)


@pytest.mark.parametrize("count", [7, 12, 13, 14, 40])
def test_pages_are_filled_with_no_big_empty_band(count: int) -> None:
    """The numbers a 4x3 grid on a square page can't reach: there, a wide
    piece leaves over half its cell white, and 13 images make a page of one."""
    for seed in range(20):
        shapes = _clip_art_shapes(count, seed)
        for page in split_into_pages(count, 12):
            aspects = [shapes[i] for i in page]
            layout = layout_page(aspects, page_width=PAGE, page_height=PAGE, margin=MARGIN, gap=GAP)
            placements = layout.placements

            # A few mixes can't do better whatever the order: two wide pieces
            # and four square ones leave bands, or one oversized row.
            assert layout.fill >= 0.55
            bands = (
                min(p.y for p in placements) - MARGIN,
                PAGE - MARGIN - max(p.y + p.height for p in placements),
                min(p.x for p in placements) - MARGIN,
                PAGE - MARGIN - max(p.x + p.width for p in placements),
            )
            assert max(bands) <= 0.2 * PAGE, bands
            # Rows (or columns) come out of a similar size, and no piece is
            # dwarfed by the rest. Floors a little under the worst seen.
            assert layout.evenness >= 0.5
            areas = sorted(p.width * p.height for p in placements)
            assert areas[0] / areas[len(areas) // 2] >= 0.35


def test_pieces_that_line_up_badly_can_stand_in_columns() -> None:
    """Two tall pieces and three wide ones: in rows the page is 63% covered,
    stacked in columns, as a masonry wall, 80%."""
    shapes = [0.68, 0.6, 1.28, 1.98, 1.78]

    layout = layout_page(shapes, page_width=PAGE, page_height=PAGE, margin=MARGIN, gap=GAP)

    assert layout.columns is True
    assert layout.fill >= 0.75
    # Pieces stacked in a column share its width.
    widths_by_column: dict[int, set[int]] = {}
    for p in layout.placements:
        widths_by_column.setdefault(p.x, set()).add(p.width)
    assert all(len(widths) == 1 for widths in widths_by_column.values())


def test_the_same_images_always_get_the_same_sheet() -> None:
    shapes = _clip_art_shapes(9, seed=3)

    first = layout_page(shapes, page_width=PAGE, page_height=PAGE, margin=MARGIN, gap=GAP)
    second = layout_page(shapes, page_width=PAGE, page_height=PAGE, margin=MARGIN, gap=GAP)

    assert first == second


def test_a_margin_or_gap_that_leaves_no_room_is_refused() -> None:
    with pytest.raises(ValueError, match="margin"):
        layout_page([1.0], page_width=100, page_height=100, margin=60, gap=10)
    with pytest.raises(ValueError, match="gap"):
        layout_page([1.0, 1.0], page_width=100, page_height=100, margin=0, gap=100)


def test_content_box_trims_a_cutout_s_transparent_margin_and_an_image_s_white_one() -> None:
    cutout = Image.new("RGBA", (100, 80), (0, 0, 0, 0))
    cutout.paste(RED + (255,), (20, 10, 70, 50))
    cutout.putpixel((5, 5), (0, 0, 0, 4))  # A faint speck of halo is not content.
    on_white = Image.new("RGB", (100, 80), (255, 255, 255))
    on_white.paste((250, 250, 252), (0, 0, 100, 5))  # Nor is near-white.
    on_white.paste(RED, (30, 20, 60, 70))

    assert content_box(cutout) == (20, 10, 70, 50)
    assert content_box(on_white) == (30, 20, 60, 70)
    assert content_box(Image.new("RGBA", (40, 30), (0, 0, 0, 0))) == (0, 0, 40, 30)


def test_compose_places_every_image_trimmed_over_white(tmp_path: Path) -> None:
    shapes = [(400, 400), (800, 300), (300, 700), (500, 500), (600, 400), (350, 350), (900, 400)]
    paths = []
    for index, size in enumerate(shapes):
        path = tmp_path / f"art_{index}.png"
        _cutout(path, size, padding=150)
        paths.append(str(path))
    (tmp_path / "broken.png").write_bytes(b"not an image")
    paths.append(str(tmp_path / "broken.png"))

    pages, summary = compose_showcase(paths, 1200, 1200, margin=20, gap=10, images_per_page=4)

    assert [page.size for page in pages] == [(1200, 1200), (1200, 1200)]
    assert (summary.total_images_placed, summary.total_images_skipped, summary.total_images_dropped) == (7, 1, 0)
    assert summary.skipped_files == ["broken.png"]
    for page in pages:
        assert page.mode == "RGB"
        colors = {color for _, color in page.getcolors(maxcolors=1 << 20)}
        # Cutouts land on white, never on black, and their padding is gone:
        # red reaches close to the margin on some side.
        assert (0, 0, 0) not in colors
        red = page.point(lambda value: 255 if value > 200 else 0).split()[0]
        green = page.point(lambda value: 255 if value < 100 else 0).split()[1]
        box = Image.composite(red, Image.new("L", page.size, 0), green).getbbox()
        assert box is not None
        assert min(box[0] - 20, box[1] - 20, 1180 - box[2], 1180 - box[3]) < 200


def test_the_api_makes_showcase_sheets_with_every_image(tmp_path: Path) -> None:
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    for index in range(14):
        _cutout(bundle / f"art_{index:02}.png", (300 + 37 * index % 400, 300), padding=40)

    response = client.post(
        "/api/jobs/generate",
        json={
            "folder_path": str(bundle),
            "output_path": str(tmp_path / "out"),
            "page_width": 1500,
            "page_height": 1500,
            "gap": 20,
            "margin": 40,
            "format": "PNG",
            "layout": "showcase",
        },
    )

    assert response.status_code == 200, response.text
    result = response.json()
    # 14 make two sheets of 7, with nothing left out and no part-filled
    # page asked for.
    assert (result["pages_generated"], result["total_images"], result["images_dropped"]) == (2, 14, 0)
    assert sorted(Path(path).name for path in result["output_files"]) == ["page_001.png", "page_002.png"]


def test_many_bundles_can_be_made_as_showcase_sheets(tmp_path: Path) -> None:
    parent = tmp_path / "bundles"
    for name, count in (("a", 13), ("b", 3)):
        (parent / name).mkdir(parents=True)
        for index in range(count):
            _cutout(parent / name / f"art_{index:02}.png", (300, 200 + 30 * index))

    response = client.post(
        "/api/jobs/generate-all-folders",
        json={
            "parent_folder_path": str(parent),
            "created_output_root_path": str(tmp_path / "out"),
            "page_width": 1000,
            "page_height": 1000,
            "gap": 10,
            "margin": 20,
            "format": "PNG",
            "layout": "showcase",
            "images_per_page": 7,
        },
    )

    assert response.status_code == 200, response.text
    assert [(r["folder_name"], r["pages_generated"], r["total_images"]) for r in response.json()["bundle_results"]] == [
        ("a", 2, 13),
        ("b", 1, 3),
    ]


@pytest.mark.parametrize("images_per_page", [0, 31])
def test_images_per_page_must_be_1_to_30(tmp_path: Path, images_per_page: int) -> None:
    response = client.post(
        "/api/jobs/generate",
        json={
            "folder_path": str(tmp_path),
            "output_path": str(tmp_path / "out"),
            "page_width": 1000,
            "page_height": 1000,
            "gap": 10,
            "margin": 20,
            "format": "PNG",
            "layout": "showcase",
            "images_per_page": images_per_page,
        },
    )

    assert response.status_code == 422
