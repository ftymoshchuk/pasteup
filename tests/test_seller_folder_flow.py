"""A seller's folder flow (#23).

Clip art is often sold with each format in a folder of its own inside the
bundle, and results saved where the seller keeps them:

    ---Clipart---/
      ---Upscale---/
        01. Watercolor Flowers/
          JPG Files/  PNG Files/
        -Done-/          upscaled copies, chosen as "Saves to"
      ---Ready---/       listing images, chosen as "Saves to"
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from pasteup.main import app
from pasteup.routes import jobs
from pasteup.services.folder_scanner import folder_format

client = TestClient(app)

RED = (220, 40, 40)
CREAM = (250, 240, 215)
SHEETS = {"page_width": 1200, "page_height": 1200, "gap": 10, "margin": 20, "format": "PNG"}


def _cutout(path: Path) -> None:
    image = Image.new("RGBA", (60, 40), (0, 0, 0, 0))
    image.paste(RED + (255,), (10, 10, 50, 30))
    image.save(path)


def _on_cream(path: Path) -> None:
    """The JPG a seller ships beside a cutout: here on cream, so it shows
    whether the JPG came from this file or from flattening the PNG."""
    image = Image.new("RGB", (60, 40), CREAM)
    image.paste(RED, (10, 10, 50, 30))
    image.save(path, quality=95)


def _bundle(folder: Path, count: int, *, png: str | None = "PNG Files", jpg: str | None = "JPG Files") -> Path:
    for name, make, extension in ((png, _cutout, "png"), (jpg, _on_cream, "jpg")):
        if name:
            (folder / name).mkdir(parents=True)
            for index in range(1, count + 1):
                make(folder / name / f"flower_{index:02}.{extension}")
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _scan(folder: Path, **fields) -> dict:
    response = client.post("/api/jobs/scan-folder", json={"folder_path": str(folder), **fields})
    assert response.status_code == 200, response.text
    return response.json()


def _batch(parent: Path, output: Path, picks: list[Path], **fields) -> dict:
    return {
        "parent_folder_path": str(parent),
        "created_output_root_path": str(output),
        "selected_subfolders": [str(pick) for pick in picks],
        **fields,
    }


@pytest.mark.parametrize(
    ("name", "image_format"),
    [
        ("PNG Files", "png"),
        ("png", "png"),
        ("PNGs", "png"),
        ("png_files", "png"),
        ("PNG images", "png"),
        ("JPG Files", "jpg"),
        ("JPEG", "jpg"),
        ("jpeg files", "jpg"),
        ("JPGs", "jpg"),
        ("Extras", None),
        ("SVG Files", None),
        ("PNG Files old", None),
        ("Bonus PNG", None),
    ],
)
def test_format_folders_are_known_by_name(name: str, image_format: str | None) -> None:
    assert folder_format(name) == image_format


def test_a_bundle_with_format_folders_scans_as_its_png_folder(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path / "01. Watercolor Flowers", 5)

    result = _scan(bundle)

    assert result["valid"] is True
    assert result["image_count"] == 5
    assert result["image_folders"] == ["PNG Files"]
    assert all(name.endswith(".png") for name in result["sample_files"])
    assert result["available_subfolders"] == []


def test_the_jpg_folder_is_used_when_there_is_no_png_folder(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path / "bundle", 4, png=None, jpg="JPG")

    result = _scan(bundle)

    assert (result["valid"], result["image_count"], result["image_folders"]) == (True, 4, ["JPG"])


def test_loose_images_are_used_before_format_folders(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path / "bundle", 5)
    for index in range(3):
        _cutout(bundle / f"loose_{index}.png")

    result = _scan(bundle)

    assert (result["image_count"], result["image_folders"]) == (3, [])


def test_many_bundles_check_passes_for_bundles_with_format_folders(tmp_path: Path) -> None:
    parent = tmp_path / "---Upscale---"
    bundles = [_bundle(parent / "01. Watercolor Flowers", 3), _bundle(parent / "02. Spooky Halloween", 2)]

    response = client.post(
        "/api/jobs/scan-selected-batch-folders",
        json={"parent_folder_path": str(parent), "selected_subfolders": [str(bundle) for bundle in bundles]},
    )

    assert response.status_code == 200
    assert [(r["display_name"], r["image_count"]) for r in response.json()["scanned_folders"]] == [
        ("01. Watercolor Flowers", 3),
        ("02. Spooky Halloween", 2),
    ]


def test_sheets_and_covers_show_each_item_once_from_the_png_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bundle = _bundle(tmp_path / "bundle", 5)
    used_by_cover: list[str] = []
    compose = jobs.compose_cover_collage

    def compose_noting_images(image_paths, *args, **kwargs):
        used_by_cover.extend(image_paths)
        return compose(image_paths, *args, **kwargs)

    monkeypatch.setattr(jobs, "compose_cover_collage", compose_noting_images)

    sheets = client.post(
        "/api/jobs/generate",
        json={"folder_path": str(bundle), "output_path": str(tmp_path / "out"), "include_partial_page": True, **SHEETS},
    )
    cover = client.post(
        "/api/jobs/generate-cover-collage",
        json={"folder_path": str(bundle), "output_path": str(tmp_path / "out"), **SHEETS},
    )

    assert sheets.status_code == 200, sheets.text
    assert sheets.json()["total_images"] == 5
    assert cover.status_code == 200, cover.text
    assert sorted(used_by_cover) == sorted(str(path) for path in (bundle / "PNG Files").iterdir())


def test_upscaling_copies_each_format_folder_in_its_own_format(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path / "01. Watercolor Flowers", 2)
    output = tmp_path / "-Done-" / bundle.name

    response = client.post(
        "/api/jobs/upscale-images",
        json={"folder_path": str(bundle), "output_path": str(output), "scale": 2, "dpi": 300},
    )

    assert response.status_code == 200, response.text
    result = response.json()
    assert result["own_format"] is True
    assert result["total_images"] == 4
    assert result["same_name_files"] == []
    assert result["message"].startswith("Upscaled 4 image(s) 2x, each in its own format: 2 PNG and 2 JPG.")
    assert (result["output_path"], result["png_folder"], result["jpg_folder"]) == (
        str(output),
        str(output / "PNG"),
        str(output / "JPG"),
    )
    assert sorted(path.relative_to(output).as_posix() for path in output.rglob("*.*")) == [
        "JPG/flower_01.jpg",
        "JPG/flower_02.jpg",
        "PNG/flower_01.png",
        "PNG/flower_02.png",
    ]
    with Image.open(output / "PNG" / "flower_01.png") as png:
        assert png.size == (120, 80)
        assert png.mode == "RGBA"
        assert png.getpixel((0, 0))[3] == 0
        assert round(png.info["dpi"][0]) == 300
    # Upscaled from the seller's own JPG, cream background and all, rather
    # than made by flattening the PNG onto white.
    with Image.open(output / "JPG" / "flower_01.jpg") as jpg:
        assert jpg.size == (120, 80)
        assert all(abs(a - b) <= 6 for a, b in zip(jpg.getpixel((2, 2)), CREAM))


def test_a_bundle_with_only_a_png_folder_gets_only_pngs(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path / "bundle", 2, jpg=None)
    output = tmp_path / "out"

    result = client.post(
        "/api/jobs/upscale-images",
        json={"folder_path": str(bundle), "output_path": str(output), "scale": 2},
    ).json()

    assert (result["total_images"], result["png_folder"], result["jpg_folder"]) == (2, str(output / "PNG"), "")
    assert not (output / "JPG").exists()


def test_the_output_folder_inside_the_scanned_folder_is_no_bundle(tmp_path: Path) -> None:
    parent = tmp_path / "---Upscale---"
    bundles = [_bundle(parent / "01. Watercolor Flowers", 2), _bundle(parent / "02. Spooky Halloween", 1)]
    done = parent / "-Done-"
    _bundle(done / "00. Last week's bundle", 1)

    without = _scan(parent)
    left_out = _scan(parent, output_folder_path=str(done))

    assert [s["display_name"] for s in without["available_subfolders"]] == [
        "-Done-",
        "01. Watercolor Flowers",
        "02. Spooky Halloween",
    ]
    assert [s["display_name"] for s in left_out["available_subfolders"]] == [
        "01. Watercolor Flowers",
        "02. Spooky Halloween",
    ]
    # Making images leaves it out the same way, so it can't be picked.
    picked = client.post("/api/jobs/upscale-images-batch", json=_batch(parent, done, [*bundles, done], scale=2))
    assert picked.status_code == 400
    assert "not part of the detected child folders" in picked.json()["detail"]


def test_an_output_folder_elsewhere_leaves_a_bundle_of_the_same_name_in(tmp_path: Path) -> None:
    """The output folder used to be left out by name, wherever it was."""
    parent = tmp_path / "clip-art"
    _bundle(parent / "Ready", 1)
    _bundle(parent / "Other", 1)

    result = client.post(
        "/api/jobs/generate-all-folders",
        json={"parent_folder_path": str(parent), "created_output_root_path": str(tmp_path / "Ready"), **SHEETS},
    )

    assert result.status_code == 200, result.text
    assert [r["folder_name"] for r in result.json()["bundle_results"]] == ["Other", "Ready"]


def test_the_whole_flow_from_upscale_to_ready(tmp_path: Path) -> None:
    clipart = tmp_path / "---Clipart---"
    upscale, ready = clipart / "---Upscale---", clipart / "---Ready---"
    bundles = [_bundle(upscale / "01. Watercolor Flowers", 3), _bundle(upscale / "02. Spooky Halloween", 2)]
    done = upscale / "-Done-"

    # Part 1: every bundle in ---Upscale--- upscaled into -Done-.
    assert [s["display_name"] for s in _scan(upscale, output_folder_path=str(done))["available_subfolders"]] == [
        bundle.name for bundle in bundles
    ]
    upscaled = client.post("/api/jobs/upscale-images-batch", json=_batch(upscale, done, bundles, scale=2, dpi=300))
    assert upscaled.status_code == 200, upscaled.text
    assert [(r["folder_name"], r["total_images"]) for r in upscaled.json()["bundle_results"]] == [
        ("01. Watercolor Flowers", 6),
        ("02. Spooky Halloween", 4),
    ]
    assert sorted(path.relative_to(done).as_posix() for path in done.glob("*/*")) == [
        "01. Watercolor Flowers/JPG",
        "01. Watercolor Flowers/PNG",
        "02. Spooky Halloween/JPG",
        "02. Spooky Halloween/PNG",
    ]

    # Parts 2-4: listing images made from -Done- into ---Ready---.
    done_bundles = [done / bundle.name for bundle in bundles]
    assert [(s["display_name"]) for s in _scan(done, output_folder_path=str(ready))["available_subfolders"]] == [
        bundle.name for bundle in bundles
    ]
    assert [(_scan(bundle)["image_count"], _scan(bundle)["image_folders"]) for bundle in done_bundles] == [
        (3, ["PNG"]),
        (2, ["PNG"]),
    ]
    covers = client.post("/api/jobs/generate-cover-collage-batch", json=_batch(done, ready, done_bundles, **SHEETS))
    sheets = client.post(
        "/api/jobs/generate-all-folders",
        json=_batch(done, ready, done_bundles, include_partial_page=True, **SHEETS),
    )
    assert covers.status_code == sheets.status_code == 200
    assert sorted(path.relative_to(ready).as_posix() for path in ready.rglob("*.png")) == [
        "01. Watercolor Flowers/cover_collage_001.png",
        "01. Watercolor Flowers/page_001.png",
        "02. Spooky Halloween/cover_collage_001.png",
        "02. Spooky Halloween/page_001.png",
    ]
