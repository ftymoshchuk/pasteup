import os

# TestClient addresses every request to "testserver", which the app's Host check
# refuses by default. Set before any test module imports the app.
os.environ.setdefault("PASTEUP_ALLOWED_HOSTS", "testserver")

import pytest


@pytest.fixture(autouse=True)
def no_update_check_over_the_network(monkeypatch):
    """No test asks PyPI: the check is off unless a test turns it on and fakes the ask."""
    from pasteup.services import update_check

    monkeypatch.setenv(update_check.NO_UPDATE_CHECK_ENV_VAR, "1")
    monkeypatch.setattr(update_check, "_answer", None)
    monkeypatch.setattr(
        update_check.urllib.request,
        "urlopen",
        lambda *args, **kwargs: pytest.fail("a test reached for PyPI without faking the ask"),
    )
