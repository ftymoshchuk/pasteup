"""Changing only the format, or saving only one: the upscale job at scale 1,
and its `save_as` choice (POST /api/jobs/upscale-images and its batch and run
counterparts).

A seller with a bundle of PNGs often wants a JPG of each too, at the same size,
without making sheets first.
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from pasteup.main import app

client = TestClient(app)

RED = (220, 40, 40)


def _cutout(path: Path, size: tuple[int, int] = (50, 40)) -> None:
    image = Image.new("RGBA", size, (0, 0, 0, 0))
    image.paste(RED + (255,), (10, 10, 40, 30))
    image.save(path)


def _photo(path: Path, size: tuple[int, int] = (40, 30)) -> None:
    Image.new("RGB", size, (90, 160, 220)).save(path, quality=80)


def _convert(folder: Path, output: Path, **overrides) -> dict:
    response = client.post(
        "/api/jobs/upscale-images",
        json={"folder_path": str(folder), "output_path": str(output), "scale": 1, "dpi": 300, **overrides},
    )
    assert response.status_code == 200, response.text
    return response.json()


def _files(folder: Path) -> list[str]:
    return sorted(path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file())


def test_pngs_get_a_jpg_each_at_the_same_size(tmp_path: Path) -> None:
    source = tmp_path / "bundle"
    source.mkdir()
    _cutout(source / "fox.png")
    _cutout(source / "owl.png", (64, 48))
    output = tmp_path / "out"

    result = _convert(source, output, save_as="jpg")

    assert result["success"] is True
    assert result["save_as"] == "jpg"
    assert _files(output) == ["JPG/fox.jpg", "JPG/owl.jpg"]
    assert result["png_folder"] == ""
    assert result["jpg_folder"] == str(output / "JPG")
    assert result["message"] == "Saved 2 image(s) at the same size, as JPG."
    with Image.open(output / "JPG" / "owl.jpg") as jpg:
        assert jpg.size == (64, 48)
        assert jpg.format == "JPEG"
        # Transparency lands on white, not black.
        assert jpg.convert("RGB").getpixel((0, 0)) == (255, 255, 255)
        assert round(jpg.info["dpi"][0]) == 300


def test_an_image_already_in_that_format_is_copied_as_it_is(tmp_path: Path) -> None:
    """Saving a JPG again would lose a little more of it each time. With a DPI
    asked for, only the bytes that hold it change (tests/test_dpi.py)."""
    source = tmp_path / "bundle"
    source.mkdir()
    _photo(source / "photo.jpg")
    _cutout(source / "fox.png")
    output = tmp_path / "out"

    # No DPI asked for: each keeps its own, so nothing in the file changes.
    result = _convert(source, output, save_as="both", dpi=None)

    assert _files(output) == ["JPG/fox.jpg", "JPG/photo.jpg", "PNG/fox.png", "PNG/photo.png"]
    assert (output / "JPG" / "photo.jpg").read_bytes() == (source / "photo.jpg").read_bytes()
    assert (output / "PNG" / "fox.png").read_bytes() == (source / "fox.png").read_bytes()
    assert result["message"] == "Saved 2 image(s) at the same size, each saved as PNG and JPG."


def test_a_file_that_isnt_an_image_is_not_copied(tmp_path: Path) -> None:
    source = tmp_path / "bundle"
    source.mkdir()
    _cutout(source / "fox.png")
    (source / "broken.png").write_bytes(b"not an image")
    output = tmp_path / "out"

    result = _convert(source, output, save_as="png")

    assert result["images_skipped"] == 1
    assert _files(output) == ["PNG/fox.png"]


def test_upscaling_can_save_one_format_only(tmp_path: Path) -> None:
    source = tmp_path / "bundle"
    source.mkdir()
    _photo(source / "photo.jpg")
    output = tmp_path / "out"

    result = _convert(source, output, scale=2, save_as="png")

    assert _files(output) == ["PNG/photo.png"]
    assert result["message"] == "Upscaled 1 image(s) 2x, as PNG."
    with Image.open(output / "PNG" / "photo.png") as png:
        assert png.size == (80, 60)


def test_upscaling_still_saves_both_formats_by_default(tmp_path: Path) -> None:
    source = tmp_path / "bundle"
    source.mkdir()
    _photo(source / "photo.png")
    output = tmp_path / "out"

    response = client.post(
        "/api/jobs/upscale-images", json={"folder_path": str(source), "output_path": str(output)}
    )

    assert response.json()["save_as"] == "both"
    assert _files(output) == ["JPG/photo.jpg", "PNG/photo.png"]


def _bundle_with_format_folders(root: Path, *, png: bool = True, jpg: bool = True) -> Path:
    bundle = root / "bundle"
    if png:
        (bundle / "PNG Files").mkdir(parents=True)
        _cutout(bundle / "PNG Files" / "fox.png")
    if jpg:
        (bundle / "JPG Files").mkdir(parents=True)
        _photo(bundle / "JPG Files" / "fox.jpg")
    return bundle


def test_one_format_from_a_bundle_with_format_folders_comes_from_that_folder(tmp_path: Path) -> None:
    bundle = _bundle_with_format_folders(tmp_path)
    output = tmp_path / "out"

    _convert(bundle, output, save_as="jpg", dpi=None)

    assert _files(output) == ["JPG/fox.jpg"]
    assert (output / "JPG" / "fox.jpg").read_bytes() == (bundle / "JPG Files" / "fox.jpg").read_bytes()


def test_a_format_the_bundle_has_no_folder_for_is_made_from_the_other(tmp_path: Path) -> None:
    bundle = _bundle_with_format_folders(tmp_path, jpg=False)
    output = tmp_path / "out"

    result = _convert(bundle, output, save_as="jpg")

    assert result["total_images"] == 1
    assert _files(output) == ["JPG/fox.jpg"]


def test_both_formats_from_format_folders_keep_each_in_its_own(tmp_path: Path) -> None:
    bundle = _bundle_with_format_folders(tmp_path)
    output = tmp_path / "out"

    result = _convert(bundle, output, save_as="both")

    assert result["own_format"] is True
    assert _files(output) == ["JPG/fox.jpg", "PNG/fox.png"]
    assert result["message"] == "Saved 2 image(s) at the same size, each in its own format: 1 PNG and 1 JPG."


@pytest.mark.parametrize("save_as", ["webp", "", "PNG"])
def test_only_png_jpg_or_both_can_be_asked_for(tmp_path: Path, save_as: str) -> None:
    response = client.post(
        "/api/jobs/upscale-images",
        json={"folder_path": str(tmp_path), "output_path": str(tmp_path / "out"), "save_as": save_as},
    )

    assert response.status_code == 422


def test_many_bundles_can_change_format_together(tmp_path: Path) -> None:
    parent = tmp_path / "clip-art"
    for bundle in ("bundle-a", "bundle-b"):
        (parent / bundle).mkdir(parents=True)
        _cutout(parent / bundle / "fox.png")
    output_root = tmp_path / "---Created---"

    response = client.post(
        "/api/jobs/upscale-images-batch",
        json={
            "parent_folder_path": str(parent),
            "created_output_root_path": str(output_root),
            "selected_subfolders": [str(parent / "bundle-a"), str(parent / "bundle-b")],
            "scale": 1,
            "save_as": "jpg",
        },
    )

    result = response.json()
    assert result["save_as"] == "jpg"
    assert result["generated_folders"] == 2
    assert "Saved images for 2 folder(s)." in result["message"]
    assert _files(output_root) == ["bundle-a/JPG/fox.jpg", "bundle-b/JPG/fox.jpg"]
