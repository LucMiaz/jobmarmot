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

from jobmarmot import config, dialogs, firefox, form, gui, jobroom, signature, update  # noqa: E402
from jobmarmot.storage import open_store  # noqa: E402


def offline():
    """Stand-in for GitHub: the tests never use the network."""
    raise update.UpdateError("hors ligne")


@pytest.fixture
def window(tmp_path, monkeypatch, record):
    """The main window on an empty workbook, with one record waiting."""
    monkeypatch.setattr(firefox, "is_registered", lambda: True)
    monkeypatch.setattr(update, "latest", offline)
    monkeypatch.setattr(gui, "open_path", lambda path: None)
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


def test_canton_chooses_the_document(window):
    run_until(window, lambda: not window._busy)
    window.canton.set(next(x for x in gui.cantons.labels() if "(ZH)" in x))
    window.choose_canton()
    assert window.chosen().key == "orp:de"
    window.canton.set(gui.cantons.ABROAD)
    window.choose_canton()
    assert window.chosen().key == "list:en"
    saved = config.load_config()
    assert saved["document"] == "list:en" and saved["canton"] == gui.cantons.ABROAD


def test_month_is_generated_signed_and_prepared(window, tmp_path):
    """The path a user follows each month, with the plain list."""
    run_until(window, lambda: window.month.get() and not window._busy)
    signature.from_strokes([[(0, 0), (120, 60)]])
    window._signature_changed()
    assert window.sign.get()
    window.name.set("Exemple Marie")
    window.outdir.set(str(tmp_path / "PDF"))
    window.refresh_documents("list:de")
    window.generate()
    out = tmp_path / "PDF" / "Postulations_2026-12.pdf"
    assert run_until(window, out.exists)
    window.prepare_jobroom()
    assert jobroom.prepared()["month"] == "2026-12"


def test_fields_of_a_form_are_confirmed(window, monkeypatch):
    """Lines never looked at cause a question; "no" keeps the window open."""
    questions = []
    monkeypatch.setattr(dialogs.messagebox, "askyesno",
                        lambda _t, text, **_k: questions.append(text) or len(questions) > 1)
    saved, opened = [], []
    mapping = dialogs.MappingWindow(window, form.find_template(), opened.append, saved.append)
    mapping.unchecked = {0}
    mapping.preview()
    mapping.show_numbers()
    assert len(opened) == 2 and all(p.exists() for p in opened)
    mapping.confirm()
    assert not saved and mapping.winfo_exists()
    mapping.confirm()
    assert saved and not mapping.winfo_exists()
    again = dialogs.MappingWindow(window, saved[0].path, opened.append, saved.append, saved[0])
    assert again.entries() == [s.entry for s in again.suggestions] and not again.unchecked
    again.destroy()


def test_new_version_is_announced_once_a_day(window, monkeypatch):
    run_until(window, lambda: not window._busy)
    asked = []
    monkeypatch.setattr(update, "latest", lambda: asked.append(1) or update.Release("99.0"))
    window._daily_update_check()
    assert run_until(window, lambda: "Mettre" in window.update_btn.cget("text"))
    window._persist()  # must not forget the date
    window._daily_update_check()
    assert len(asked) == 1
