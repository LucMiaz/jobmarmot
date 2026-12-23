"""The window opens, imports the extension's records and saves the settings.

Needs tkinter and a display; skipped otherwise.
"""

import gc
import os
import sys
import time
from pathlib import Path

import pytest

tk = pytest.importorskip("tkinter")
if sys.platform.startswith("linux") and not os.environ.get("DISPLAY"):
    pytest.skip("no display", allow_module_level=True)

from jobmarmot import (config, dialogs, firefox, form, gui, i18n, jobroom,  # noqa: E402
                       settings, signature, theme, update)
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
    config.save_config({"xlsx": str(tmp_path / "R.xlsx"), "language": "fr"})
    with open_store() as store:
        store.upsert(record)
    # Tk objects may only be freed by the thread that made them. Here each test makes a
    # new window, and Python could free the previous one from the working thread of
    # this one, which then waits for seconds or crashes. The application has one window.
    gc.collect()
    gc.disable()
    app = gui.App()
    yield app
    app.destroy()
    gc.enable()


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


def open_page(window, page):
    """Open a page of the settings from the menu."""
    run_until(window, lambda: not window._busy)
    window.menus["Réglages"].invoke(i18n.tr(page.TITLE) + "…")
    return next(w for w in window.winfo_children() if isinstance(w, settings.SettingsWindow))


def closed(window, dialog):
    return run_until(window, lambda: not dialog.winfo_exists() and not window._busy)


def test_storage_is_tested_and_saved(window, tmp_path):
    dialog = open_page(window, settings.StoragePage)
    page = dialog.page
    page.backend.set(i18n.tr(config.BACKENDS["mariadb"]))
    page.show_fields(changed=True)
    page.vars["host"].set("127.0.0.1")
    page.vars["port"].set("x")
    dialog.save()
    assert "nombre" in dialog.message.cget("text")
    page.vars["port"].set("1")
    dialog.save()
    assert run_until(window, lambda: "Échec" in dialog.message.cget("text"))
    assert config.store_settings()["backend"] == "sqlite"  # nothing was kept
    page.backend.set(i18n.tr(config.BACKENDS["csv"]))
    page.show_fields(changed=True)
    page.vars["csv_path"].set(str(tmp_path / "x" / "p.csv"))
    page.test()
    assert run_until(window, lambda: "réussie" in page.result.cget("text"))
    assert config.store_settings()["backend"] == "sqlite"  # only tested
    dialog.save()
    assert closed(window, dialog)
    window._persist()  # the main window must not undo it
    assert config.store_settings()["backend"] == "csv"
    assert config.store_settings()["csv_path"].endswith("p.csv")


def test_canton_chooses_the_document(window):
    for name, document, code in (("Zürich (ZH)", "orp:de", "ZH"),
                                 ("Bern / Berne (BE)", "orp:fr", "BE"),
                                 ("Hors de Suisse", "list:fr", gui.documents.cantons.ABROAD)):
        dialog = open_page(window, settings.PersonPage)
        dialog.page.canton.set(name)
        dialog.save()
        assert closed(window, dialog)
        assert window.chosen().key == document
        saved = config.load_config()
        assert saved["document"] == document and saved["canton"] == code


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
    assert not window.update_bar.winfo_manager()  # no button without a new version
    assert run_until(window, lambda: window.update_bar.winfo_manager())
    assert "99.0" in window.update_lbl.cget("text")
    window._persist()  # must not forget the date
    window._daily_update_check()
    assert len(asked) == 1


@pytest.mark.parametrize("error", [KeyError("x"), UnicodeError("y"), RuntimeError("z")])
def test_any_connection_error_is_shown(window, monkeypatch, error):
    """"Connexion…" must never stay, whatever goes wrong."""
    def fail(*_args):
        raise error
    page = open_page(window, settings.StoragePage).page
    page.backend.set(config.BACKENDS["postgresql"])
    page.show_fields(changed=True)
    monkeypatch.setattr(settings, "open_store", fail)
    page.test()
    assert run_until(window, lambda: page.result.cget("text").startswith("Échec"))
    assert not page.test_btn.instate(["disabled"])


def test_window_answers_while_the_server_is_silent(window, monkeypatch):
    dialog = open_page(window, settings.StoragePage)
    monkeypatch.setattr(settings, "open_store", lambda *_args: time.sleep(1) or fail_store())
    start = time.time()
    dialog.page.test()
    window.update()
    assert time.time() - start < 0.5
    dialog.destroy()  # closed before the answer: nothing may break
    assert run_until(window, lambda: "Échec" in window.log.get("1.0", "end"))


def fail_store():
    raise gui.StoreError("muet")


def test_an_error_does_not_stop_the_messages(window):
    window.post(lambda: 1 / 0)
    window.say("après")
    assert run_until(window, lambda: "après" in window.log.get("1.0", "end"))
    assert "Erreur inattendue" in window.log.get("1.0", "end")


def test_unprotected_password_needs_consent(window, monkeypatch):
    """Nothing is stored after "no", and the settings file never holds it."""
    questions = []
    monkeypatch.setattr(config, "password_store", lambda: ("fichier", False))
    monkeypatch.setattr(settings.messagebox, "askyesno",
                        lambda _t, text, **_k: questions.append(text))
    page = open_page(window, settings.StoragePage).page
    page.backend.set(config.BACKENDS["postgresql"])
    page.show_fields(changed=True)
    page.password.set("topsecret")
    saved, refused = [], []
    page.save(lambda: saved.append(1), refused.append)
    assert questions and refused and not saved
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


def test_theme_is_chosen_and_kept(window):
    menu = window.menus["Apparence"]
    assert run_until(window, lambda: str(menu.cget("selectcolor")) == theme.colour(window, "text"))
    for label, dark in (("Sombre", True), ("Claire", False)):
        menu.invoke(menu.index(label))
        assert theme.is_dark(window) is dark
        window.update()  # the theme colours Tk's own widgets when the event arrives
        red = window.winfo_rgb(window.log.cget("background"))[0]
        # The ticks must be seen on the menu.
        assert run_until(window, lambda: str(menu.cget("selectcolor")) == theme.colour(window, "text"))
        assert str(menu.cget("background")) == theme.colour(window, "menu")
        assert (red < 0x8000) is dark and window.log.cget("foreground") != "black"
        assert config.load_config()["theme"] == ("dark" if dark else "light")


@pytest.mark.parametrize("answer, dark", [("Dark", True), ("Light", False), (None, False)])
def test_theme_of_the_system(window, monkeypatch, answer, dark):
    monkeypatch.setattr(theme.darkdetect, "theme", lambda: answer)
    theme.apply(window, "system")
    assert theme.is_dark(window) is dark


def test_ticks_of_the_menus_are_kept(window):
    run_until(window, lambda: not window._busy)
    for name, label, key in (("Réglages", "Synchroniser à chaque ouverture", "auto_sync"),
                             ("Réglages", "Chercher une mise à jour chaque jour", "check_updates")):
        menu = window.menus[name]
        for expected in (False, True):
            menu.invoke(menu.index(label))
            assert config.load_config()[key] is expected


def test_files_and_identity_are_saved(window, tmp_path, monkeypatch):
    dialog = open_page(window, settings.PersonPage)
    dialog.page.vars["name"].set("Exemple Marie")
    dialog.page.vars["avs"].set("756.0000.0000.00")
    window._busy = True  # as during a synchronisation, which writes the same file
    dialog.save()
    window.update()
    assert dialog.winfo_exists()
    window._busy = False
    assert closed(window, dialog)
    _, params = gui.workbook.load_workbook_data(tmp_path / "R.xlsx")
    assert params == {"name": "Exemple Marie", "avs": "756.0000.0000.00"}
    assert window.name.get() == "Exemple Marie" and window.apps

    # A folder can be changed while the workbook is open in Excel, a name cannot.
    def locked(*_args):
        raise PermissionError
    monkeypatch.setattr(gui.workbook, "save_params", locked)
    monkeypatch.setattr(gui.messagebox, "showwarning", lambda *_a, **_k: None)
    dialog = open_page(window, settings.FilesPage)
    dialog.page.vars["outdir"].set(str(tmp_path / "ailleurs"))
    dialog.save()
    assert closed(window, dialog)
    assert config.load_config()["outdir"] == str(tmp_path / "ailleurs")
    dialog = open_page(window, settings.PersonPage)
    dialog.page.vars["name"].set("Autre")
    dialog.save()
    assert run_until(window, lambda: "Rien" in dialog.message.cget("text"))
    assert window.name.get() == "Exemple Marie"


def test_another_workbook_brings_its_name(window, tmp_path, monkeypatch):
    other = tmp_path / "Autre.xlsx"
    gui.workbook.create_workbook(other)
    gui.workbook.save_params(other, "Muster Hans", "")
    dialog = open_page(window, settings.FilesPage)
    dialog.page.vars["xlsx"].set("Autre")
    dialog.save()
    assert ".xlsx" in dialog.message.cget("text")
    monkeypatch.setattr(settings.filedialog, "asksaveasfilename", lambda **_k: str(other))
    dialog.page.pick_xlsx()
    dialog.save()
    assert closed(window, dialog)
    assert window.path() == other and window.name.get() == "Muster Hans"


def test_missing_name_is_asked_before_the_document(window, monkeypatch):
    assert run_until(window, lambda: window.month.get() and not window._busy)
    window.refresh_documents("list:fr")
    monkeypatch.setattr(gui.messagebox, "askyesnocancel", lambda *_a, **_k: True)
    window.generate()
    dialog = next(w for w in window.winfo_children() if isinstance(w, settings.SettingsWindow))
    assert isinstance(dialog.page, settings.PersonPage) and not window._busy


def test_application_is_added_by_hand(window, monkeypatch):
    choose_first(window)
    window.add_application()
    editor, = (w for w in window._editors.values() if w.winfo_exists())
    editor.save()
    assert "au moins" in editor.message.cget("text")
    editor.vars["company"].set("Muster AG")
    editor.vars["title"].set("Buchhändler/in")
    editor.vars["date"].set("5.1.2027")
    editor.vars["url"].set("example.org/7")
    editor.status.set("Entretien")
    editor.save()
    assert closed(window, editor)
    assert window.month.get() == "2027-01" and window.apps[-1].source == "manuel"
    with open_store() as store:  # the extension has it too
        assert run_until(window, lambda: len(store.list()) == 2)
        new = next(r for r in store.list() if r["company"] == "Muster AG")
    assert (new["status"], new["date_applied"], new["url"]) == (
        "interview", "2027-01-05", "https://example.org/7")
    # The same one is not added twice.
    warnings = []
    monkeypatch.setattr(gui.messagebox, "showwarning", lambda *a, **_k: warnings.append(a[1]))
    run_until(window, lambda: not window._busy)
    window.add_application()
    editor, = (w for w in window._editors.values() if w.winfo_exists())
    for key, value in (("company", "muster ag"), ("title", "Buchhändler/in"), ("date", "5.1.2027")):
        editor.vars[key].set(value)
    editor.save()
    assert run_until(window, lambda: warnings and "Rien" in editor.message.cget("text"))
    assert sum(a.company == "Muster AG" for a in window.apps) == 1


@pytest.fixture
def first_start(tmp_path, monkeypatch):
    """The window as somebody sees it who opens the application for the first time."""
    monkeypatch.setattr(firefox, "is_registered", lambda: True)
    monkeypatch.setattr(update, "latest", offline)
    monkeypatch.setattr(gui, "default_workbook", lambda: tmp_path / "Documents" / "R.xlsx")
    gc.collect()
    gc.disable()
    app = gui.App()
    yield app
    app.destroy()
    gc.enable()


def assistant_of(app):
    def find():
        return next((w for w in app.winfo_children() if isinstance(w, settings.Assistant)), None)
    assert run_until(app, find)
    return find()


def test_assistant_asks_everything_at_the_first_start(first_start, tmp_path, record):
    app = first_start
    with open_store() as store:
        store.upsert(record)
    assistant = assistant_of(app)

    def go_on(step):
        assistant.save()
        assert run_until(app, lambda: assistant.step == step), assistant.message.cget("text")
    app.language.set("de")
    app.language_chosen()
    assert assistant.save_btn.cget("text") == "Weiter"
    go_on(1)
    assert isinstance(assistant.page, settings.FilesPage)
    go_on(2)
    assert not app.path().exists()  # nothing to write yet
    assistant.page.vars["name"].set("Muster Anna")
    assistant.page.canton.set("Bern / Berne (BE)")
    go_on(3)
    assistant.back()
    assert assistant.page.vars["name"].get() == "Muster Anna"
    go_on(3)
    go_on(4)
    assistant.save()
    assert run_until(app, lambda: app.apps and not app._busy)
    assert not assistant.winfo_exists()
    saved = config.load_config()
    assert (saved["language"], saved["canton"], saved["assistant"]) == ("de", "BE", "done")
    assert app.chosen().key == "orp:de" and app.name.get() == "Muster Anna"


def test_assistant_comes_back_until_it_is_finished(first_start):
    assistant = assistant_of(first_start)
    assert config.load_config()["assistant"] == "open"
    assistant.finish()
    assert config.load_config()["assistant"] == "done"


@pytest.mark.parametrize("language", list(i18n.LANGUAGES))
def test_window_in_every_language(window, language):
    """Each window can be built, and the values kept in the files stay French."""
    choose_first(window)
    window.language.set(language)
    window.language_chosen()
    window.update()
    assert config.load_config()["language"] == language
    assert window.menus["Réglages"].entrycget(0, "label") == i18n.tr("Nom, No AVS et canton") + "…"
    for page in (settings.PersonPage, settings.FilesPage, settings.StoragePage,
                 settings.BrowserPage):
        window.open_settings(page)
    window.open_signature()
    assert window.tree.item(window.tree.get_children()[0], "values")[4] == i18n.tr("en suspens")
    window.tree.selection_set(window.tree.get_children()[0])
    window.update()
    window.edit_selected()
    editor, = (w for w in window._editors.values() if w.winfo_exists())
    assert editor.changes() == {}
    editor.vars["activity"].set(i18n.tr("temps partiel"))
    editor.status.set(i18n.tr("Négatif"))
    changes = editor.changes()
    assert changes["activity"] == "temps partiel" and changes["result"] == "négatif"


def test_language_is_not_changed_behind_an_open_window(window, monkeypatch):
    monkeypatch.setattr(gui.messagebox, "showinfo", lambda *_a, **_k: None)
    window.open_settings(settings.FilesPage)
    window.language.set("it")
    window.language_chosen()
    assert i18n.current() == window.language.get() == "fr"


@pytest.mark.parametrize("page, language", [("menus.md", "en"), ("guide_fr.md", "fr")])
def test_every_menu_entry_is_documented(window, page, language):
    """An entry that is added or renamed must be explained too."""
    run_until(window, lambda: not window._busy)
    window.language.set(language)
    window.language_chosen()
    text = (Path(__file__).parents[1] / "docs" / "source" / page).read_text(encoding="utf-8")
    text = " ".join(text.split())  # a label may be broken over two lines
    for name, menu in window.menus.items():
        name = i18n.tr(name)
        assert f"**{name}**" in text or f"# {name}" in text
        for i in range(menu.index("end") + 1):
            if menu.type(i) != "separator":
                assert f"**{menu.entrycget(i, 'label')}**" in text
