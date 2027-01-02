"""The window opens, imports the extension's records and saves the settings.

Needs tkinter and a display; skipped otherwise.
"""

import gc
import io
import json
import os
import struct
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import pytest

tk = pytest.importorskip("tkinter")
if sys.platform.startswith("linux") and not os.environ.get("DISPLAY"):
    pytest.skip("no display", allow_module_level=True)

from jobmarmot import (chatbots, config, coverletters, dialogs, dossier, dossierwindow, firefox, form, gui, i18n,  # noqa: E402
                       letterfiles, letters, lettertemplates, letterwindow,
                       jobroom, moresites, native_host, orppdf, palettes, posts, profilepage, profiles, searchpages,
                       settings, signature, sources, theme, update, userdata, webpage)
from jobmarmot.storage import StoreError, open_store  # noqa: E402
from jobmarmot.storage.tables import DOCUMENTS, NOTES, SETTINGS  # noqa: E402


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
    run_until(window, lambda: window.has_data() and not window._busy)
    window.search_changed(posts.Search(exclude=["Praktikum"]))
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
    page.place.set("csv")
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
    # Everything went along, and is used from there.
    assert "Praktikum" in (tmp_path / "x" / "p_settings.csv").read_text(encoding="utf-8")
    assert "Exemple SA" in (tmp_path / "x" / "p.csv").read_text(encoding="utf-8")
    assert window.search.exclude == ["Praktikum"]
    assert at_next_start().search.exclude == ["Praktikum"]
    # Back, without copying: the database is as it was left.
    window.search_changed(posts.Search(exclude=["Stage"]))
    dialog = open_page(window, settings.StoragePage)
    assert "p.csv" in dialog.page.body.winfo_children()[0].cget("text")
    dialog.page.place.set("database")
    dialog.page.show_fields(changed=True)
    dialog.page.copy.set(False)
    dialog.save()
    assert closed(window, dialog)
    assert window.search.exclude == ["Praktikum"]
    assert "Stage" in (tmp_path / "x" / "p_settings.csv").read_text(encoding="utf-8")


def at_next_start():
    """What the next start would find: the posts, and the criteria."""
    data = userdata.Keeper(print).load()
    return SimpleNamespace(box=data.box, settings=data.settings,
                           search=posts.Search.from_config(data.settings))


def test_data_that_cannot_be_read_are_not_replaced(tmp_path, window, monkeypatch):
    run_until(window, lambda: window.has_data() and not window._busy)
    window.search_changed(posts.Search(exclude=["Praktikum"]))
    window.keeper.flush()
    told = []
    monkeypatch.setattr(gui.messagebox, "showinfo", lambda _t, text: told.append(text))

    def broken(*_args):
        raise StoreError("hors service")
    with monkeypatch.context() as patch:
        patch.setattr(userdata, "open_store", broken)
        window.keeper.ready = False
        window.load_data()
        assert run_until(window, lambda: "hors service" in window.log.get("1.0", "end"))
        window.open_settings(searchpages.SearchPage)
        assert told and not any(isinstance(w, settings.SettingsWindow)
                                for w in window.winfo_children())
        assert run_until(window, lambda: not window.loading)
    window.load_data()  # the database answers again
    assert run_until(window, window.has_data)
    assert window.search.exclude == ["Praktikum"]


def test_data_just_read_are_not_ready_before_the_window_uses_them(window, monkeypatch):
    """The thread is done, but its result still waits for the window."""
    run_until(window, lambda: window.has_data() and not window._busy)
    told = []
    monkeypatch.setattr(gui.messagebox, "showinfo", lambda _t, text: told.append(text))
    window.load_data()
    end = time.time() + 15
    while window._calls.empty() and time.time() < end:
        time.sleep(0.01)  # without the event loop, so the window does not take the result
    assert window.keeper.ready and not window.data_ready() and told
    assert run_until(window, window.data_ready)


def test_the_user_may_stay_if_changes_are_not_written(window, monkeypatch):
    run_until(window, lambda: window.has_data() and not window._busy)
    asked = []
    monkeypatch.setattr(gui.messagebox, "askyesno", lambda _t, text, **_k: asked.append(text))
    with monkeypatch.context() as patch:
        patch.setattr(window.keeper, "waiting", lambda: True)
        patch.setattr(window.keeper, "flush", lambda: 1 / 0)
        window.close()
    assert len(asked) == 1 and window.winfo_exists()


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


def test_month_is_generated_signed_and_prepared(window, tmp_path, monkeypatch):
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
    assert window.folder_btn.instate(["disabled"])
    assert window.generate_btn.cget("style") == "Accent.TButton"
    assert run_until(window, lambda: out.exists() and not window._busy)
    # Now the folder is the next step.
    assert window.folder_btn.instate(["!disabled"])
    assert window.folder_btn.cget("style") == "Accent.TButton" != window.generate_btn.cget("style")
    assert "PDF généré le" in window.count_lbl.cget("text")
    opened = []
    monkeypatch.setattr(gui, "open_path", opened.append)
    window.folder_btn.invoke()
    assert opened == [tmp_path / "PDF"]
    window.prepare_jobroom()
    assert run_until(window, lambda: not window._busy)
    assert jobroom.prepared()["month"] == "2026-12"


def test_avs_number_is_ticked_once_it_is_known(window, tmp_path, monkeypatch):
    """The tick follows the settings until the user has chosen, and then stays."""
    assert run_until(window, lambda: window.tree.get_children() and not window._busy)
    window.avs.set("")
    assert not window.with_avs.get()
    window.avs.set("756.0000.0000.00")
    assert window.with_avs.get()
    window.with_avs.set(False)
    window._choose_avs()
    window.avs.set("756.0000.0000.17")
    assert not window.with_avs.get() and config.load_config()["with_avs"] is False
    given = []
    monkeypatch.setattr(gui.documents, "generate", lambda _d, _a, params, *_: given.append(params) or [])
    window.name.set("Exemple Marie")
    window.outdir.set(str(tmp_path / "PDF"))
    window.refresh_documents("orp:fr")
    window.generate()
    assert run_until(window, lambda: given and not window._busy)
    assert given[0] == {"name": "Exemple Marie", "avs": ""}


def test_pdf_received_from_the_orp_is_added(window, tmp_path, monkeypatch):
    """Good files are kept although one of them is refused."""
    from test_orppdf import received
    good = received(tmp_path / "good.pdf", "janvier 2027")
    warnings = []
    monkeypatch.setattr(gui.messagebox, "showwarning", lambda _t, text: warnings.append(text))
    monkeypatch.setattr(gui.filedialog, "askopenfilenames",
                        lambda **_k: (str(form.find_template()), str(good)))
    window.refresh_documents("list:de")
    window.add_received()
    assert len(warnings) == 1 and orppdf.path_for("2027-01").exists()
    assert window.chosen().key == "orp:fr"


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


def test_assistant_asks_everything_at_the_first_start(first_start, tmp_path, record, monkeypatch):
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
    assistant.page.words.insert("1.0", "Buchhändler*")
    searched = []
    monkeypatch.setattr(sources, "read_all", lambda known, search, say: searched.append(search)
                        or {})
    go_on(5)
    assert isinstance(assistant.page, searchpages.SitesPage) and not searched
    # The general sites are ticked, those of a field are only proposed.
    assert all(assistant.page.tree.set(key, "on") == "✓" for key in sources.SOURCES)
    assert not any(assistant.page.tree.set(key, "on") for key in moresites.MORE)
    for key in ("jobs.sbb.ch", "naturschutz.ch"):
        assistant.page.tree.selection_set(key)
        assistant.page.toggle()
    go_on(6)
    assert isinstance(assistant.page, settings.JobRoomPage)
    assistant.page.workload.set("empty")
    go_on(7)
    assistant.save()
    assert run_until(app, lambda: app.apps and not app._busy)
    assert not assistant.winfo_exists()
    saved = config.load_config()
    assert (saved["language"], saved["canton"], saved["assistant"]) == ("de", "BE", "done")
    assert app.jobroom_options()["workload"] == "empty"
    assert app.chosen().key == "orp:de" and app.name.get() == "Muster Anna"
    assert run_until(app, lambda: searched and not app.searching)
    assert [(s.words, s.off, s.on) for s in searched] == [
        (["Buchhändler*"], ["jobs.sbb.ch"], ["naturschutz.ch"])]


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
                 settings.BrowserPage, searchpages.SearchPage, searchpages.SitesPage):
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


@pytest.mark.parametrize("page, language", [
    (f"{language}/menus.md", language) for language in i18n.LANGUAGES])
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


# ── New posts ─────────────────────────────────────────────────────────

def found_posts():
    """What the sites would answer."""
    def post(n, title, text="", place="Berne", **values):
        return posts.Post(f"jobs.admin.ch:{n}", "jobs.admin.ch", {"fr": posts.Version(
            title, "Office des exemples", place, f"https://jobs.example/{n}", text, text)},
            published=f"2026-12-{n:02d}", **values)
    return {p.key: p for p in (
        post(1, "Juriste", "Droit des assurances, RFIA"),
        post(2, "Documentaliste", "Étiquettes RFID et catalogues", "Genève", low=80, high=100),
        post(3, "Spécialiste RFID", "Conseil aux cantons", low=50, high=50, cantons=["BE"]))}


@pytest.fixture
def searching(window, monkeypatch):
    """The main window, with sites that answer at once; returns it and the calls."""
    calls = []

    def read_all(known, search, say):
        calls.append(search)
        say("lu")
        return found_posts()
    monkeypatch.setattr(sources, "read_all", read_all)
    run_until(window, lambda: window.tree.get_children() and window.has_data()
              and not window._busy)
    return window, calls


def titles(dialog):
    return [dialog.tree.set(row, "title") for row in dialog.tree.get_children()]


def criteria_page(window):
    return next(w for w in window.winfo_children() if isinstance(w, settings.SettingsWindow)
                and isinstance(w.page, searchpages.SearchPage))


def search_for(window, words):
    """Open the tab of the posts as at the first time, and give the words."""
    window.menus["Annonces"].invoke("Annonces trouvées…")
    dialog = window.posts_panel
    page = criteria_page(window)  # asked for, since there are no criteria yet
    page.page.words.insert("1.0", words)
    page.save()
    assert run_until(window, lambda: not page.winfo_exists() and not window.searching)
    return dialog


def test_posts_are_searched_kept_and_applied_to(searching, monkeypatch):
    window, calls = searching
    window.search_posts()
    criteria_page(window).destroy()  # without words nothing is read
    assert not calls
    dialog = search_for(window, "RFID, Archiv*")
    assert calls[0].words == ["RFID", "Archiv*"] and len(calls) == 1
    # The word in the title comes first; "RFIA" is not "RFID".
    assert titles(dialog) == ["Spécialiste RFID", "Documentaliste"]
    assert "RFID" in dialog.text.get(*dialog.text.tag_ranges("found")[:2])
    dialog.buttons["dismiss"].invoke()
    assert titles(dialog) == ["Documentaliste"]
    dialog.buttons["keep"].invoke()
    assert titles(dialog) == [] and "(1)" in dialog.tabs["kept"].cget("text")
    dialog.tabs["dismissed"].invoke()
    assert titles(dialog) == ["Spécialiste RFID"]
    dialog.buttons["back"].invoke()
    dialog.tabs["kept"].invoke()
    assert titles(dialog) == ["Documentaliste"]
    opened = []
    monkeypatch.setattr(gui.webbrowser, "open", opened.append)
    dialog.buttons["open"].invoke()
    assert opened == ["https://jobs.example/2"]
    # Everything is filled in, so it can be saved as it is.
    dialog.buttons["applied"].invoke()
    editor, = (w for w in window._editors.values() if w.winfo_exists())
    assert editor.vars["rate"].get() == "80-100"
    editor.save()
    assert closed(window, editor)
    assert any(a.title == "Documentaliste" and a.source == "jobs.admin.ch" for a in window.apps)
    assert run_until(window, lambda: titles(dialog) == [])  # no longer to be done
    window.tabs.select(0)
    window.update()
    window.keeper.flush()
    assert at_next_start().box.seen


def test_new_posts_are_announced_once(searching):
    window, calls = searching
    window.search = posts.Search(words=["RFID"])
    window.search_posts(asked=False)  # as each day
    assert run_until(window, lambda: calls and not window.searching)
    assert not window.posts_shown() and "(2)" in window.tabs.tab(window.posts_panel, "text")
    assert window.posts_bar.winfo_manager() and "2" in window.posts_lbl.cget("text")
    window.open_posts()
    window.update()
    assert not window.posts_bar.winfo_manager()
    window.tabs.select(0)
    window.update()
    assert not window.posts_bar.winfo_manager()  # they were seen, but still wait
    assert "(2)" in window.tabs.tab(window.posts_panel, "text")
    # Once a day is enough, and other filters alone do not read the sites again.
    window._start()
    window.search_changed(posts.Search(words=["RFID"], cantons=["GE"]))
    run_until(window, lambda: not window._busy)
    assert len(calls) == 1
    assert [m.version.title for m in window.matches()] == ["Documentaliste"]
    window.keeper.flush()
    assert at_next_start().search.cantons == ["GE"]


def test_an_empty_list_says_why(searching):
    """The only post that fits was applied to: this must not look like a failure."""
    window, _calls = searching
    window.apps.append(gui.Application(company="Office des exemples", title="Juriste"))
    window.search_changed(posts.Search(words=["RFIA"]))
    assert window.posts_shown()  # who asks for a search sees its result
    assert run_until(window, lambda: "0 annonce(s) à voir" in window.log.get("1.0", "end"))
    assert "1 annonce(s) correspondent" in window.log.get("1.0", "end")
    text = window.posts_panel.text.get("1.0", "end")
    assert "RFIA" in text and "déjà postulé" in text
    assert "1 déjà" in window.posts_panel.status.cget("text")


def test_a_wrong_decision_is_found_and_changed(searching):
    window, _calls = searching
    dialog = search_for(window, "RFID")
    assert "decision" not in dialog.tree["displaycolumns"]  # the same for the whole list
    dialog.buttons["dismiss"].invoke()
    dialog.buttons["keep"].invoke()
    dialog.tabs["all"].invoke()
    assert "decision" in dialog.tree["displaycolumns"]
    assert "(2)" in dialog.tabs["all"].cget("text")
    dialog.sorter.click("decision")

    def decisions():
        return {dialog.tree.set(r, "title"): dialog.tree.set(r, "decision")
                for r in dialog.tree.get_children()}
    assert list(decisions().items()) == [("Spécialiste RFID", "Écartée"),
                                         ("Documentaliste", "Gardée")]
    dialog.tree.selection_set(dialog.tree.get_children()[0])
    dialog._show()
    assert dialog.buttons["dismiss"].instate(["disabled"])
    dialog.buttons["keep"].invoke()
    assert set(decisions().values()) == {"Gardée"}
    # The same post stays chosen, so that the decision can be changed again.
    assert dialog.chosen().version.title == "Spécialiste RFID"
    dialog.buttons["back"].invoke()
    assert decisions()["Spécialiste RFID"] == "À voir"


def test_posts_are_sorted_by_any_column(searching):
    window, _calls = searching
    dialog = search_for(window, "RFID, RFIA")
    usual = titles(dialog)
    assert usual == ["Spécialiste RFID", "Documentaliste", "Juriste"]
    dialog.sorter.click("title")
    assert titles(dialog) == ["Documentaliste", "Juriste", "Spécialiste RFID"]
    assert dialog.tree.heading("title", "text") == "Poste ▲"
    dialog.refresh()
    assert titles(dialog) == ["Documentaliste", "Juriste", "Spécialiste RFID"]  # kept
    assert ["stripe" in dialog.tree.item(r, "tags") for r in dialog.tree.get_children()] == [
        False, True, False]
    dialog.sorter.click("title")
    assert titles(dialog) == ["Spécialiste RFID", "Juriste", "Documentaliste"]
    dialog.sorter.click("title")
    assert titles(dialog) == usual and dialog.tree.heading("title", "text") == "Poste"
    # A post without workload comes last in both directions.
    dialog.sorter.click("rate")
    assert titles(dialog) == ["Spécialiste RFID", "Documentaliste", "Juriste"]
    dialog.sorter.click("rate")
    assert titles(dialog) == ["Documentaliste", "Spécialiste RFID", "Juriste"]
    # The one below the post just dismissed is chosen, in the order shown.
    dialog.tree.selection_set(dialog.tree.get_children()[1])
    dialog.buttons["dismiss"].invoke()
    assert dialog.chosen().version.title == "Juriste"


def test_criteria_are_checked(searching):
    window, _calls = searching
    window.open_settings(searchpages.SearchPage)
    dialog = criteria_page(window)
    page = dialog.page
    for change, message in ((lambda: page.words.insert("1.0", "*"), "ni lettre"),
                            (lambda: page.places.set("BE, --"), "--"),
                            (lambda: page.low.set("x"), "de 0 à 100"),
                            (lambda: page.low.set("90") or page.high.set("80"), "de 0 à 100")):
        page.words.delete("1.0", "end")
        page.places.set("ju, Besançon")
        page.low.set("0")
        page.high.set("100")
        change()
        dialog.save()
        assert message in dialog.message.cget("text")
    assert not window.search.words  # nothing was kept
    search = page.criteria
    page.high.set("100")
    page.low.set("0")
    assert (search().cantons, search().places) == (["JU"], ["Besançon"])


def test_a_search_that_fails_can_be_repeated(searching, monkeypatch):
    window, _calls = searching

    def crash(*_args):
        raise RuntimeError("panne")
    monkeypatch.setattr(sources, "read_all", crash)
    window.search_changed(posts.Search(words=["RFID"]))
    assert run_until(window, lambda: "panne" in window.log.get("1.0", "end"))
    assert not window.searching and window.box.last == ""


def test_a_post_saved_in_the_browser_is_among_those_kept(searching, record):
    """From the Job-Room, for example, which only the extension may read."""
    window, _calls = searching
    url = "https://www.job-room.ch/job-search/1"
    with open_store() as store:
        store.upsert({**record, "uid": "", "url": url, "title": "Fonds anciens",
                      "company": "Muster AG", "status": "saved", "date_applied": "", "ref": ""})
    window.import_extension()
    run_until(window, lambda: window.box.saved)
    window.open_posts()
    criteria_page(window).destroy()
    dialog = window.posts_panel
    dialog.tabs["kept"].invoke()
    assert titles(dialog) == ["Fonds anciens"]
    dialog.buttons["applied"].invoke()
    editor, = (w for w in window._editors.values() if w.winfo_exists())
    editor.save()
    assert closed(window, editor)
    # The record of the extension is completed, not doubled.

    def dated():
        with open_store() as store:
            found = [r for r in store.list() if r["url"] == url]
        return len(found) == 1 and found[0]["date_applied"] and found[0]["status"] == "applied"
    assert run_until(window, dated)
    assert run_until(window, lambda: titles(dialog) == [])


def save_in_browser(record, signal=True, **values):
    """What the bridge does, one older than version 1.17 without the signal."""
    message = {"cmd": "upsert", "record": {**record, **values}}
    if signal:
        native_host.serve(io.BytesIO(struct.pack("=I", len(raw := json.dumps(message).encode()))
                                     + raw), io.BytesIO())
    else:
        native_host.handle(message)


@pytest.mark.parametrize("signal", [True, False], ids=["signal", "back to the window"])
def test_a_post_saved_while_the_window_is_open_appears(searching, record, signal):
    window, _calls = searching
    run_until(window, lambda: not window._look_due and not window._looking)
    waiting = {"url": "https://www.job-room.ch/job-search/1", "status": "saved",
               "date_applied": "", "ref": "", "company": "Muster AG"}
    window.posts_panel.tabs["kept"].invoke()
    save_in_browser(record, signal, **waiting, title="Fonds anciens")
    if not signal:
        window._focused = False  # the browser was in front
        window.focus_force()
    assert run_until(window, lambda: titles(window.posts_panel) == ["Fonds anciens"])
    assert not window._sync_due  # the workbook is not concerned


def test_the_text_being_read_stays_in_place(searching, record):
    window, _calls = searching
    waiting = {"status": "saved", "date_applied": "", "ref": ""}
    window.open_posts()
    criteria_page(window).destroy()
    panel = window.posts_panel
    panel.tabs["kept"].invoke()
    save_in_browser(record, **waiting, url="https://jobs.example/1", title="Lu",
                    company="A", description="Une ligne.\n" * 300)
    assert run_until(window, lambda: titles(panel) == ["Lu"])
    window.update()
    panel.text.yview_moveto(0.5)
    top = panel.text.index("@0,0")
    assert int(top.split(".")[0]) > 100
    save_in_browser(record, **waiting, url="https://jobs.example/2", title="Neuf", company="B")
    assert run_until(window, lambda: len(titles(panel)) == 2)
    assert panel.chosen().version.title == "Lu"
    # Tk selects the line again in an event of its own, which writes the text anew.
    run_until(window, lambda: False, seconds=0.3)
    assert panel.text.index("@0,0") == top


def test_an_application_recorded_in_the_browser_reaches_the_table(window, record, monkeypatch):
    """Without a window in the way if Excel holds the file, and not under an open editor."""
    run_until(window, lambda: window.tree.get_children() and window.has_data()
              and not window._busy)
    shown = []
    monkeypatch.setattr(gui.messagebox, "showwarning", lambda *a, **k: shown.append(a))
    real, calls = gui.sync.sync_store, []

    def held(*args, **kwargs):
        calls.append(args)
        if len(calls) == 1:
            raise PermissionError
        return real(*args, **kwargs)
    monkeypatch.setattr(gui.sync, "sync_store", held)
    choose_first(window)
    window.edit_selected()
    editor, = (w for w in window._editors.values() if w.winfo_exists())
    save_in_browser(record, url="https://jobs.example/9", title="Archiviste", company="Muster AG",
                    ref="")
    assert run_until(window, lambda: window._sync_due)
    run_until(window, lambda: False, seconds=0.6)
    assert not calls
    editor.destroy()
    assert run_until(window, lambda: len(calls) == 1 and not window._busy)
    assert len(window.tree.get_children()) == 1 and not shown
    window._focused = False  # Excel was closed
    window.focus_force()
    assert run_until(window, lambda: len(window.tree.get_children()) == 2)
    run_until(window, lambda: False, seconds=1)
    assert len(calls) == 2  # a synchronisation does not cause another one


def test_an_application_goes_back_among_the_kept_posts(searching):
    window, _calls = searching
    window.auto_sync.set(False)  # the posts kept are in the storage all the same
    choose_first(window)
    window.box.dismissed[window.selected()[0].key()] = "2026-12-01"
    window.keep_btn.invoke()
    assert run_until(window, lambda: window.box.saved and not window._busy)
    assert not window.tree.get_children()
    window.posts_panel.tabs["kept"].invoke()
    assert titles(window.posts_panel) == ["Graphic Designer (80 – 100 %)"]
    assert stored()["status"] == "saved"
    # The next step, which the next start still knows.
    window.posts_panel.buttons["prepare"].invoke()
    assert titles(window.posts_panel) == []
    window.posts_panel.tabs["preparing"].invoke()
    assert titles(window.posts_panel) == ["Graphic Designer (80 – 100 %)"]
    assert window.posts_panel.writing.winfo_manager()
    assert len(at_next_start().box.preparing) == 1
    window.posts_panel.applied()
    editor = [w for w in window._editors.values() if w.winfo_exists()][-1]
    editor.save()
    assert closed(window, editor)
    assert titles(window.posts_panel) == []
    assert len(window.apps) == 2  # with the example: the same row was completed


def test_texts_go_with_the_application(window, tmp_path, monkeypatch):
    """A letter is read, corrected, printed if wanted, and still there at the next start."""
    a = choose_first(window)
    letter = tmp_path / "lettre.tex"
    letter.write_text(r"\opening{Madame,}Mon texte.\closing{Salutations}", encoding="utf-8")
    monkeypatch.setattr(dossierwindow.filedialog, "askopenfilename", lambda **_k: str(letter))
    window.texts_btn.invoke()
    shown, = window._text_windows()
    window.open_texts()
    assert window._text_windows() == [shown]  # not a second one
    shown.add_file()
    assert shown.text.get("1.0", "end-1c") == "Madame,\n\nMon texte.\n\nSalutations"
    assert window.texts_btn.cget("text") == "Textes du dossier (1)…"
    shown.add_text()
    shown.text.insert("end", "Un message.")
    shown.kind.set("E-mail")
    shown.tree.selection_set(next(u for u, d in shown._rows.items() if d.source))
    window.update()
    shown.text.insert("end", " distinguées")
    shown.close()
    texts = window.dossier.of(window.references(a))
    assert [(d.kind, d.origin) for d in texts] == [("letter", "user"), ("email", "user")]
    window.keeper.flush()
    assert userdata.Keeper(print).load().dossier.documents == window.dossier.documents

    given = []
    monkeypatch.setattr(gui.documents, "generate", lambda _d, apps, *_: given.append(apps) or [])
    window.name.set("Exemple Marie")
    window.refresh_documents("list:fr")
    for wanted in (False, True):
        window.annex_texts.set(wanted)
        window.generate()
        assert run_until(window, lambda: given and not window._busy)
        app, = [b for b in given.pop() if b.key() == a.key()]
        assert [d.text for d in app.documents] == (
            ["Madame,\n\nMon texte.\n\nSalutations distinguées", "Un message."] if wanted else [])


def test_texts_of_an_ai_are_picked_up(searching):
    """It writes them into the folder that it was given; the window reads them by itself."""
    window, _calls = searching
    window.search_changed(posts.Search(words=["RFID"]))
    panel = window.posts_panel
    assert run_until(window, lambda: titles(panel) and not window.searching)
    panel.buttons["prepare"].invoke()
    panel.tabs["preparing"].invoke()
    found = panel.chosen()
    folder, _files = coverletters.export([found], None, {}, "fr")
    entry = json.loads((folder / "kept_posts.json").read_text(encoding="utf-8"))["posts"][0]
    (folder / dossier.ANSWER).write_text(json.dumps({"format": dossier.ANSWER_FORMAT, "texts": [
        {"id": entry["id"], "text": "Madame,\n\nTexte."}, {"id": "url:unknown", "text": "x"}]}),
        encoding="utf-8")
    window.read_ai_texts()
    assert panel.texts_btn.cget("text") == "Textes (1)…"
    panel.texts()
    shown, = window._text_windows()
    assert shown.text.get("1.0", "end-1c") == "Madame,\n\nTexte."
    shown.close()
    # The application made from the post has them too.
    assert window.dossier.of(window.references(posts.as_application(found.post, found.version)))


# ── Sites of the user ─────────────────────────────────────────────────

def test_sites_are_added_changed_and_removed(searching, monkeypatch):
    window, calls = searching
    window.search_changed(posts.Search(words=["RFID"]))
    assert run_until(window, lambda: calls and not window.searching)

    def probe(url):
        if "exemple" not in url:
            raise sources.SourceError("aucune annonce")
        return webpage.Found(url, "page", "Exemple, offres", ["Libraire 80%", "Relieuse"])
    monkeypatch.setattr(webpage, "probe", probe)

    def page():
        window.menus["Annonces"].invoke("Sites et flux RSS…")
        dialog = next(w for w in window.winfo_children() if isinstance(w, settings.SettingsWindow))
        return dialog, dialog.page
    dialog, sites = page()
    sites.tree.selection_set("jobs.sbb.ch")
    window.update()
    assert sites.edit_btn.instate(["disabled"])  # proposed: only ticked or not

    sites.add()
    site = sites.dialog
    for typed, message in (("", "complète"), ("autre.ch/jobs", "aucune annonce")):
        site.url.set(typed)
        site.save()
        assert run_until(window, lambda m=message: m in site.message.cget("text"))
    assert site.winfo_exists() and not sites.sites
    dialog.save()  # not while something is being added
    assert dialog.winfo_exists() and "Terminez" in dialog.message.cget("text")
    site.url.set("www.exemple.ch/jobs")
    site.test()
    assert run_until(window, lambda: "Libraire 80%" in site.message.cget("text"))
    site.save()
    assert run_until(window, lambda: not site.winfo_exists())
    url = "https://www.exemple.ch/jobs"
    assert sites.tree.item(url, "values")[:2] == ("✓", "Exemple, offres")
    sites.add()
    sites.dialog.url.set(url)
    sites.dialog.save()
    assert run_until(window, lambda: "déjà" in sites.dialog.message.cget("text"))
    sites.dialog.destroy()
    dialog.save()
    assert run_until(window, lambda: len(calls) == 2 and not window.searching)
    assert calls[1].sites == [{"url": url, "kind": "page", "name": "Exemple, offres"}]

    window.box.posts["x"] = posts.Post("x", url, {"": posts.Version("RFID")})
    dialog, sites = page()
    sites.tree.selection_set(url)

    def offline(_url):
        raise sources.SourceError("offline")
    monkeypatch.setattr(webpage, "probe", offline)
    sites.edit()  # a new name does not need the site
    sites.dialog.name.set("Exemple SA")
    sites.dialog.save()
    assert run_until(window, lambda: not sites.dialog.winfo_exists())
    assert sites.sites[0]["name"] == "Exemple SA"
    sites.remove()
    dialog.save()
    assert closed(window, dialog)
    window.keeper.flush()
    saved = at_next_start().search
    assert saved.sites == [] and saved.words == ["RFID"]
    # Its posts go with it, and nothing has to be read again.
    assert "x" not in window.box.posts and len(calls) == 2


def test_sites_of_a_field_are_ticked_and_unticked(searching):
    window, calls = searching
    window.search_changed(posts.Search(words=["RFID"]))
    assert run_until(window, lambda: calls and not window.searching)

    def toggle():
        window.menus["Annonces"].invoke("Sites et flux RSS…")
        dialog = next(w for w in window.winfo_children() if isinstance(w, settings.SettingsWindow))
        dialog.page.tree.selection_set("unibe.ch")
        dialog.page.toggle()
        shown = dialog.page.tree.set("unibe.ch", "on")
        dialog.save()
        assert closed(window, dialog)
        return shown
    assert toggle() == "✓"
    assert run_until(window, lambda: len(calls) == 2 and not window.searching)
    assert calls[1].on == ["unibe.ch"] and calls[1].off == []
    window.box.posts["x"] = posts.Post("x", "unibe.ch", {"": posts.Version("RFID")})
    assert toggle() == ""
    assert window.search.on == [] and "x" not in window.box.posts and len(calls) == 2


# ── Profile ───────────────────────────────────────────────────────────

PROFILE = """{"format": "jobmarmot-profile", "roles": [{"name": "Juriste", "weight": 3,
    "terms": ["juriste*"]}], "skills": [{"name": "RFID", "terms": ["RFID"]}]}"""


def test_profile_sorts_the_posts_and_an_ai_judges_them(searching, monkeypatch):
    window, _calls = searching
    monkeypatch.setattr(gui, "open_path", lambda _p: None)
    dialog = search_for(window, "RFID")
    assert "fit" not in dialog.tree["displaycolumns"]
    window.open_settings(profilepage.ProfilePage)
    page = next(w for w in window.winfo_children() if isinstance(w, settings.SettingsWindow)
                and isinstance(w.page, profilepage.ProfilePage)).page
    page.copy_instructions()
    assert page.clipboard_get() == profiles.instructions("cv_to_profile")
    page._paste(page.use_profile)  # the instructions are not a profile
    assert window.profile is None and page.message.cget("text")
    page._use(page.use_profile, PROFILE)
    assert "fit" in dialog.tree["displaycolumns"] and "ai" not in dialog.tree["displaycolumns"]
    assert titles(dialog)[0] != "Juriste"
    first = dialog.tree.get_children()
    assert "stripe" not in dialog.tree.item(first[0], "tags")
    assert "stripe" in dialog.tree.item(first[1], "tags")
    page.by_profile.set(True)
    window.show_by_profile(True)  # the box was ticked
    first = dialog.tree.get_children()[0]
    assert dialog.tree.set(first, "title") == "Juriste"
    assert int(dialog.tree.set(first, "fit")) >= profiles.GOOD
    window.keeper.flush()
    assert at_next_start().search.by_profile

    page.prepare()
    jobs = json.loads((profiles.ai_folder() / "jobs.json").read_text(encoding="utf-8"))["jobs"]
    assert jobs[0]["key"] == "jobs.admin.ch:1" and len(jobs) == 3
    page._use(page.use_answer, '{"format": "jobmarmot-matches", "matches": [{"key": "?", "score": 1}]}')
    assert not window.notes  # nothing that JobMarmot knows
    window.tabs.select(0)
    window.update()
    (profiles.ai_folder() / "matches.json").write_text(json.dumps({
        "format": "jobmarmot-matches", "matches": [{
            "key": "jobs.admin.ch:2", "score": 95, "reasons": ["Une bonne raison"]}]}),
        encoding="utf-8")
    window.tabs.select(dialog)  # the answer an AI has left is read
    window.update()
    assert titles(dialog)[0] == "Documentaliste"
    dialog.tree.selection_set(dialog.tree.get_children()[0])
    window.update()
    assert "Une bonne raison" in dialog.text.get("1.0", "end")
    assert len(window.posts_for_ai()) == 2
    window.profile_changed(None)
    assert not window.notes and "ai" not in dialog.tree["displaycolumns"]
    assert "Juriste" not in titles(dialog)


def test_the_chat_of_an_ai_is_opened(searching, monkeypatch):
    """JobMarmot leaves the text for the extension, and opens the page."""
    window, _calls = searching
    opened = []
    monkeypatch.setattr(gui.webbrowser, "open", opened.append)
    search_for(window, "RFID")
    window.open_settings(profilepage.ProfilePage)
    page = next(w for w in window.winfo_children() if isinstance(w, settings.SettingsWindow)
                and isinstance(w.page, profilepage.ProfilePage)).page
    assert page.bot_box.get() == "Euria" and page.remove_btn.instate(["disabled"])

    page.open_for_profile()
    left = chatbots.waiting()
    assert opened == [left["url"]] == ["https://euria.infomaniak.com/"]
    assert left["text"] == page.clipboard_get() == profiles.instructions("cv_to_profile")
    assert not left["folder"]  # the user knows where the CV is

    page.address.set("pas une adresse")
    page.add_bot()
    assert page.message.cget("text") and page.bot_box.get() == "Euria"
    page.address.set("ai.example.org/new")
    page.add_bot()
    page._use(page.use_profile, PROFILE)
    page.open_for_posts()
    assert opened[1:] == ["https://ai.example.org/new"]
    left = chatbots.waiting()
    assert left["folder"] == str(profiles.ai_folder()) and left["files"] == list(profiles.AI_FILES)
    window.keeper.flush()
    assert at_next_start().settings["chatbots"] == ["https://ai.example.org/new"]
    page.remove_bot()
    window.keeper.flush()
    assert page.bot_box.get() == "Euria" and not at_next_start().settings["chatbots"]
    page.bot_box.current(1)
    page.choose_bot()
    assert "Claude" in page.open_btns[0].cget("text")


def test_claude_desktop_gets_the_text_and_the_folder(searching, monkeypatch):
    """Its answer is read from the folder. A project, or a missing application, gets less help."""
    window, _calls = searching
    links, shown, there = [], [], [True]
    monkeypatch.setattr(chatbots, "open_app", lambda link: links.append(link) or there[0])
    monkeypatch.setattr(gui, "open_path", shown.append)
    search_for(window, "RFID")
    window.open_settings(profilepage.ProfilePage)
    page = next(w for w in window.winfo_children() if isinstance(w, settings.SettingsWindow)).page
    page.bot_box.current([b.name for b in page.bots].index("Claude Desktop"))
    page.choose_bot()
    page.open_for_profile()
    page._use(page.use_profile, PROFILE)
    page.open_for_posts()
    asked = [parse_qs(urlsplit(link).query) for link in links]
    assert "profile.json" in asked[0]["q"][0] and "matches.json" in asked[1]["q"][0]
    folder = Path(asked[1]["folder"][0])
    assert folder == profiles.ai_folder(desktop=True) and (folder / "DATABASE.md").is_file()
    assert all(len(link) < 2000 for link in links) and not shown and not chatbots.waiting()
    key = json.loads((folder / "jobs.json").read_text(encoding="utf-8"))["jobs"][0]["key"]
    (folder / "matches.json").write_text(json.dumps({"format": "jobmarmot-matches", "matches": [
        {"key": key, "score": 70}]}), encoding="utf-8")
    window.read_ai_answer()
    assert window.notes[key].score == 70

    window.notes.clear()
    there[0] = False
    page.open_for_posts()
    assert shown == [folder] and str(folder) in page.message.cget("text")
    there[0] = True
    page.address.set("https://claude.ai/project/01234567-89ab-cdef-0123-456789abcdef")
    page.add_bot()
    page.open_for_posts()
    assert links[-1] == "claude://claude.ai/project/01234567-89ab-cdef-0123-456789abcdef"
    assert shown == [folder, folder] and "JSON" in page.clipboard_get()


def test_what_an_ai_wrote_into_the_database_is_shown(searching):
    """It only knows the key of the post; the text then follows the post into the application."""
    window, _calls = searching
    search_for(window, "RFID")
    found = window.matches()[0]
    window.keeper.flush()
    with open_store() as store:
        store.put(NOTES, [{"uid": found.post.key, "post_key": found.post.key, "score": "64"}])
        store.put(DOCUMENTS, [{"uid": "1", "application_uid": found.post.key, "kind": "letter",
                               "text": "Bonjour", "origin": "ai", "saved": "2027-01-01"}])
    window._look_due = True
    assert run_until(window, lambda: window.notes and window.dossier.documents)
    assert window.notes[found.post.key].score == 64
    application = posts.as_application(found.post, found.version)
    assert [d.text for d in window.dossier.of(dossier.references(application))] == ["Bonjour"]


def test_letters_are_asked_for_the_posts_kept(searching, monkeypatch):
    window, _calls = searching
    opened = []
    monkeypatch.setattr(gui.webbrowser, "open", opened.append)
    monkeypatch.setattr(gui, "open_path", opened.append)
    dialog = search_for(window, "RFID, Archiv*")

    def page():
        for old in window.winfo_children():
            if isinstance(old, settings.SettingsWindow):
                old.destroy()
        window.menus["Annonces"].invoke("Lettres pour les annonces gardées…")
        return next(w for w in window.winfo_children()
                    if isinstance(w, settings.SettingsWindow)).page
    empty = page()
    assert empty.open_btn.instate(["disabled"]) and "Garder" in empty.message.cget("text")
    assert not dialog.writing.winfo_manager()
    dialog.buttons["keep"].invoke()
    dialog.buttons["keep"].invoke()
    dialog.tabs["kept"].invoke()
    assert dialog.writing.winfo_manager()

    letters = page()
    assert len(letters.tree.get_children()) == 2
    letters.toggle_all()
    assert letters.open_btn.instate(["disabled"])
    letters.toggle_all()
    letters.toggle(letters.tree.get_children()[0])
    letters.open_chat()
    left = chatbots.waiting()
    assert opened == ["https://euria.infomaniak.com/"] and left["letter"]
    assert left["files"] == ["INSTRUCTIONS.md", "kept_posts.json"]  # there is no profile
    data = json.loads((Path(left["folder"]) / "kept_posts.json").read_text(encoding="utf-8"))
    assert [p["title"] for p in data["posts"]] == [
        letters.tree.item(letters.tree.get_children()[1], "values")[1]]
    letters.show_files()
    assert opened[1:] == [Path(left["folder"])]


# ── Colours, and what is not saved ────────────────────────────────────

@pytest.mark.parametrize("choice", ["light", "dark"])
def test_palette_is_chosen_and_kept(window, choice):
    window.theme.set(choice)
    window._theme_chosen()
    for name in theme.PALETTES.values():
        window.menus["Couleurs"].invoke(name)
        look = palettes.look(window.palette.get(), choice == "dark")
        assert window.log.cget("background") == look["bg"]  # at once, also for Tk's own widgets
        assert str(window.posts_panel.text.cget("background")) == look["field"]
        window.update()
        assert window.log.cget("background") == look["bg"]  # Sun Valley has not undone it
    assert config.load_config()["palette"] == window.palette.get() != palettes.DEFAULT


def test_palette_changes_while_the_star_turns(window):
    """Tk stops recolouring at the first widget whose picture is gone."""
    window.star.turn(True)
    for name in theme.PALETTES.values():
        window.menus["Couleurs"].invoke(name)
        look = palettes.look(window.palette.get(), theme.is_dark(window))
        assert window.log.cget("background") == look["bg"]
    window.star.turn(False)


def test_theme_follows_the_system(window, monkeypatch):
    night = [False]
    monkeypatch.setattr(theme, "_system_is_dark", lambda: night[0])
    window.theme.set("system")
    window.menus["Couleurs"].invoke("Astro")
    assert window.log.cget("background") == palettes.look("astro", False)["bg"]
    night[0] = True
    window._follow_system()
    assert window.log.cget("background") == palettes.look("astro", True)["bg"]


def test_menus_are_readable_without_the_event_of_tk(window):
    """On Windows, Tk does not tell the menus that the theme has changed."""
    window.unbind_class("Menu", "<<ThemeChanged>>")
    for choice in ("dark", "light", "dark"):
        window.theme.set(choice)
        window._theme_chosen()
        look = palettes.look(window.palette.get(), choice == "dark")
        for menu in (*window.menus.values(), window.row_menu, window.forms_menu):
            assert (str(menu.cget("background")), str(menu.cget("foreground"))) \
                == (look["field"], look["fg"])


def test_contour_tells_what_is_not_saved(window):
    run_until(window, lambda: window.has_data() and not window.unsaved())
    choose_first(window)
    window.edit_selected()
    editor = next(w for w in window.winfo_children() if isinstance(w, gui.EditWindow))
    assert not editor.contour.state
    editor.vars["title"].set("Autre")
    assert run_until(window, lambda: editor.contour.state == window.contour.state == "bad")
    assert "Pas encore" in window.state_lbl.cget("text")
    assert str(window.cget("highlightbackground")) == theme.colour(window, "bad")
    editor.save()
    assert run_until(window, lambda: not editor.winfo_exists() and window.contour.state == "good")
    assert "Tout est" in window.state_lbl.cget("text")


def test_contour_of_the_settings(window):
    dialog = open_page(window, settings.PersonPage)
    run_until(window, lambda: dialog._initial is not None)
    window.update()
    assert not dialog.changed()
    entry = next(w for w in dialog.page.body.winfo_children() if w.winfo_class() == "TEntry")
    entry.insert("end", "x")
    assert run_until(window, lambda: dialog.contour.state == "bad")
    dialog.destroy()


def test_closing_waits_for_the_end(window, monkeypatch):
    run_until(window, lambda: window.has_data() and not window._busy)
    events, asked, left = threading.Event(), [], []
    monkeypatch.setattr(window, "destroy", lambda: left.append(1))
    monkeypatch.setattr(gui.messagebox, "askyesno", lambda *a, **_k: asked.append(a) or False)
    window._run("Essai", events.wait)
    assert run_until(window, lambda: window.star.turning)
    window.close()
    run_until(window, lambda: False, 0.4)
    assert not left and not asked
    window.close()  # asked again: the user may leave at once, but stays
    assert asked and not left
    events.set()
    assert run_until(window, lambda: left)
    monkeypatch.undo()


def test_sections_of_a_description_are_coloured(window):
    run_until(window, lambda: window.tree.get_children() and not window._busy)
    choose_first(window)
    window.edit_selected()
    editor = next(w for w in window.winfo_children() if isinstance(w, gui.EditWindow))
    text = editor.texts["description"]
    text.delete("1.0", "end")
    text.insert("1.0", "Vos tâches\n• Mesurer\n\nVotre profil\n• Latin")
    assert run_until(window, lambda: text.tag_ranges("body-profile"))
    assert [str(i) for i in text.tag_ranges("head-tasks")] == ["1.0", "2.0"]
    assert text.get(*text.tag_ranges("head-profile")) == "Votre profil\n"
    assert not text.edit_modified()
    editor.destroy()


def test_choices_for_the_job_room_are_kept(window):
    choose_first(window)
    dialog = open_page(window, settings.JobRoomPage)
    page = dialog.page
    assert page.box.instate(["disabled"])  # the highest rate, for a start
    page.workload.set("preferred")
    page._show_percent()
    page.percent.set("abc")
    dialog.save()
    assert "10" in dialog.message.cget("text")
    page.percent.set("60")
    page.contact.set(True)
    page.lookup.set("both")
    dialog.save()
    assert closed(window, dialog)
    window.keeper.flush()
    assert jobroom.prepared()["options"] == {
        "workload": "preferred", "percent": 60, "contact": "Pas de personne de contact indiquée"}
    assert window.jobroom_options()["lookup"] == "both"  # for the application alone


def test_review_lists_what_the_job_room_would_ask_for(window):
    app = choose_first(window)
    window.save_edits([(app, {"mode": "lettre", "address": "", "street": "", "house_number": "",
                              "po_box": "", "postcode": "", "town": "", "country": ""})])
    assert run_until(window, lambda: not window.apps[-1].town and not window._busy)
    window.open_review()
    review = window._review
    [row] = review.tree.get_children()
    assert "NPA" in review.tree.set(row, "required")
    review.tree.selection_set(row)
    review.edit()
    window.update()
    editor = window._editors[window.apps[-1].row]
    for key, value in {"street": "Marktgasse", "house_number": "1", "postcode": "3011",
                       "town": "Bern", "country": "Atlantis"}.items():
        editor.vars[key].set(value)
    editor.save()
    assert "Atlantis" in editor.message.cget("text")
    editor.vars["country"].set("Suisse")
    editor.save()
    # The window follows the change, and the line of the forms is made from the fields.
    assert run_until(window, lambda: not any(
        "NPA" in review.tree.set(r, "required") for r in review.tree.get_children()))
    assert window.apps[-1].address == "Marktgasse 1, 3011 Bern"
    assert run_until(window, lambda: stored()["postcode"] == "3011")


# ── Cover letters written in JobMarmot ───────────────────────────────

def letter_window(window):
    return next(w for w in window.winfo_children() if isinstance(w, letterwindow.LetterWindow))


@pytest.fixture
def writer(window, tmp_path):
    """The window, with a letter of an earlier application and one post kept."""
    run_until(window, lambda: window.has_data() and not window._busy and len(window.apps) == 2)
    window.remember(letters=letterfiles.options({
        "sender": {"name": "Lina Muster", "town": "1700 Fribourg"}, "formats": ["word"]}))
    former = next(a for a in window.apps if a.title.startswith("Graphic"))
    window.dossier.put(dossier.new_document(former.key(), "letter", (
        "Madame,\n\nLe poste de Graphic Designer chez Exemple SA m'intéresse.\n\nMeilleures salutations")),
        window.references(former))
    post = posts.Post("x:1", "s", {"de": posts.Version(
        "Archivarin", "Muster AG", "3003 Bern", "https://example.org/9", "", "Wir suchen eine Person")},
        ref="A-7", contact="Frau Anna Beispiel", low=80, high=80)
    window.box.keep(post)
    window.letters_dir.set(str(tmp_path / "letters"))
    window.tabs.select(window.posts_panel)
    window.posts_panel.tabs["kept"].invoke()
    window.posts_panel.letter_btn.invoke()
    return letter_window(window)


def test_letter_starts_from_the_post_and_an_earlier_text(window, writer):
    assert writer.subject.get() == "Bewerbung als Archivarin (80%)"  # the language of the post
    assert writer.salutation.get() == "Sehr geehrte Frau Beispiel"
    assert window.box.preparing  # the application is now in preparation
    writer.choose_former()
    dialog = next(w for w in writer.winfo_children() if isinstance(w, letterwindow.FormerLetters))
    assert [dialog.tree.item(r, "values")[1] for r in dialog.tree.get_children()] == ["Exemple SA"]
    dialog.use()
    assert writer._body().startswith("Le poste de Graphic Designer")  # without the salutation
    coloured = [writer.text.get(*pair) for pair in zip(*[iter(map(str, writer.text.tag_ranges("found")))] * 2)]
    assert coloured == ["Graphic Designer", "Exemple SA"]


def test_letter_follows_its_ticks_and_the_user(writer):
    writer.ticks["rate"].set(False)
    assert writer.subject.get() == "Bewerbung als Archivarin"
    writer.language.set("English")
    assert writer.salutation.get() == "Dear Ms Beispiel,"
    writer.salutation.set("Dear Anna,")
    writer.language.set("Français")
    assert writer.salutation.get() == "Dear Anna,"  # what was typed stays
    assert writer.subject.get().startswith("Postulation au poste d’")


def test_letter_is_created_and_kept(window, writer, tmp_path, monkeypatch):
    monkeypatch.setattr(letterwindow.messagebox, "askyesno", lambda *_a, **_k: asked.append(1) or False)
    asked = []
    writer.create()
    assert "texte" in writer.message.cget("text")  # there is none yet
    writer.text.insert("1.0", "Chez {{company}}.\n\nFreundliche Grüsse")
    writer.ticks["ref"].set(False)
    writer.create()
    assert run_until(window, lambda: not writer._working)
    file = next((tmp_path / "letters").glob("*.docx"))
    assert file.stem.endswith("_Muster_AG_A-7")
    assert "Referenz" not in "".join(letters.docx_paragraphs(file))
    stored = window.dossier.of(writer.names)
    assert [(d.source, d.origin) for d in stored] == [(file.name, "file")]
    assert "Chez Muster AG." in stored[0].text
    # Again without a question, as the file is the one of JobMarmot.
    writer.create()
    assert run_until(window, lambda: not writer._working) and not asked
    writer.close()
    # Changed in Word since: the text comes from there, and the file is not lost.
    window.dossier.documents.clear()
    window.dossier.put(stored[0], writer.names)
    data = file.read_bytes()
    later = zipped(data, "Chez Muster AG", "Bei der Muster AG")
    file.write_bytes(later)
    os.utime(file, (time.time() + 60, time.time() + 60))
    window.posts_panel.letter_btn.invoke()
    again = letter_window(window)
    assert again._body().startswith("Bei der Muster AG") and not again.ticks["ref"].get()
    again.create()
    assert asked and file.read_bytes() == later
    again.close()
    # The name of the file goes into the application.
    given = []
    monkeypatch.setattr(window, "add_application", given.append)
    window.posts_panel.applied()
    assert given[0].letter == file.name


def zipped(data: bytes, old: str, new: str) -> bytes:
    """A Word file with another text."""
    return lettertemplates._rewrite(data, lambda _n, content: content.replace(old.encode(), new.encode()))


def test_defaults_of_the_letters(window, tmp_path, monkeypatch):
    run_until(window, lambda: window.has_data() and not window._busy)
    opened = []
    monkeypatch.setattr(window, "open_path", opened.append)
    dialog = open_page(window, letterwindow.LetterOptionsPage)
    page = dialog.page
    page.ticks["rate"].set(False)
    page.sender["email"].set("a@example.org")
    page.change("latex")  # a copy, since the one of JobMarmot stays
    assert opened[0].suffix == ".tex" and page.template["latex"].get() == "Mon modèle"
    bad = tmp_path / "bad.tex"
    bad.write_text("x")
    monkeypatch.setattr(letterwindow.filedialog, "askopenfilename", lambda **_k: str(bad))
    page.add("latex")
    assert "{{body}}" in page.message.cget("text")
    dialog.save()
    assert closed(window, dialog)
    saved = letterfiles.options(window.cfg["letters"])
    assert "rate" not in saved["parts"] and saved["latex"] == "Mon modèle"
    window.keeper.flush()
    with open_store() as store:
        assert any("a@example.org" in row["content"] for row in store.rows(SETTINGS))
