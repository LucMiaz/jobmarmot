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
    run_until(window, lambda: "Connexion…" not in settings.result.cget("text"))
    assert "Réglages enregistrés" in settings.result.cget("text")
    assert config.store_settings()["backend"] == "csv"
    window._persist()  # the main window must not undo it
    assert config.store_settings()["csv_path"].endswith("p.csv")
    settings.backend.set(config.BACKENDS["mariadb"])
    settings._show_fields(changed=True)
    settings.vars["host"].set("127.0.0.1")
    settings.vars["port"].set("1")
    settings.test()
    run_until(window, lambda: "Connexion…" not in settings.result.cget("text"))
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


@pytest.mark.parametrize("error", [KeyError("x"), UnicodeError("y"), RuntimeError("z")])
def test_any_connection_error_is_shown(window, monkeypatch, error):
    """"Connexion…" must never stay, whatever goes wrong."""
    def fail(*_args):
        raise error
    settings = gui.SettingsWindow(window)
    settings.backend.set(config.BACKENDS["postgresql"])
    settings._show_fields(changed=True)
    monkeypatch.setattr(gui, "open_store", fail)
    settings.test()
    assert run_until(window, lambda: settings.result.cget("text").startswith("Échec"))
    assert not settings.test_buttons[0].instate(["disabled"])


def test_window_answers_while_the_server_is_silent(window, monkeypatch):
    monkeypatch.setattr(gui, "open_store", lambda *_args: time.sleep(1) or fail_store())
    settings = gui.SettingsWindow(window)
    start = time.time()
    settings.test()
    window.update()
    assert time.time() - start < 0.5
    settings.destroy()  # closed before the answer: nothing may break
    assert run_until(window, lambda: "Échec" in window.log.get("1.0", "end"))


def fail_store():
    raise gui.StoreError("muet")


def test_an_error_does_not_stop_the_messages(window):
    window._post(lambda: 1 / 0)
    window.say("après")
    assert run_until(window, lambda: "après" in window.log.get("1.0", "end"))
    assert "Erreur inattendue" in window.log.get("1.0", "end")


def test_unprotected_password_needs_consent(window, monkeypatch):
    """Nothing is stored after "no", and the settings file never holds it."""
    questions = []
    monkeypatch.setattr(config, "password_store", lambda: ("fichier", False))
    monkeypatch.setattr(gui.messagebox, "askyesno", lambda _t, text, **_k: questions.append(text))
    settings = gui.SettingsWindow(window)
    settings.backend.set(config.BACKENDS["postgresql"])
    settings._show_fields(changed=True)
    settings.password.set("topsecret")
    settings.test(save=True)
    assert questions and settings.result.cget("text") == ""
    assert "topsecret" not in (config.config_dir() / "config.json").read_text(encoding="utf-8")


def choose_first(app):
    """Wait for the first import, then choose its row."""
    assert run_until(app, lambda: app.tree.get_children() and not app._busy)
    app.tree.selection_set(app.tree.get_children()[0])
    app.update()
    return app.selected()[0]


def stored():
    with open_store() as store:
        return store.list()[0]


def test_status_is_changed_with_one_click(window):
    choose_first(window)
    assert window.status_btns["applied"].instate(["disabled"])  # its status now
    window.status_btns["rejected"].invoke()
    assert run_until(window, lambda: stored()["status"] == "rejected" and not window._busy)
    assert window.tree.item(window.tree.selection()[0], "values")[4] == "négatif"  # still chosen
    assert stored()["date_rejected"]
    window.set_status("withdrawn")
    assert run_until(window, lambda: stored()["status"] == "withdrawn" and not window._busy)


def test_change_waits_for_a_running_step(window):
    app = choose_first(window)
    window._run("Lent", lambda: time.sleep(0.5))
    window.save_edits([(app, {"notes": "attendu"})])
    assert run_until(window, lambda: stored()["notes"] == "attendu")


def test_application_is_edited_in_its_window(window):
    choose_first(window)
    window.edit_selected()
    window.edit_selected()  # does not open a second one
    editor, = window._editors.values()
    assert editor.changes() == {}
    editor.vars["date"].set("31.2.2027")
    editor.save()
    assert "n'est pas une date" in editor.message.cget("text")
    editor.vars["date"].set("5.1.2027")
    editor.vars["company"].set("Muster AG")
    editor.texts["description"].insert("end", "\nPlus de texte")
    editor.status.set("Engagement")
    editor.status_chosen()
    assert editor.vars["hired_date"].get()
    editor.save()
    assert run_until(window, lambda: not editor.winfo_exists())
    assert run_until(window, lambda: stored()["status"] == "hired" and not window._busy)
    assert stored()["company"] == "Muster AG" and stored()["description"].endswith("Plus de texte")
    assert window.month.get() == "2027-01"  # follows the application
    assert window.selected()[0].company == "Muster AG"


def test_edits_stay_when_excel_is_open(window, monkeypatch):
    warnings = []
    monkeypatch.setattr(gui.messagebox, "showwarning", lambda *a, **_k: warnings.append(a))
    choose_first(window)
    window.edit_selected()
    editor, = window._editors.values()
    editor.vars["contact"].set("Frau Beispiel")

    def locked(*_args):
        raise PermissionError
    with monkeypatch.context() as m:
        m.setattr(gui.workbook, "save_edits", locked)
        editor.save()
        assert run_until(window, lambda: "Rien" in editor.message.cget("text") and warnings)
    assert run_until(window, lambda: not window._busy)
    editor.save()
    assert run_until(window, lambda: stored()["contact"] == "Frau Beispiel")


def test_closing_asks_about_unsaved_changes(window, monkeypatch):
    choose_first(window)
    window.edit_selected()
    editor, = window._editors.values()
    editor.texts["notes"].insert("end", "x")
    monkeypatch.setattr(gui.messagebox, "askyesnocancel", lambda *_a, **_k: None)
    window.close()
    assert window.winfo_exists() and editor.winfo_exists()
    monkeypatch.setattr(gui.messagebox, "askyesnocancel", lambda *_a, **_k: False)
    assert window._close_editors() and not editor.winfo_exists()
