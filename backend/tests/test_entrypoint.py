"""Điểm vào của tiến trình api."""

import pytest

from sdlc_brain import __main__ as entry
from sdlc_brain.settings import Settings

SLOWEST_BACKGROUND_TAB_SECONDS = 60


def test_idle_connections_outlive_the_polling_of_the_web_ui(monkeypatch: pytest.MonkeyPatch):
    options = {}
    monkeypatch.setattr(entry, "get_settings", Settings)
    monkeypatch.setattr(entry, "configure_logging", lambda level: None)
    monkeypatch.setattr(entry.uvicorn, "run", lambda app, **given: options.update(given))
    assert entry.main(["api", "--port", "8123"]) == 0
    assert options["port"] == 8123
    assert options.get("timeout_keep_alive", 5) > SLOWEST_BACKGROUND_TAB_SECONDS
