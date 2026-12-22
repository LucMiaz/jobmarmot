"""The window opens, imports the extension's records and saves the settings.

Needs tkinter and a display; skipped otherwise.
"""

import os
import sys
import time

import pytest

tk = pytest.importorskip("tkinter")
if sys.platform.startswith("linux") and not os.environ.get("DISPLAY"):
    pytest.skip("no display", allow_module_level=True)

from jobmarmot import config, firefox, gui  # noqa: E402
from jobmarmot.storage import open_store  # noqa: E402


@pytest.fixture
def window(tmp_path, monkeypatch, record):
    """The main window on an empty workbook, with one record waiting."""
    monkeypatch.setattr(firefox, "is_registered", lambda: True)
    config.save_config({"xlsx": str(tmp_path / "R.xlsx")})
    with open_store() as store:
        store.upsert(record)
    app = gui.App()
    yield app
    app.destroy()


def run_until(app, check, seconds=15):
    """Run the event loop until *check()* is true."""
    end = time.time() + seconds
    while time.time() < end and not check():
        app.update()
        time.sleep(0.02)
    return check()


def test_records_are_imported_when_the_window_opens(window):
    assert run_until(window, lambda: window.tree.get_children())
    values = window.tree.item(window.tree.get_children()[0], "values")
    assert values[:2] == ("04.12.2026", "Exemple SA")


def test_settings_window_tests_and_saves(window, tmp_path):
    run_until(window, lambda: not window._busy)
    settings = gui.SettingsWindow(window)
    settings.backend.set(config.BACKENDS["csv"])
    settings._show_fields(changed=True)
    settings.vars["csv_path"].set(str(tmp_path / "x" / "p.csv"))
    settings.test(save=True)
    assert "Réglages enregistrés" in settings.result.cget("text")
    assert config.store_settings()["backend"] == "csv"
    window._persist()  # the main window must not undo it
    assert config.store_settings()["csv_path"].endswith("p.csv")
    settings.backend.set(config.BACKENDS["mariadb"])
    settings._show_fields(changed=True)
    settings.vars["host"].set("127.0.0.1")
    settings.vars["port"].set("1")
    settings.test()
    assert settings.result.cget("text").startswith("Échec")
