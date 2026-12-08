"""The launch page says which version runs and whether a newer one is out."""

import io
import json

import pytest
from fastapi.testclient import TestClient

from pasteup import __version__
from pasteup.main import app
from pasteup.services import update_check
from pasteup.services.update_check import NO_UPDATE_CHECK_ENV_VAR, check_version

client = TestClient(app)


@pytest.fixture
def check_on(monkeypatch):
    """Turn the check on, with PyPI's answer set by the test."""
    monkeypatch.delenv(NO_UPDATE_CHECK_ENV_VAR)
    answer = {"latest": "0.6.0", "asked": 0}

    def fake_fetch():
        answer["asked"] += 1
        return answer["latest"]

    monkeypatch.setattr(update_check, "_fetch_latest_release", fake_fetch)
    return answer


@pytest.mark.parametrize(
    ("current", "latest", "status"),
    [
        ("0.5.0", "0.6.0", "outdated"),
        ("0.5.9", "0.6.0", "outdated"),
        ("0.9.0", "0.10.0", "outdated"),  # numbers, not text: "0.9" sorts after "0.10" as text
        ("0.5.0", "1.0", "outdated"),
        ("0.6.0", "0.6.0", "latest"),
        ("0.6", "0.6.0", "latest"),
        ("0.7.0", "0.6.0", "latest"),  # a build from GitHub ahead of PyPI is not old
        ("0.6.0.dev1", "0.6.0", "unknown"),  # a development build is neither
        ("0.6.0rc1", "0.6.0", "unknown"),
    ],
)
def test_the_running_version_is_compared_with_the_newest_release(check_on, current, latest, status) -> None:
    check_on["latest"] = latest

    report = check_version(current)

    assert report.status == status
    assert report.current == current
    assert (report.message != "") == (status != "unknown")


def test_an_old_version_is_told_how_to_update(check_on) -> None:
    message = check_version("0.5.0").message

    assert "0.6.0" in message
    assert "pipx upgrade pasteup" in message
    assert "uv tool upgrade pasteup" in message


def test_no_answer_from_pypi_says_nothing_rather_than_guessing(check_on) -> None:
    check_on["latest"] = None

    report = check_version("0.5.0")

    assert (report.status, report.latest, report.message) == ("unknown", None, "")


def test_the_check_can_be_turned_off(check_on, monkeypatch) -> None:
    monkeypatch.setenv(NO_UPDATE_CHECK_ENV_VAR, "1")

    assert check_version("0.1.0").status == "unknown"
    assert check_on["asked"] == 0


def test_one_answer_serves_every_load(check_on) -> None:
    for _ in range(3):
        check_version("0.5.0")

    assert check_on["asked"] == 1


def test_a_failed_ask_is_asked_again_sooner_than_a_good_one(check_on, monkeypatch) -> None:
    now = [1000.0]
    monkeypatch.setattr(update_check.time, "monotonic", lambda: now[0])
    check_on["latest"] = None
    check_version("0.5.0")

    check_on["latest"] = "0.6.0"
    now[0] += update_check.FAILURE_TTL_SECONDS + 1
    assert check_version("0.5.0").status == "outdated"

    now[0] += update_check.FAILURE_TTL_SECONDS + 1
    check_version("0.5.0")
    assert check_on["asked"] == 2  # the good answer is still fresh


def test_pypis_answer_is_read_for_its_newest_release(monkeypatch) -> None:
    body = json.dumps({"info": {"version": "0.6.0"}, "releases": {}}).encode()
    monkeypatch.setattr(update_check.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(body))

    assert update_check._fetch_latest_release() == "0.6.0"


@pytest.mark.parametrize("body", [b"not json", b"{}", b'{"info": {"version": 6}}', b'{"info": null}'])
def test_a_page_that_is_not_pypis_answer_counts_as_no_answer(monkeypatch, body) -> None:
    monkeypatch.setattr(update_check.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(body))

    assert update_check._fetch_latest_release() is None


def test_no_connection_counts_as_no_answer(monkeypatch) -> None:
    def offline(*args, **kwargs):
        raise OSError("no route to host")

    monkeypatch.setattr(update_check.urllib.request, "urlopen", offline)

    assert update_check._fetch_latest_release() is None


def test_the_version_route_answers_for_the_page(check_on) -> None:
    check_on["latest"] = "99.0.0"

    response = client.get("/api/jobs/version")

    assert response.status_code == 200
    body = response.json()
    assert body["current"] == __version__
    assert body["latest"] == "99.0.0"
    assert body["status"] == "outdated"
    assert "99.0.0" in body["message"]


def test_the_launch_page_names_its_version_without_waiting_for_pypi() -> None:
    # The autouse fixture fails any test that reaches PyPI: rendering must not.
    response = client.get("/")

    assert response.status_code == 200
    assert f"Version {__version__}" in response.text
    assert 'id="version-message"' in response.text
