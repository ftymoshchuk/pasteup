"""A seller's watermark on preview sheets and covers.

mar_place, which Pasteup grew out of, stamped "VelvetEphemera" on every grid
page, a shop's name fixed in the code, until it was taken out. Here the seller
types their own, or nothing, and it goes on sheets and covers alike, in the
bottom right corner. Print sheets are the product the buyer pays for, so they
are never marked.
"""

import base64
import io
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image, ImageChops

from pasteup.main import app
from pasteup.models.schemas import CoverCollageGenerationRequest, PrintSheetsRequest

client = TestClient(app)

PAGE = 1200


def _bundle(folder: Path, count: int = 12) -> Path:
    folder.mkdir(parents=True)
    for index in range(count):
        Image.new("RGB", (300, 300), (40 + index * 15, 120, 200)).save(folder / f"art_{index:02d}.png")
    return folder


def _sheet_request(bundle: Path, output: Path, **changes) -> dict:
    return {
        "folder_path": str(bundle),
        "output_path": str(output),
        "page_width": PAGE,
        "page_height": PAGE,
        "gap": 20,
        "margin": 40,
        "format": "PNG",
        **changes,
    }


def _cover_request(bundle: Path, output: Path, **changes) -> dict:
    return {
        "folder_path": str(bundle),
        "output_path": str(output),
        "page_width": PAGE,
        "page_height": PAGE,
        "format": "PNG",
        "seed": 7,
        **changes,
    }


def _difference(first: Image.Image, second: Image.Image, box: tuple[int, int, int, int]) -> int:
    """How many pixels in ``box`` differ."""
    changed = ImageChops.difference(first.convert("RGB").crop(box), second.convert("RGB").crop(box)).convert("L")
    return changed.point(lambda value: 255 if value > 8 else 0).histogram()[255]


CORNER = (PAGE * 2 // 3, PAGE * 9 // 10, PAGE, PAGE)
TOP_LEFT = (0, 0, PAGE // 2, PAGE // 2)


def test_a_watermark_goes_in_the_bottom_right_corner_of_every_sheet(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path / "bundle", count=24)

    plain = client.post("/api/jobs/generate", json=_sheet_request(bundle, tmp_path / "plain")).json()
    marked = client.post(
        "/api/jobs/generate", json=_sheet_request(bundle, tmp_path / "marked", watermark="  Velvet Ephemera  ")
    ).json()

    assert marked["pages_generated"] == plain["pages_generated"] == 2
    for plain_file, marked_file in zip(plain["output_files"], marked["output_files"]):
        with Image.open(plain_file) as before, Image.open(marked_file) as after:
            assert after.mode == before.mode and after.size == before.size
            assert _difference(before, after, CORNER) > 200
            assert _difference(before, after, TOP_LEFT) == 0


def test_no_watermark_leaves_sheets_as_they_were(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path / "bundle")

    plain = client.post("/api/jobs/generate", json=_sheet_request(bundle, tmp_path / "plain")).json()
    blank = client.post("/api/jobs/generate", json=_sheet_request(bundle, tmp_path / "blank", watermark="   ")).json()

    with Image.open(plain["output_files"][0]) as before, Image.open(blank["output_files"][0]) as after:
        assert ImageChops.difference(before.convert("RGB"), after.convert("RGB")).getbbox() is None


def test_the_cover_and_its_preview_carry_the_watermark(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path / "bundle")

    plain = client.post("/api/jobs/generate-cover-collage", json=_cover_request(bundle, tmp_path / "plain")).json()
    marked = client.post(
        "/api/jobs/generate-cover-collage", json=_cover_request(bundle, tmp_path / "marked", watermark="My Shop")
    ).json()
    with Image.open(plain["output_files"][0]) as before, Image.open(marked["output_files"][0]) as after:
        assert _difference(before, after, CORNER) > 200
        assert _difference(before, after, TOP_LEFT) == 0

    def preview(**changes) -> Image.Image:
        body = client.post("/api/jobs/preview-cover-collage", json=_cover_request(bundle, tmp_path, **changes)).json()
        return Image.open(io.BytesIO(base64.b64decode(body["image"].split(",", 1)[1])))

    small_plain, small_marked = preview(), preview(watermark="My Shop")
    side = small_plain.width
    assert _difference(small_plain, small_marked, (side * 2 // 3, side * 9 // 10, side, side)) > 20


def test_sheets_for_many_bundles_are_each_marked(tmp_path: Path) -> None:
    parent = tmp_path / "bundles"
    first, second = _bundle(parent / "01 Flowers"), _bundle(parent / "02 Birds")
    payload = _sheet_request(first, tmp_path, watermark="My Shop")
    for key in ("folder_path", "output_path"):
        payload.pop(key)
    payload.update(
        parent_folder_path=str(parent),
        created_output_root_path=str(tmp_path / "plain"),
        selected_subfolders=[str(first), str(second)],
    )

    plain = client.post("/api/jobs/generate-all-folders", json={**payload, "watermark": ""}).json()
    assert plain["generated_folders"] == 2
    marked = client.post(
        "/api/jobs/generate-all-folders", json={**payload, "created_output_root_path": str(tmp_path / "marked")}
    ).json()

    assert [result["pages_generated"] for result in marked["bundle_results"]] == [1, 1]
    for name in ("01 Flowers", "02 Birds"):
        with Image.open(tmp_path / "plain" / name / "page_001.png") as before:
            with Image.open(tmp_path / "marked" / name / "page_001.png") as after:
                assert _difference(before, after, CORNER) > 200


def test_a_watermark_is_at_most_100_characters(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path / "bundle", count=1)

    response = client.post("/api/jobs/generate", json=_sheet_request(bundle, tmp_path / "out", watermark="x" * 101))

    assert response.status_code == 422


def test_print_sheets_take_no_watermark() -> None:
    assert "watermark" in CoverCollageGenerationRequest.model_fields
    assert "watermark" not in PrintSheetsRequest.model_fields


INDEX_TEMPLATE = Path(__file__).resolve().parents[1] / "src" / "pasteup" / "templates" / "index.html"
APP_JS = Path(__file__).resolve().parents[1] / "src" / "pasteup" / "static" / "js" / "app.js"


def test_the_page_asks_for_a_watermark_in_step_two_and_remembers_it() -> None:
    html = INDEX_TEMPLATE.read_text()
    script = APP_JS.read_text()
    step_two = html[html.index('id="step-2-title"') : html.index('id="step-3-title"')]

    assert '<input id="watermark" type="text" maxlength="100" autocomplete="off" placeholder="Your shop\'s name"' in step_two
    # Sent with sheets and covers, and redrawn on the cover preview.
    quality = script[script.index("function readOutputQualitySettings") :][:300]
    assert 'watermark: watermarkEl?.value.trim() ?? "",' in quality
    assert 'const WATERMARK_STORAGE_KEY = "pasteup:watermark";' in script
    assert "restoreWatermark();" in script
    assert "rememberWatermark();\n  scheduleCoverPreview();" in script


def _before_the_title(path: str) -> bytes:
    """A PDF's pages and images: everything written before its information."""
    data = Path(path).read_bytes()
    return data[: data.index(b"/Title")]


def test_print_sheets_ignore_a_watermark_sent_anyway(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path / "bundle", count=1)
    request = {"folder_path": str(bundle), "papers": ["a4"]}

    plain = client.post("/api/jobs/print-sheets", json={**request, "output_path": str(tmp_path / "a")})
    sent = client.post("/api/jobs/print-sheets", json={**request, "output_path": str(tmp_path / "b"), "watermark": "My Shop"})

    assert plain.status_code == sent.status_code == 200
    assert _before_the_title(plain.json()["output_files"][0]) == _before_the_title(sent.json()["output_files"][0])
