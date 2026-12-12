"""Print sheets: every image at its real size on US Letter and A4, as PDFs.

Junk journal kits, ephemera and printables are sold as PDFs the buyer prints
and cuts out, so each image has to print at the size it was made for. The PDFs
are read back here with Pillow's own PDF reader, not the writer that made them.
"""

import io
import re
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image, PdfParser

from pasteup.main import app
from pasteup.services.print_sheets import PAPERS, fit_on_paper, make_print_sheets, pack

client = TestClient(app)

LETTER = (612, 792)
A4 = (595.276, 841.89)
INCH = 72


def _image(
    path: Path,
    width_in: float,
    height_in: float,
    *,
    dpi: int | None = 300,
    padding: int = 0,
    color: tuple[int, int, int] = (200, 60, 60),
    transparent: bool = False,
) -> Path:
    """A ``width_in`` x ``height_in`` block at ``dpi``, with ``padding`` px round
    it: transparent, or white for an opaque image."""
    width, height = round(width_in * (dpi or 300)), round(height_in * (dpi or 300))
    mode, blank = ("RGBA", (0, 0, 0, 0)) if transparent else ("RGB", (255, 255, 255))
    image = Image.new(mode, (width + 2 * padding, height + 2 * padding), blank)
    image.paste(color + ((255,) if transparent else ()), (padding, padding, padding + width, padding + height))
    options = {"dpi": (dpi, dpi)} if dpi else {}
    image.save(path, **options)
    return path


def _read_pdf(path: Path) -> list[dict]:
    """Each page's size, drawing instructions and images, as a PDF reader sees them."""
    pdf = PdfParser.PdfParser(str(path))
    try:
        pages = []
        for reference in pdf.pages:
            page = pdf.read_indirect(reference)
            images = {}
            for name, image_reference in page.Resources[b"XObject"].items():
                stream = pdf.read_indirect(image_reference)
                decoded = Image.open(io.BytesIO(stream.buf))
                assert decoded.format == "JPEG"
                assert (stream.dictionary.Width, stream.dictionary.Height) == decoded.size
                images[name.name.decode()] = decoded.size
            pages.append(
                {
                    "size": tuple(page.MediaBox[2:]),
                    "content": pdf.read_indirect(page.Contents).decode().decode("ascii"),
                    "images": images,
                }
            )
        return pages
    finally:
        pdf.close()


def _placements(content: str) -> list[tuple[float, ...]]:
    """Each image drawn: its matrix's six numbers."""
    return [tuple(map(float, match.groups())) for match in re.finditer(r"q (\S+) (\S+) (\S+) (\S+) (\S+) (\S+) cm /Im\d+ Do Q", content)]


def _boxes(content: str) -> list[tuple[float, float, float, float]]:
    """Each image's box on the page, x, y, width, height, from its matrix."""
    boxes = []
    for a, b, c, d, e, f in _placements(content):
        if b == 0 and c == 0:
            boxes.append((e, f, a, d))
        else:  # Turned: the box's right edge is at e.
            boxes.append((e + c, f, -c, b))
    return boxes


# --- Fitting and packing -----------------------------------------------------


def test_an_image_that_fits_keeps_its_size() -> None:
    fit = fit_on_paper(3 * INCH, 5 * INCH, 8 * INCH, 10.5 * INCH)

    assert (fit.width, fit.height, fit.turned, fit.shrunk) == (3 * INCH, 5 * INCH, False, False)


def test_an_image_too_wide_upright_is_turned_rather_than_shrunk() -> None:
    fit = fit_on_paper(10 * INCH, 7 * INCH, 8 * INCH, 10.5 * INCH)

    assert (fit.width, fit.height, fit.turned, fit.shrunk) == (7 * INCH, 10 * INCH, True, False)


def test_an_image_too_big_either_way_is_shrunk_as_little_as_fits() -> None:
    square = fit_on_paper(12 * INCH, 12 * INCH, 8 * INCH, 10.5 * INCH)
    assert (square.width, square.height, square.turned, square.shrunk) == pytest.approx((8 * INCH, 8 * INCH, False, True))

    # Turned, a wide banner shrinks less: to 10.5 in long rather than 8.
    banner = fit_on_paper(20 * INCH, 4 * INCH, 8 * INCH, 10.5 * INCH)
    assert (banner.width, banner.height, banner.turned, banner.shrunk) == pytest.approx((2.1 * INCH, 10.5 * INCH, True, True))


def test_packing_places_every_box_once_inside_the_room_without_overlaps() -> None:
    import random

    rng = random.Random(7)
    room_width, room_height, gap = 8 * INCH, 10.5 * INCH, 9
    boxes = [(rng.uniform(0.5, 8) * INCH, rng.uniform(0.5, 10.5) * INCH) for _ in range(60)]

    pages = pack(boxes, room_width, room_height, gap)

    assert sorted(p.index for page in pages for p in page) == list(range(60))
    for page in pages:
        for p in page:
            assert (p.width, p.height) == boxes[p.index]
            assert 0 <= p.x and p.x + p.width <= room_width + 1e-6
            assert 0 <= p.y and p.y + p.height <= room_height + 1e-6
        for first in page:
            for second in page:
                if first is not second:
                    apart = (
                        first.x + first.width + gap <= second.x + 1e-6
                        or second.x + second.width + gap <= first.x + 1e-6
                        or first.y + first.height + gap <= second.y + 1e-6
                        or second.y + second.height + gap <= first.y + 1e-6
                    )
                    assert apart, (first, second)


def test_packing_fills_the_room_left_on_earlier_pages_first() -> None:
    """Five 3 x 5 in tags and four 1.5 x 1 in labels on Letter: four tags a page,
    two shelves of two, and the labels in the room beside them rather than on a
    page of their own."""
    room_width, room_height = PAPERS["letter"].width_pt - 36, PAPERS["letter"].height_pt - 36
    tags = [(3 * INCH, 5 * INCH)] * 5
    labels = [(1.5 * INCH, 1 * INCH)] * 4

    pages = pack(tags + labels, room_width, room_height, 9)

    assert [sorted(p.index for p in page) for page in pages] == [[0, 1, 2, 3, 5, 6], [4, 7, 8]]
    # Each shelf shares its top edge: one straight cut takes it off the sheet.
    assert sorted({p.y for p in pages[0]}) == [0, 5 * INCH + 9]


# --- The PDFs ----------------------------------------------------------------


def test_each_image_prints_at_its_real_size_on_letter_and_a4(tmp_path: Path) -> None:
    tag = _image(tmp_path / "tag.png", 3, 5)

    summary = make_print_sheets([str(tag)], tmp_path / "out")

    assert [(f.paper.key, Path(f.path).name, f.pages) for f in summary.files] == [
        ("letter", "print_sheets_letter.pdf", 1),
        ("a4", "print_sheets_a4.pdf", 1),
    ]
    for sheet, size in zip(summary.files, (LETTER, A4)):
        (page,) = _read_pdf(Path(sheet.path))
        assert page["size"] == pytest.approx(size, abs=0.01)
        # 900 x 1500 px at 300 DPI: 3 x 5 in, from the top left inside the 0.25 in margin.
        assert _boxes(page["content"]) == [pytest.approx((18, size[1] - 18 - 5 * INCH, 3 * INCH, 5 * INCH), abs=0.01)]
        # Embedded as they are: no pixel resampled.
        assert list(page["images"].values()) == [(900, 1500)]


def test_a_dpi_given_prints_every_image_at_it(tmp_path: Path) -> None:
    tag = _image(tmp_path / "tag.png", 3, 5, dpi=300)

    summary = make_print_sheets([str(tag)], tmp_path / "out", papers=["letter"], dpi=150)

    (page,) = _read_pdf(Path(summary.files[0].path))
    # 900 px wide at 150 DPI: 6 in.
    assert _boxes(page["content"])[0][2:] == pytest.approx((6 * INCH, 10 * INCH))


def test_an_image_without_a_dpi_prints_at_300_and_is_reported(tmp_path: Path) -> None:
    card = _image(tmp_path / "card.png", 2, 2, dpi=None)

    summary = make_print_sheets([str(card)], tmp_path / "out", papers=["letter"])

    assert summary.no_dpi_files == ["card.png"]
    (page,) = _read_pdf(Path(summary.files[0].path))
    assert _boxes(page["content"])[0][2:] == pytest.approx((2 * INCH, 2 * INCH))


def test_transparent_edges_are_trimmed_but_white_ones_are_kept(tmp_path: Path) -> None:
    """A cutout's empty margin prints as nothing; a card's white edge is the card."""
    cutout = _image(tmp_path / "cutout.png", 2, 2, padding=150, transparent=True)
    card = _image(tmp_path / "card.png", 2, 2, padding=150, color=(250, 230, 200))

    summary = make_print_sheets([str(cutout), str(card)], tmp_path / "out", papers=["letter"])

    (page,) = _read_pdf(Path(summary.files[0].path))
    sizes = sorted(box[2:] for box in _boxes(page["content"]))
    assert sizes == [pytest.approx((2 * INCH, 2 * INCH)), pytest.approx((3 * INCH, 3 * INCH))]


def test_a_cutout_prints_on_white(tmp_path: Path) -> None:
    cutout = _image(tmp_path / "cutout.png", 1, 1, padding=0, transparent=True, color=(0, 0, 255))
    Image.open(cutout).convert("RGBA").save(cutout)
    with Image.open(cutout) as image:
        pixels = image.load()
        for x in range(image.width // 2):
            pixels[x, 0] = (0, 0, 0, 0)
        image.save(cutout, dpi=(300, 300))

    summary = make_print_sheets([str(cutout)], tmp_path / "out", papers=["letter"])

    pdf = PdfParser.PdfParser(summary.files[0].path)
    try:
        page = pdf.read_indirect(pdf.pages[0])
        (reference,) = page.Resources[b"XObject"].values()
        embedded = Image.open(io.BytesIO(pdf.read_indirect(reference).buf)).convert("RGB")
    finally:
        pdf.close()
    # Not black, as transparent pixels are when their alpha is simply dropped.
    assert min(embedded.getpixel((10, 0))) > 230


def test_an_image_too_big_upright_is_turned_and_one_too_big_either_way_shrunk(tmp_path: Path) -> None:
    wide = _image(tmp_path / "wide.png", 10, 7, dpi=100)
    paper = _image(tmp_path / "paper.png", 12, 12, dpi=300)

    summary = make_print_sheets([str(wide), str(paper)], tmp_path / "out", papers=["letter"])

    (sheet,) = summary.files
    assert sheet.turned_files == ["wide.png"]
    assert sheet.shrunk_files == ["paper.png"]
    pages = _read_pdf(Path(sheet.path))
    boxes = sorted(box[2:] for page in pages for box in _boxes(page["content"]))
    assert boxes == [pytest.approx((7 * INCH, 10 * INCH)), pytest.approx((8 * INCH, 8 * INCH))]
    images = sorted(size for page in pages for size in page["images"].values())
    # The turned one keeps its pixels; the shrunk one carries no more than 300 DPI at its new size.
    assert images == [(1000, 700), (2400, 2400)]
    # Turned by the matrix, a quarter turn: its width runs up the page.
    turned = [m for page in pages for m in _placements(page["content"]) if m[0] == 0]
    assert turned and turned[0][1] == pytest.approx(10 * INCH) and turned[0][2] == pytest.approx(-7 * INCH)


def test_cut_lines_and_the_print_note_are_drawn_only_when_asked(tmp_path: Path) -> None:
    tag = _image(tmp_path / "tag.png", 1, 1)

    plain = make_print_sheets([str(tag)], tmp_path / "plain", papers=["letter"], print_note=False)
    marked = make_print_sheets([str(tag)], tmp_path / "marked", papers=["letter"], cut_lines=True)
    tight = make_print_sheets([str(tag)], tmp_path / "tight", papers=["letter"], margin=4)

    plain_content = _read_pdf(Path(plain.files[0].path))[0]["content"]
    marked_content = _read_pdf(Path(marked.files[0].path))[0]["content"]
    assert " re S " not in plain_content and "Tj" not in plain_content
    assert "18 702 72 72 re S" in marked_content
    assert "(Print at 100% \\(actual size\\)" in marked_content
    # Too little margin to put it in.
    assert "Tj" not in _read_pdf(Path(tight.files[0].path))[0]["content"]


def test_the_pdf_asks_print_dialogs_for_actual_size_and_is_titled(tmp_path: Path) -> None:
    tag = _image(tmp_path / "tag.png", 1, 1)

    summary = make_print_sheets([str(tag)], tmp_path / "out", papers=["a4"], title="Vintage Tags")

    pdf = PdfParser.PdfParser(summary.files[0].path)
    try:
        assert pdf.root[b"ViewerPreferences"][b"PrintScaling"] == PdfParser.PdfName("None")
        assert bytes(pdf.info[b"Title"]).decode("utf-16") == "Vintage Tags - A4"
    finally:
        pdf.close()


def test_every_object_is_where_the_cross_reference_table_says(tmp_path: Path) -> None:
    tags = [str(_image(tmp_path / f"tag{i}.png", 3, 5)) for i in range(6)]

    summary = make_print_sheets(tags, tmp_path / "out", papers=["letter"], cut_lines=True)

    data = Path(summary.files[0].path).read_bytes()
    start = int(data.rsplit(b"startxref\n", 1)[1].split(b"\n")[0])
    assert data[start:].startswith(b"xref\n0 ")
    lines = data[start:].split(b"\n")
    count = int(lines[1].split()[1])
    for number, entry in enumerate(lines[3 : 2 + count], start=1):
        assert len(entry) == 19  # 20 bytes with its newline
        offset = int(entry[:10])
        assert data[offset:].startswith(f"{number} 0 obj\n".encode())


def test_unreadable_files_are_skipped_and_nothing_is_written_without_images(tmp_path: Path) -> None:
    broken = tmp_path / "broken.png"
    broken.write_bytes(b"not an image")
    tag = _image(tmp_path / "tag.png", 1, 1)

    some = make_print_sheets([str(broken), str(tag)], tmp_path / "some", papers=["letter"])
    none = make_print_sheets([str(broken)], tmp_path / "none")

    assert some.skipped_files == ["broken.png"] and some.images_placed == 1
    assert none.files == [] and none.images_placed == 0
    # No PDF, and no part-written file left behind.
    assert list((tmp_path / "none").iterdir()) == []
    assert sorted(path.name for path in (tmp_path / "some").iterdir()) == ["print_sheets_letter.pdf"]


def test_pdfs_already_there_are_never_written_over(tmp_path: Path) -> None:
    tag = _image(tmp_path / "tag.png", 1, 1)
    out = tmp_path / "out"

    make_print_sheets([str(tag)], out, papers=["letter"])
    again = make_print_sheets([str(tag)], out, papers=["letter"])

    assert Path(again.files[0].path).name == "print_sheets_letter_2.pdf"
    assert sorted(path.name for path in out.iterdir()) == ["print_sheets_letter.pdf", "print_sheets_letter_2.pdf"]


def test_a_margin_that_leaves_no_room_is_refused(tmp_path: Path) -> None:
    tag = _image(tmp_path / "tag.png", 1, 1)

    with pytest.raises(ValueError, match="margin leaves no room"):
        make_print_sheets([str(tag)], tmp_path / "out", margin=4.5 * INCH)
    assert not (tmp_path / "out").exists() or list((tmp_path / "out").iterdir()) == []


# --- The API -----------------------------------------------------------------


def _bundle(folder: Path) -> Path:
    folder.mkdir(parents=True)
    _image(folder / "tag.png", 3, 5)
    _image(folder / "ticket.png", 4, 1.5)
    return folder


def test_print_sheets_endpoint_makes_a_pdf_per_paper(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path / "01 Vintage Tags")

    response = client.post(
        "/api/jobs/print-sheets",
        json={"folder_path": str(bundle), "output_path": str(tmp_path / "out"), "cut_lines": True},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True and body["total_images"] == 2
    assert [(pdf["paper"], pdf["paper_name"], pdf["pages"]) for pdf in body["pdfs"]] == [
        ("letter", "US Letter", 1),
        ("a4", "A4", 1),
    ]
    assert body["output_files"] == [pdf["file"] for pdf in body["pdfs"]]
    assert all(Path(file).stat().st_size == pdf["file_size"] for file, pdf in zip(body["output_files"], body["pdfs"]))
    pdf = PdfParser.PdfParser(body["output_files"][0])
    try:
        assert bytes(pdf.info[b"Title"]).decode("utf-16") == "Vintage Tags - US Letter"
    finally:
        pdf.close()


def test_margin_and_gap_default_in_the_unit_asked_for(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path / "bundle")

    body = client.post(
        "/api/jobs/print-sheets",
        json={"folder_path": str(bundle), "output_path": str(tmp_path / "out"), "papers": ["a4"], "unit": "mm"},
    ).json()

    (pdf,) = body["pdfs"]
    (page,) = _read_pdf(Path(pdf["file"]))
    # 6 mm in from the edge.
    assert min(box[0] for box in _boxes(page["content"])) == pytest.approx(6 / 25.4 * INCH, abs=0.01)


@pytest.mark.parametrize(
    ("change", "status"),
    [
        ({"papers": []}, 422),
        ({"papers": ["legal"]}, 422),
        ({"dpi": 0}, 422),
        ({"margin": -1}, 422),
        ({"margin": 5}, 400),
        ({"folder_path": "/no/such/folder"}, 400),
    ],
)
def test_print_sheets_requests_that_wont_do_are_refused(tmp_path: Path, change: dict, status: int) -> None:
    bundle = _bundle(tmp_path / "bundle")
    payload = {"folder_path": str(bundle), "output_path": str(tmp_path / "out"), **change}

    assert client.post("/api/jobs/print-sheets", json=payload).status_code == status


def _finish(run: dict) -> dict:
    deadline = time.monotonic() + 30
    while run["status"] == "running" and time.monotonic() < deadline:
        time.sleep(0.05)
        run = client.get(f"/api/jobs/runs/{run['run_id']}").json()
    return run


def test_print_sheets_run_in_the_background_with_progress(tmp_path: Path) -> None:
    bundle = _bundle(tmp_path / "bundle")

    started = client.post(
        "/api/jobs/runs/print-sheets", json={"folder_path": str(bundle), "output_path": str(tmp_path / "out")}
    )

    assert started.status_code == 202
    assert started.json()["kind"] == "print" and started.json()["batch"] is False
    run = _finish(started.json())
    assert run["status"] == "done"
    assert run["result"]["total_images"] == 2 and len(run["result"]["pdfs"]) == 2

    refused = client.post("/api/jobs/runs/print-sheets", json={"folder_path": "/no/such", "output_path": str(tmp_path)})
    assert refused.status_code == 400


def test_print_sheets_for_many_bundles_each_in_a_folder_of_its_own(tmp_path: Path) -> None:
    parent = tmp_path / "bundles"
    first = _bundle(parent / "01 Tags")
    second = _bundle(parent / "02 Tickets")
    (parent / "03 Empty").mkdir()
    created = tmp_path / "created"
    payload = {
        "parent_folder_path": str(parent),
        "created_output_root_path": str(created),
        "selected_subfolders": [str(first), str(second)],
        "papers": ["letter"],
    }

    body = client.post("/api/jobs/print-sheets-batch", json=payload).json()
    run = _finish(client.post("/api/jobs/runs/print-sheets-batch", json=payload).json())

    assert body["generated_folders"] == 2
    assert [(result["folder_name"], result["total_images"]) for result in body["bundle_results"]] == [
        ("01 Tags", 2),
        ("02 Tickets", 2),
    ]
    assert (created / "01 Tags" / "print_sheets_letter.pdf").exists()
    assert (created / "02 Tickets" / "print_sheets_letter.pdf").exists()
    assert run["status"] == "done" and run["batch"] is True and run["kind"] == "print"
    assert (created / "02 Tickets" / "print_sheets_letter_2.pdf").exists()


# --- The page ----------------------------------------------------------------

INDEX_TEMPLATE = Path(__file__).resolve().parents[1] / "src" / "pasteup" / "templates" / "index.html"
APP_JS = Path(__file__).resolve().parents[1] / "src" / "pasteup" / "static" / "js" / "app.js"


def test_the_page_offers_print_sheets_in_step_three() -> None:
    html = INDEX_TEMPLATE.read_text()
    step_three = html[html.index('id="step-3-title"') : html.index('id="generation-result-heading"')]

    assert 'id="print-title" class="subhead">Print sheets (PDF)</h3>' in step_three
    assert '<input id="print-paper-letter" type="checkbox" name="print-paper" value="letter" checked />' in step_three
    assert '<input id="print-paper-a4" type="checkbox" name="print-paper" value="a4" checked />' in step_three
    # Empty: each file's own DPI.
    assert 'id="print-dpi" type="number" min="1" max="1200" step="1" inputmode="numeric" placeholder="Each file\'s own"' in step_three
    assert '<input id="print-cut-lines" type="checkbox" />' in step_three
    assert '<input id="print-note" type="checkbox" checked' in step_three
    assert '<button id="print-button" class="secondary-button" type="button" disabled>Make print PDFs</button>' in step_three


def test_app_js_makes_print_sheets_for_one_bundle_or_many() -> None:
    script = APP_JS.read_text()

    assert 'startRun("/api/jobs/runs/print-sheets", readPrintSheetsPayload())' in script
    assert 'startRun("/api/jobs/runs/print-sheets-batch", payload)' in script
    # Unlocked on the same terms as a cover, and locked while a job runs.
    assert "const printReady = coverCollageReady;" in script
    assert "printButton.disabled = !printReady || generationState.busy;" in script
    # Only the clean-up comes from step 2: its page size and DPI would mean something else here.
    options = script[script.index("function readPrintSheetsOptions") :][:500]
    assert "...readBackgroundCleanSettings()," in options
    assert "readOutputQualitySettings" not in options
    assert 'if (kind === "print") {\n    renderPrintSummary(result);' in script
