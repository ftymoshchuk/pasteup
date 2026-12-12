"""DPI: what a file carries, setting it without touching the pixels, and what
the folder check and upscaling say about sizes.

Sellers are asked "what DPI are these?", and want their images at 300 DPI
without them being resized: "Same size" with a DPI writes it into each file,
and a PNG or JPG already in its format keeps its pixels exactly.
"""

import io
import struct
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image, PngImagePlugin

from pasteup.main import app
from pasteup.services.dpi_stamp import png_pixels_per_metre, with_dpi
from pasteup.services.exporter import export_pages
from pasteup.services.image_facts import ImageFacts, merge_summaries, read_image_facts, summarize_image_facts

client = TestClient(app)


def _png(size=(40, 30), dpi=None, **extra) -> bytes:
    buffer = io.BytesIO()
    image = Image.new("RGBA", size, (10, 200, 30, 128))
    image.save(buffer, "PNG", **({"dpi": (dpi, dpi)} if dpi else {}), **extra)
    return buffer.getvalue()


def _jpg(size=(40, 30), dpi=None, exif=None) -> bytes:
    buffer = io.BytesIO()
    image = Image.new("RGB", size, (200, 10, 30))
    options = {"quality": 90, **({"dpi": (dpi, dpi)} if dpi else {}), **({"exif": exif} if exif else {})}
    image.save(buffer, "JPEG", **options)
    return buffer.getvalue()


def _open(data: bytes) -> Image.Image:
    return Image.open(io.BytesIO(data))


def _image_data(jpeg: bytes) -> bytes:
    # From the start of the scan (SOS) on: the compressed pixels.
    return jpeg[jpeg.index(b"\xff\xda") :]


def _without_jfif(jpeg: bytes) -> bytes:
    assert jpeg[2:4] == b"\xff\xe0"
    (length,) = struct.unpack(">H", jpeg[4:6])
    return jpeg[:2] + jpeg[4 + length :]


def _photoshop_segment(dpi: int) -> bytes:
    resolution = struct.pack(">IHHIHH", dpi << 16, 1, 1, dpi << 16, 1, 1)
    # A resource with an empty name: its length byte and one byte of padding.
    resource = b"8BIM" + struct.pack(">H", 0x03ED) + b"\x00\x00" + struct.pack(">I", len(resolution)) + resolution
    body = b"Photoshop 3.0\x00" + resource
    return b"\xff\xed" + struct.pack(">H", len(body) + 2) + body


def _photoshop_dpi(jpeg: bytes) -> int:
    at = jpeg.index(b"8BIM\x03\xed") + 4 + 2 + 2 + 4
    return struct.unpack(">I", jpeg[at : at + 4])[0] >> 16


# What a file carries


def test_a_files_size_and_dpi_are_read_from_it(tmp_path: Path) -> None:
    (tmp_path / "a.png").write_bytes(_png((64, 48), dpi=300))
    (tmp_path / "b.jpg").write_bytes(_jpg((30, 20), dpi=72))
    Image.new("RGB", (10, 10)).save(tmp_path / "c.webp")

    assert read_image_facts(tmp_path / "a.png") == ImageFacts(64, 48, 300)
    assert read_image_facts(tmp_path / "b.jpg") == ImageFacts(30, 20, 72)
    # A WebP, or a PNG saved without one, carries no DPI: none, not a guess.
    assert read_image_facts(tmp_path / "c.webp") == ImageFacts(10, 10, None)


def test_a_photo_stored_on_its_side_is_measured_upright(tmp_path: Path) -> None:
    exif = Image.Exif()
    exif[0x0112] = 6
    (tmp_path / "phone.jpg").write_bytes(_jpg((40, 30), exif=exif))

    assert read_image_facts(tmp_path / "phone.jpg") == ImageFacts(30, 40, None)


def test_a_jpeg_whose_exif_has_no_resolution_carries_none(tmp_path: Path) -> None:
    """Pillow says 72 for it, which nothing in the file says."""
    exif = Image.Exif()
    exif[0x0112] = 1
    (tmp_path / "plain.jpg").write_bytes(_without_jfif(_jpg(exif=exif)))
    exif[0x011A] = 240
    (tmp_path / "inches.jpg").write_bytes(_without_jfif(_jpg(exif=exif)))

    assert Image.open(tmp_path / "plain.jpg").info["dpi"] == (72, 72)
    assert read_image_facts(tmp_path / "plain.jpg").dpi is None
    # A resolution with no unit is in inches.
    assert read_image_facts(tmp_path / "inches.jpg").dpi == 240


def test_a_file_that_isnt_an_image_has_no_facts(tmp_path: Path) -> None:
    (tmp_path / "broken.png").write_bytes(b"not an image")

    assert read_image_facts(tmp_path / "broken.png") is None
    assert summarize_image_facts([tmp_path / "broken.png"]) is None


def test_a_summary_gives_the_smallest_the_largest_and_each_dpi(tmp_path: Path) -> None:
    sizes = {"a.png": ((100, 100), 72), "b.png": ((300, 200), 300), "c.png": ((50, 40), 72), "d.png": ((80, 80), None)}
    for name, (size, dpi) in sizes.items():
        (tmp_path / name).write_bytes(_png(size, dpi=dpi))

    summary = summarize_image_facts(sorted(tmp_path.iterdir()))

    assert summary.files == 4
    assert summary.smallest == ImageFacts(50, 40, 72)
    assert summary.largest == ImageFacts(300, 200, 300)
    assert summary.dpi_counts == ((72, 2), (300, 1), (None, 1))

    merged = merge_summaries([summary, None, summarize_image_facts([tmp_path / "d.png"])])
    assert merged.files == 5
    assert merged.dpi_counts == ((72, 2), (None, 2), (300, 1))


# Setting it, pixels untouched


def test_a_pngs_dpi_is_set_and_everything_else_kept() -> None:
    info = PngImagePlugin.PngInfo()
    info.add_text("Author", "a seller")
    original = _png(dpi=72, pnginfo=info)

    stamped = with_dpi(original, 300)

    with _open(stamped) as image, _open(original) as before:
        assert round(image.info["dpi"][0]) == 300
        assert image.tobytes() == before.tobytes()
        assert image.text == {"Author": "a seller"}
    assert stamped.count(b"pHYs") == 1
    # A PNG without one gets one too.
    assert round(_open(with_dpi(_png(), 300)).info["dpi"][0]) == 300


def test_a_pngs_exif_resolution_is_set_too() -> None:
    """Photoshop, Canva and phones write EXIF into a PNG as well. Copied with
    only its pHYs set, a 72 DPI PNG still said 72 wherever EXIF was read,
    while the same copy as a JPG said 300."""
    exif = Image.Exif()
    exif[0x011A], exif[0x011B], exif[0x0128] = 72, 72, 2
    original = _png(dpi=72, exif=exif)

    stamped = with_dpi(original, 300)

    with _open(stamped) as image, _open(original) as before:
        written = image.getexif()
        assert (written[0x011A], written[0x011B], written[0x0128]) == (300, 300, 2)
        assert image.tobytes() == before.tobytes()
    assert stamped.count(b"eXIf") == 1


def test_a_png_reads_as_at_least_its_dpi() -> None:
    """A PNG counts pixels per metre, so no DPI is held exactly. The nearest
    for 300, 11811, read back as 299.9994: 299 where the decimals are dropped,
    and short of an "at least 300 DPI" check."""
    for dpi in range(1, 1201):
        read = png_pixels_per_metre(dpi) * 0.0254

        assert dpi <= read < dpi + 0.0254


def test_every_png_pasteup_writes_reads_as_at_least_its_dpi(tmp_path: Path) -> None:
    source = tmp_path / "bundle"
    source.mkdir()
    (source / "fox.png").write_bytes(_png((64, 48), dpi=72))

    _upscale(source, tmp_path / "same", save_as="png")
    _upscale(source, tmp_path / "bigger", scale=2, save_as="png")
    page = export_pages([Image.new("RGB", (60, 80))], tmp_path / "pages", "PNG", path_mode="absolute", dpi=300)[0]

    for path in (tmp_path / "same" / "PNG" / "fox.png", tmp_path / "bigger" / "PNG" / "fox.png", Path(page)):
        with Image.open(path) as image:
            assert int(image.info["dpi"][0]) == int(image.info["dpi"][1]) == 300, path
        assert read_image_facts(path).dpi == 300


def test_a_jpegs_dpi_is_set_in_jfif_and_exif_without_re_encoding_it() -> None:
    exif = Image.Exif()
    exif[0x011A], exif[0x011B], exif[0x0128] = 72, 72, 2
    original = _jpg(dpi=72, exif=exif)

    stamped = with_dpi(original, 300)

    assert _image_data(stamped) == _image_data(original)
    assert len(stamped) == len(original)
    with _open(stamped) as image:
        assert image.info["dpi"] == (300, 300)
        assert (image.getexif()[0x011A], image.getexif()[0x011B]) == (300, 300)


def test_a_jpeg_without_a_jfif_header_gets_one() -> None:
    original = _without_jfif(_jpg())

    stamped = with_dpi(original, 300)

    assert stamped[2:4] == b"\xff\xe0"
    assert _image_data(stamped) == _image_data(original)
    assert _open(stamped).info["dpi"] == (300, 300)


def test_photoshops_own_resolution_is_set_too() -> None:
    """Photoshop shows the DPI from its own block, ahead of JFIF and EXIF."""
    jpeg = _jpg(dpi=72)
    original = jpeg[:2] + _photoshop_segment(72) + jpeg[2:]

    stamped = with_dpi(original, 300)

    assert _photoshop_dpi(original) == 72
    assert _photoshop_dpi(stamped) == 300
    assert _image_data(stamped) == _image_data(original)


def test_a_file_that_is_neither_is_left_to_be_saved_again() -> None:
    assert with_dpi(b"RIFF\x00\x00\x00\x00WEBPVP8 ", 300) is None
    assert with_dpi(b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\x0dIHDR", 300) is None


# Upscaling


def _upscale(folder: Path, output: Path, **overrides) -> dict:
    response = client.post(
        "/api/jobs/upscale-images",
        json={"folder_path": str(folder), "output_path": str(output), "scale": 1, "dpi": 300, **overrides},
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_same_size_sets_the_dpi_and_keeps_the_pixels(tmp_path: Path) -> None:
    source = tmp_path / "bundle"
    source.mkdir()
    (source / "fox.png").write_bytes(_png((64, 48), dpi=72))
    (source / "photo.jpg").write_bytes(_jpg((40, 30), dpi=72))

    result = _upscale(source, tmp_path / "out", save_as="both")

    png, jpg = tmp_path / "out" / "PNG" / "fox.png", tmp_path / "out" / "JPG" / "photo.jpg"
    assert read_image_facts(png) == ImageFacts(64, 48, 300)
    assert read_image_facts(jpg) == ImageFacts(40, 30, 300)
    with Image.open(png) as copied, Image.open(source / "fox.png") as before:
        assert copied.tobytes() == before.tobytes()
    assert _image_data(jpg.read_bytes()) == _image_data((source / "photo.jpg").read_bytes())
    assert result["dpi"] == 300
    assert result["image_sizes"]["dpi"] == [{"dpi": 300, "files": 4}]


def test_without_a_dpi_each_file_keeps_its_own(tmp_path: Path) -> None:
    source = tmp_path / "bundle"
    source.mkdir()
    (source / "fox.png").write_bytes(_png((64, 48), dpi=150))
    (source / "plain.png").write_bytes(_png((20, 20)))

    result = _upscale(source, tmp_path / "out", scale=2, save_as="png", dpi=None)

    assert read_image_facts(tmp_path / "out" / "PNG" / "fox.png") == ImageFacts(128, 96, 150)
    assert read_image_facts(tmp_path / "out" / "PNG" / "plain.png") == ImageFacts(40, 40, None)
    assert result["dpi"] is None
    assert result["image_sizes"]["largest"] == {"width": 128, "height": 96, "dpi": 150}
    assert result["image_sizes"]["smallest"] == {"width": 40, "height": 40, "dpi": None}


def test_a_file_named_png_that_is_a_jpeg_is_saved_as_the_png_its_name_says(tmp_path: Path) -> None:
    source = tmp_path / "bundle"
    source.mkdir()
    (source / "odd.png").write_bytes(_jpg((30, 20), dpi=72))

    _upscale(source, tmp_path / "out", save_as="png")

    with Image.open(tmp_path / "out" / "PNG" / "odd.png") as saved:
        assert saved.format == "PNG"
        assert round(saved.info["dpi"][0]) == 300


def test_many_bundles_report_their_sizes_together(tmp_path: Path) -> None:
    parent = tmp_path / "bundles"
    for name, size in (("one", (40, 30)), ("two", (90, 60))):
        (parent / name).mkdir(parents=True)
        (parent / name / "art.png").write_bytes(_png(size, dpi=72))

    response = client.post(
        "/api/jobs/upscale-images-batch",
        json={
            "parent_folder_path": str(parent),
            "created_output_root_path": str(tmp_path / "out"),
            "scale": 2,
            "save_as": "png",
            "dpi": 300,
            "selected_subfolders": [str(parent / "one"), str(parent / "two")],
        },
    )

    body = response.json()
    assert response.status_code == 200, response.text
    assert body["dpi"] == 300
    assert body["image_sizes"]["files"] == 2
    assert body["image_sizes"]["largest"] == {"width": 180, "height": 120, "dpi": 300}
    assert body["image_sizes"]["smallest"] == {"width": 80, "height": 60, "dpi": 300}
    assert [bundle["image_sizes"]["files"] for bundle in body["bundle_results"]] == [1, 1]


# The folder check


def test_the_folder_check_reports_the_images_sizes_and_dpi(tmp_path: Path) -> None:
    (tmp_path / "a.png").write_bytes(_png((1200, 1200), dpi=72))
    (tmp_path / "b.png").write_bytes(_png((3000, 2000)))

    body = client.post("/api/jobs/scan-folder", json={"folder_path": str(tmp_path)}).json()

    assert body["image_sizes"] == {
        "files": 2,
        "smallest": {"width": 1200, "height": 1200, "dpi": 72},
        "largest": {"width": 3000, "height": 2000, "dpi": None},
        "dpi": [{"dpi": 72, "files": 1}, {"dpi": None, "files": 1}],
    }
