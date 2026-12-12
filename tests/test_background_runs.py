"""Long jobs started in the background, so the page can show how far they've got.

Each /api/jobs/runs/... endpoint takes the request its counterpart without
/runs takes, and the finished run's result is what that counterpart answers.
"""

import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from pasteup.main import app
from pasteup.models.schemas import JobStatus
from pasteup.routes import jobs
from pasteup.services import upscaler
from pasteup.services.runs import Run, RunRegistry

client = TestClient(app)

SHEETS = {"page_width": 1200, "page_height": 900, "gap": 10, "margin": 20, "format": "PNG"}


@pytest.fixture(autouse=True)
def fresh_runs(monkeypatch: pytest.MonkeyPatch) -> RunRegistry:
    """Runs of their own per test, so one left going can't refuse the next."""
    registry = RunRegistry()
    monkeypatch.setattr(jobs, "runs", registry)
    return registry


def _bundles(parent: Path, counts: dict[str, int]) -> list[str]:
    for name, count in counts.items():
        (parent / name).mkdir(parents=True)
        for index in range(count):
            Image.new("RGB", (40, 30), (90, 160, 220)).save(parent / name / f"art_{index:02}.png")
    return [str(parent / name) for name in counts]


def _batch(parent: Path, created_root: Path, picks: list[str], **fields) -> dict:
    return {
        "parent_folder_path": str(parent),
        "created_output_root_path": str(created_root),
        "selected_subfolders": picks,
        **fields,
    }


def _start(endpoint: str, payload: dict) -> dict:
    response = client.post(f"/api/jobs/runs/{endpoint}", json=payload)
    assert response.status_code == 202, response.text
    return response.json()


def _wait_until_finished(run_id: str, timeout: float = 20) -> dict:
    deadline = time.monotonic() + timeout
    while True:
        status = client.get(f"/api/jobs/runs/{run_id}").json()
        if status["status"] != "running":
            return status
        assert time.monotonic() < deadline, f"still running: {status}"
        time.sleep(0.02)


@pytest.mark.parametrize(
    ("endpoint", "kind", "fields"),
    [
        ("generate-all-folders", "sheets", SHEETS),
        ("generate-cover-collage-batch", "cover", {**SHEETS, "collage_template": "feature-spread"}),
        ("upscale-images-batch", "upscale", {"scale": 2}),
    ],
)
def test_a_batch_run_ends_with_what_its_counterpart_answers(
    tmp_path: Path, endpoint: str, kind: str, fields: dict
) -> None:
    parent = tmp_path / "clip-art"
    picks = _bundles(parent, {"Floral bundle": 12, "Moths": 3})
    answered_root, run_root = tmp_path / "answered", tmp_path / "run"

    answered = client.post(f"/api/jobs/{endpoint}", json=_batch(parent, answered_root, picks, **fields))
    assert answered.status_code == 200, answered.text
    started = _start(endpoint, _batch(parent, run_root, picks, **fields))
    finished = _wait_until_finished(started["run_id"])

    assert started["status"] == "running"
    assert (started["kind"], started["batch"], started["bundles_total"]) == (kind, True, 2)
    assert finished["status"] == "done"
    assert finished["bundles_done"] == 2
    assert finished["error"] is None
    # Only where the files went differs.
    assert str(finished["result"]).replace(str(run_root), str(answered_root)) == str(answered.json())


def test_one_bundle_upscaled_in_the_background(tmp_path: Path) -> None:
    (folder,) = _bundles(tmp_path, {"Floral bundle": 3})
    payload = {"folder_path": folder, "output_path": str(tmp_path / "out"), "scale": 2}

    started = _start("upscale-images", payload)
    finished = _wait_until_finished(started["run_id"])

    assert (started["kind"], started["batch"], started["bundles_total"]) == ("upscale", False, 1)
    assert finished["status"] == "done"
    assert finished["result"]["total_images"] == 3
    assert len(finished["result"]["output_files"]) == 6


@pytest.mark.parametrize(
    ("endpoint", "kind", "fields"),
    [
        ("generate", "sheets", SHEETS),
        ("generate-cover-collage", "cover", {**SHEETS, "collage_template": "feature-spread", "seed": 7}),
    ],
)
def test_one_bundles_sheets_and_cover_run_in_the_background_too(
    tmp_path: Path, endpoint: str, kind: str, fields: dict
) -> None:
    """They answered only when done, so the page could say nothing while they ran."""
    (folder,) = _bundles(tmp_path, {"Floral bundle": 12})
    answered_out, run_out = tmp_path / "answered", tmp_path / "run"

    answered = client.post(f"/api/jobs/{endpoint}", json={"folder_path": folder, "output_path": str(answered_out), **fields})
    assert answered.status_code == 200, answered.text
    started = _start(endpoint, {"folder_path": folder, "output_path": str(run_out), **fields})
    finished = _wait_until_finished(started["run_id"])

    assert (started["kind"], started["batch"], started["bundles_total"]) == (kind, False, 1)
    assert finished["status"] == "done"
    assert str(finished["result"]).replace(str(run_out), str(answered_out)) == str(answered.json())


def test_one_bundle_with_no_images_is_refused_before_a_run_starts(tmp_path: Path, fresh_runs: RunRegistry) -> None:
    (tmp_path / "empty").mkdir()

    for endpoint in ("generate", "generate-cover-collage"):
        response = client.post(
            f"/api/jobs/runs/{endpoint}",
            json={"folder_path": str(tmp_path / "empty"), "output_path": str(tmp_path / "out"), **SHEETS},
        )
        assert response.status_code == 400, endpoint
    assert fresh_runs.latest() is None


def test_each_step_says_what_it_is_doing_and_where(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A seller asked to see what Pasteup is doing: laying out, saving and where."""
    steps: list[tuple[str, int | None, int | None]] = []
    record = Run.step

    def noting(self, label, done=None, total=None):
        steps.append((label, done, total))
        return record(self, label, done, total)

    monkeypatch.setattr(Run, "step", noting)
    (folder,) = _bundles(tmp_path, {"Floral bundle": 3})
    ready = tmp_path / "---Ready---"

    for endpoint, fields in (
        ("generate", {**SHEETS, "include_partial_page": True}),
        ("generate-cover-collage", SHEETS),
        ("print-sheets", {"papers": ["letter"]}),
        ("upscale-images", {"scale": 1, "save_as": "png"}),
    ):
        started = _start(endpoint, {"folder_path": folder, "output_path": str(ready), **fields})
        assert _wait_until_finished(started["run_id"])["status"] == "done", endpoint

    assert steps == [
        ("Laying out the sheets", None, None),
        ("Saving the sheets in ---Ready---", 0, 1),
        ("Saving the sheets in ---Ready---", 1, 1),
        ("Laying out the cover", None, None),
        ("Saving the cover in ---Ready---", None, None),
        *[("Placing images on the PDF pages in ---Ready---", done, 3) for done in range(1, 4)],
        *[("Saving images into the PNG folder", done, 3) for done in range(4)],
    ]


def test_progress_names_the_bundle_and_counts_its_images(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Paused on the second image of the second bundle, then let go."""
    parent = tmp_path / "clip-art"
    picks = _bundles(parent, {"A bundle": 2, "Floral bundle": 3, "Moths": 1})
    paused, resume = threading.Event(), threading.Event()
    save = upscaler._save

    def save_pausing_once(image, summary, stem, dpi, formats):
        if "Floral bundle" in str(summary.output_dir) and stem == "art_01" and not resume.is_set():
            paused.set()
            assert resume.wait(10)
        return save(image, summary, stem, dpi, formats)

    monkeypatch.setattr(upscaler, "_save", save_pausing_once)

    started = _start("upscale-images-batch", _batch(parent, tmp_path / "out", picks, scale=2))
    try:
        assert paused.wait(10)
        status = client.get(f"/api/jobs/runs/{started['run_id']}").json()
    finally:
        resume.set()

    assert status["status"] == "running"
    assert (status["bundle_number"], status["bundle_name"], status["bundles_done"]) == (2, "Floral bundle", 1)
    assert (status["step"], status["step_done"], status["step_total"]) == ("Upscaling images 2x into the PNG and JPG folders", 1, 3)
    assert status["result"] is None

    finished = _wait_until_finished(started["run_id"])
    assert finished["status"] == "done"
    assert (finished["bundle_number"], finished["bundle_name"], finished["step"]) == (None, None, None)


def test_sheets_say_when_they_move_on_to_the_preview_video(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    parent = tmp_path / "clip-art"
    picks = _bundles(parent, {"Floral bundle": 12})
    steps: list[str] = []

    def video_noting_the_step(*, page_paths, output_dir, **_):
        steps.append(jobs.runs.latest().snapshot()["step"])
        return str(Path(output_dir) / "preview.mp4")

    monkeypatch.setattr(jobs, "build_preview_video", video_noting_the_step)

    started = _start("generate-all-folders", _batch(parent, tmp_path / "out", picks, **SHEETS, create_video=True))

    assert _wait_until_finished(started["run_id"])["status"] == "done"
    assert steps == ["Making the preview video"]


def test_only_one_run_at_a_time(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    parent = tmp_path / "clip-art"
    picks = _bundles(parent, {"A bundle": 1, "Floral bundle": 1})
    started_saving, resume = threading.Event(), threading.Event()
    save = upscaler._save

    def save_slowly(*args):
        started_saving.set()
        assert resume.wait(10)
        return save(*args)

    monkeypatch.setattr(upscaler, "_save", save_slowly)

    first = _start("upscale-images-batch", _batch(parent, tmp_path / "out", picks, scale=2))
    try:
        assert started_saving.wait(10)
        second = client.post("/api/jobs/runs/generate-all-folders", json=_batch(parent, tmp_path / "x", picks, **SHEETS))
    finally:
        resume.set()

    assert second.status_code == 409
    assert second.json()["detail"] == (
        "Pasteup is still making upscaled images, bundle 1 of 2. Try again once it has finished."
    )
    assert _wait_until_finished(first["run_id"])["status"] == "done"
    # Free again once it has.
    assert client.post("/api/jobs/runs/generate-all-folders", json=_batch(parent, tmp_path / "x", picks, **SHEETS)).status_code == 202


def test_a_bad_request_is_refused_before_anything_starts(tmp_path: Path, fresh_runs: RunRegistry) -> None:
    parent = tmp_path / "clip-art"
    _bundles(parent, {"Floral bundle": 1})

    outside = client.post(
        "/api/jobs/runs/upscale-images-batch",
        json=_batch(parent, tmp_path / "out", [str(tmp_path)], scale=2),
    )
    no_images = client.post(
        "/api/jobs/runs/upscale-images",
        json={"folder_path": str(tmp_path / "missing"), "output_path": str(tmp_path / "out"), "scale": 2},
    )

    assert outside.status_code == 400
    assert "not inside the scanned parent folder" in outside.json()["detail"]
    assert no_images.status_code == 400
    assert fresh_runs.latest() is None


def test_a_run_that_breaks_ends_as_failed_rather_than_running(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    parent = tmp_path / "clip-art"
    picks = _bundles(parent, {"Floral bundle": 12})

    def export_onto_a_full_disk(*_, **__):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(jobs, "export_pages", export_onto_a_full_disk)

    started = _start("generate-all-folders", _batch(parent, tmp_path / "out", picks, **SHEETS))
    finished = _wait_until_finished(started["run_id"])

    assert finished["status"] == "failed"
    assert "No space left on device" in finished["error"]
    assert finished["result"] is None


def test_a_run_pasteup_has_no_record_of_is_404() -> None:
    """As after a restart: the page must not read it as still going."""
    response = client.get("/api/jobs/runs/forgotten")

    assert response.status_code == 404
    assert "stopped part way" in response.json()["detail"]


def test_the_latest_run_is_there_to_go_back_to_after_a_reload(tmp_path: Path) -> None:
    assert client.get("/api/jobs/runs/latest").status_code == 204

    (folder,) = _bundles(tmp_path, {"Floral bundle": 1})
    started = _start("upscale-images", {"folder_path": folder, "output_path": str(tmp_path / "out"), "scale": 2})
    _wait_until_finished(started["run_id"])

    latest = client.get("/api/jobs/runs/latest")
    assert latest.status_code == 200
    assert latest.json()["run_id"] == started["run_id"]
    assert latest.json()["status"] == "done"


def test_only_the_last_few_finished_runs_are_kept() -> None:
    registry = RunRegistry(keep=2)
    started = []
    for _ in range(3):
        run = registry.start(kind="cover", batch=True, bundles_total=0, work=lambda progress: JobStatus(status="ok"))
        deadline = time.monotonic() + 5
        while run.state == "running":
            assert time.monotonic() < deadline
            time.sleep(0.01)
        started.append(run)

    assert registry.get(started[0].run_id) is None
    assert [registry.get(run.run_id) for run in started[1:]] == started[1:]
