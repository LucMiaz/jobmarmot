"""
Take the pictures of the application for the guide, in one language, with invented data.

    xvfb-run -a -s "-screen 0 2700x2200x24 -dpi 192" python docs/pictures/shoot_app.py fr <folder>

Writes one PNG for each window, and ``targets.json`` with the place of the widgets to which
``annotate.cjs`` draws an arrow. Needs ImageMagick. See docs/source/development.md.
"""

import dataclasses
import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk

LANGUAGE, OUT = sys.argv[1], Path(sys.argv[2])
HOME = Path(tempfile.mkdtemp())
os.environ["JOBMARMOT_HOME"] = str(HOME / "settings")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from jobmarmot import (browsers, config, firefox, gui, i18n, letterwindow, posts, settings, sources, theme,  # noqa: E402
                       update, workbook)
from jobmarmot.i18n import tr  # noqa: E402
from jobmarmot.models import Application, change_status  # noqa: E402

#: Invented texts: words to find, employers, titles, and a job description.
DEMO = {
    "fr": (["Bibliothécaire", "Archiviste"], "BE, JU, Lyon",
           ["Bibliothèque Exemple", "Archives Modèle", "Musée Exemple", "Commune de Modèle"],
           ["Bibliothécaire", "Archiviste", "Responsable des collections", "Collaborateur administratif"],
           "Vos tâches\n• Conseiller le public\n• Classer et décrire les fonds\n\nVotre profil\n"
           "• Formation en information documentaire\n• Bonnes connaissances de l'allemand\n\n"
           "Nous vous offrons\n• Un poste à 80 % à Berne\n• Une formation continue\n\nContact\n"
           "Madame Exemple répond à vos questions."),
    "de": (["Bibliothekar", "Archivar"], "BE, ZH, Freiburg im Breisgau",
           ["Bibliothek Muster", "Archiv Beispiel", "Museum Muster", "Gemeinde Beispiel"],
           ["Bibliothekar", "Archivar", "Leitung Sammlungen", "Sachbearbeitung Administration"],
           "Ihre Aufgaben\n• Beratung des Publikums\n• Bestände ordnen und beschreiben\n\nIhr Profil\n"
           "• Ausbildung in Information und Dokumentation\n• Gute Französischkenntnisse\n\n"
           "Wir bieten\n• Eine Stelle zu 80 % in Bern\n• Weiterbildung\n\nKontakt\n"
           "Frau Muster beantwortet Ihre Fragen."),
    "it": (["Bibliotecario", "Archivista"], "TI, GR, Milano",
           ["Biblioteca Esempio", "Archivio Modello", "Museo Esempio", "Comune di Modello"],
           ["Bibliotecario", "Archivista", "Responsabile delle collezioni", "Collaboratore amministrativo"],
           "I suoi compiti\n• Consigliare il pubblico\n• Ordinare e descrivere i fondi\n\nIl suo profilo\n"
           "• Formazione in documentazione\n• Buone conoscenze del tedesco\n\n"
           "Offriamo\n• Un posto all'80 % a Bellinzona\n• Formazione continua\n\nContatto\n"
           "La signora Esempio risponde alle domande."),
    "en": (["Librarian", "Archivist"], "BE, GE, Sweden",
           ["Example Library", "Sample Archives", "Example Museum", "Town of Sample"],
           ["Librarian", "Archivist", "Head of collections", "Administrative assistant"],
           "Your tasks\n• Advise the public\n• Sort and describe the records\n\nYour profile\n"
           "• Degree in information studies\n• Good knowledge of German\n\n"
           "We offer\n• A position of 80 % in Bern\n• Further training\n\nContact\n"
           "Ms Example answers your questions."),
}
#: Beginning of an invented letter.
LETTER = {
    "fr": "Ce poste m'intéresse, car il correspond à ma formation et à mon expérience.\n\nMeilleures salutations",
    "de": "Diese Stelle interessiert mich, weil sie zu meiner Ausbildung und Erfahrung passt.\n\n"
          "Freundliche Grüsse",
    "it": "Questo posto mi interessa, perché corrisponde alla mia formazione e alla mia esperienza.\n\n"
          "Cordiali saluti",
    "en": "This position interests me because it matches my training and experience.\n\nBest regards,",
}
WORDS, PLACES, EMPLOYERS, TITLES, TEXT = DEMO[LANGUAGE]
NAME = "Anna Exemple"
FOLDER = r"C:\Users\Anna\Documents\JobMarmot"

#: Height of the pages of the assistant that need more or less than the others.
HEIGHTS = {"language": 640, "files": 640, "person": 640, "browser": 640, "sites": 1240, "jobroom": 1040}

targets: dict[str, dict] = {}


def no_update():
    """No question to GitHub."""
    raise update.UpdateError("")


def prepare() -> Path:
    """Write a workbook with invented applications, and cut the links to the outside."""
    update.latest = no_update
    browsers.link_at_start = lambda: None
    browsers.is_registered = settings.browsers.is_registered = lambda: True
    config.password_store = lambda: ("Gestionnaire d'identification de Windows", True)
    # The line around a window changes while the pictures are taken.
    theme.Contour.show = lambda *_args, **_options: False
    signed = HOME / "jobmarmot.xpi"
    signed.touch()
    firefox.EXTENSION_FILE = signed
    book = HOME / "Recherches_emploi.xlsx"
    workbook.create_workbook(book)
    for i, status in enumerate(("applied", "interview", "rejected", "hired")):
        row = Application(date=dt.date(2026, 12, 3 + 5 * i), company=EMPLOYERS[i], title=TITLES[i],
                          activity="temps partiel 80%", result="en suspens", description=TEXT,
                          mode="électronique", assigned="non")
        if status != "applied":
            row = dataclasses.replace(row, **change_status(row, status))
        workbook.add_application(book, row)
    config.save_config({"xlsx": str(book), "language": LANGUAGE, "assistant": "done",
                        "check_updates": False, "daily_search": False, "theme": "light"})
    sites = ("jobs.admin.ch", "publicjobs.ch", "myscience.ch")
    found = [posts.Post(f"x:{i}", sites[i], {LANGUAGE: posts.Version(
        TITLES[i % 2] + (" 80 %" if i else ""), EMPLOYERS[i], "Bern", "https://example.org", TEXT, TEXT)},
        published=f"2026-12-{20 + i}", closes="2027-01-20", cantons=["BE"], low=80, high=80)
        for i in range(3)]
    sources.read_all = lambda *_a, **_k: {post.key: post for post in found}
    return book


def wait(app, ready=lambda: True, more: float = 0.4):
    """Let the application work until *ready*, and a little longer."""
    end = time.time() + 15
    while time.time() < end and not ready():
        app.update()
        time.sleep(0.01)
    end = time.time() + more
    while time.time() < end:
        app.update()
        time.sleep(0.01)


def widgets(parent):
    """All widgets below another one."""
    for child in parent.winfo_children():
        yield child
        yield from widgets(child)


def by_text(window, text: str):
    """The first visible widget with this text."""
    for widget in widgets(window):
        try:
            if widget.winfo_viewable() and str(widget.cget("text")) == text:
                return widget
        except tk.TclError:
            continue
    raise LookupError(text)


def by_variable(window, variable):
    """The field that shows a variable."""
    return next(w for w in widgets(window) if w.winfo_viewable() and "textvariable" in w.keys()
                and str(w.cget("textvariable")) == str(variable))


def snap(window, name: str, /, **places):
    """Take a window, and note where the given widgets are in it."""
    window.lift()
    window.update()
    x, y, w, h = (window.winfo_rootx(), window.winfo_rooty(), window.winfo_width(), window.winfo_height())
    subprocess.run(["import", "-window", "root", "-crop", f"{w}x{h}+{x}+{y}", "+repage",
                    str(OUT / f"{name}.png")], check=True)
    targets[name] = {"title": window.title(), "at": {
        key: [v.winfo_rootx() - x, v.winfo_rooty() - y, v.winfo_width(), v.winfo_height()]
        for key, v in places.items()}}


def assistant(app):
    """Every page of the first start."""
    app.xlsx.set(FOLDER + r"\Recherches_emploi.xlsx")
    app.outdir.set(FOLDER + r"\PDF")
    app.letters_dir.set(FOLDER + r"\Lettres")
    app.name.set(NAME)
    app.avs.set("")
    app.canton.set({"fr": "JU", "de": "ZH", "it": "TI", "en": "BE"}[LANGUAGE])
    app.search = posts.Search(words=WORDS)
    kept = config.store_settings
    config.store_settings = settings.config.store_settings = lambda cfg=None: {
        **kept(cfg), "sqlite_path": r"C:\Users\Anna\AppData\Roaming\JobMarmot\postulations.sqlite3"}
    window = settings.Assistant(app, gui.ASSISTANT_PAGES)
    window.geometry("+0+0")
    for step, name in enumerate(("language", "files", "person", "storage", "search", "sites", "jobroom",
                                "browser")):
        window.step = step
        window.geometry(f"1440x{HEIGHTS.get(name, 880)}")
        window.show()
        wait(app)
        page, at = window.page, {"next": window.save_btn}
        if step < 7:
            at["later"] = by_text(window, tr("Plus tard"))
        if name == "language":
            at["language"] = by_text(page, i18n.LANGUAGES[LANGUAGE])
        elif name == "files":
            at.update({key: by_variable(page, var) for key, var in page.vars.items()})
        elif name == "person":
            at.update({key: by_variable(page, var) for key, var in page.vars.items()},
                      canton=by_variable(page, page.canton))
        elif name == "storage":
            at.update(database=by_text(page, tr("Dans une base de données")),
                      csv=by_text(page, tr("Dans des fichiers CSV")),
                      kind=by_variable(page, page.backend), file=by_variable(page, page.vars["sqlite_path"]),
                      test=page.test_btn)
        elif name == "search":
            page.places.set(PLACES)
            at.update(words=page.words, places=by_variable(page, page.places),
                      exclude=by_variable(page, page.exclude), load=by_variable(page, page.low))
        elif name == "sites":
            at.update(list=page.tree)
        elif name == "jobroom":
            at.update(workload=by_text(page, tr(page.WORKLOADS["max"])), percent=page.box,
                      contact=next(w for w in widgets(page) if w.winfo_class() == "TCheckbutton"),
                      lookup=by_text(page, tr(page.LOOKUPS["zefix"])))
        else:
            at.update(firefox=by_text(page, tr("Installer dans {browser}").format(browser="Firefox")),
                      linked=page.link_lbl, link=by_text(page, tr("Relier le navigateur")))
        wait(app, more=0.2)
        snap(window, f"assistant_{name}", **at)
        if name == "storage":  # with a server, for the readers who have one
            window.geometry("1440x1240")
            page.settings["user"] = "jobmarmot"
            page.backend.set(tr(config.BACKENDS["postgresql"]))
            page.show_fields(changed=True)
            wait(app, more=0.2)
            snap(window, "server", kind=by_variable(page, page.backend), host=by_variable(page, page.vars["host"]),
                 user=by_variable(page, page.vars["user"]), password=by_variable(page, page.password),
                 test=page.test_btn, copy=by_text(page, tr("Copier les données actuelles dans le nouveau stockage")))
    window.destroy()
    config.store_settings = settings.config.store_settings = kept


def menus(app):
    """The entries of every menu, side by side."""
    app.theme.set("system")
    app.check_updates.set(True)
    app.daily_search.set(True)
    names = {name: OUT / f"menu{i}.png" for i, name in enumerate(app.menus)}
    under = ("Langue", "Apparence", "Couleurs")
    for name, file in names.items():
        menu = app.menus[name]
        menu.tk.call(menu, "post", 100, 100)
        wait(app, more=0.25)
        w, h = menu.winfo_reqwidth(), menu.winfo_reqheight()
        subprocess.run(["import", "-window", "root", "-crop", f"{w}x{h}+100+100", "+repage", str(file)], check=True)
        menu.unpost()
        wait(app, more=0.1)
    targets["menus"] = [[(tr("Réglages") + " → " if name in under else "") + tr(name), file.name]
                        for name, file in names.items()]
    app.theme.set("light")
    app._theme_chosen()


def tidy(app):
    """Show the place of the file as on Windows, and empty the messages."""
    app.xlsx.set(FOLDER + r"\Recherches_emploi.xlsx")
    app.log.configure(state="normal")
    app.log.delete("1.0", "end")
    app.log.configure(state="disabled")


def main_window(app, book):
    """The two lists, the window of an application, and pages of the settings."""
    tidy(app)
    snap(app, "window", tabs=app.tabs, month=by_variable(app, app.month), create=by_text(app, tr("Générer le PDF")),
         add=by_text(app, tr("Ajouter…")), status=by_text(app, tr("Entretien")), table=app.tree,
         sign=by_text(app, tr("Signer")), jobroom=by_text(app, tr("Préparer Job-Room")))
    app.xlsx.set(str(book))
    app.tree.selection_set(app.tree.get_children()[0])
    app.edit_selected()
    window = next(w for w in app.winfo_children() if isinstance(w, gui.EditWindow))
    window.geometry("+0+0")
    wait(app)
    snap(window, "editor")
    window.destroy()
    app.search_changed(posts.Search(words=WORDS))
    wait(app, lambda: not app.searching)
    app.open_posts()
    panel = app.posts_panel
    panel.tree.selection_set(panel.tree.get_children()[0])
    wait(app)
    tidy(app)
    snap(app, "posts", list=panel.tree, text=panel.text, keep=by_text(panel, tr("Garder")),
         prepare=by_text(panel, tr("Préparer")),
         dismiss=by_text(panel, tr("Écarter")), applied=by_text(panel, tr("J'ai postulé…")))
    for name, page in (("person", settings.PersonPage), ("files", settings.FilesPage),
                       ("criteria", gui.SearchPage), ("sites", gui.SitesPage), ("profile", gui.ProfilePage),
                       ("letters", gui.LettersPage)):
        window = settings.SettingsWindow(app, page)
        window.geometry("+0+0")
        wait(app)
        snap(window, name)
        window.destroy()
    letter(app)
    app.xlsx.set(str(book))


def letter(app):
    """The window of a cover letter, for a post in preparation."""
    app.remember(letters={"sender": {"name": NAME, "street": "Bahnhofstrasse 4", "town": "1700 Fribourg",
                                     "email": "anna@example.org", "phone": "+41 26 000 00 00"}})
    post = posts.Post("x:9", "jobs.admin.ch", {LANGUAGE: posts.Version(
        TITLES[2], EMPLOYERS[2], "Marktgasse 1, 3011 Bern", "https://example.org/9", TEXT, TEXT)},
        ref="2027-15", low=80, high=80,
        contact={"fr": "Mme Claire Exemple", "de": "Frau Claire Muster", "it": "Sig.ra Chiara Esempio",
                 "en": "Ms Claire Sample"}[LANGUAGE])
    app.write_letter(post, posts.as_application(post, post.version(LANGUAGE)), post.key, LANGUAGE)
    window = next(w for w in app.winfo_children() if isinstance(w, letterwindow.LetterWindow))
    window.geometry("+0+0")
    window.text.delete("1.0", "end")
    window.text.insert("1.0", LETTER[LANGUAGE])
    wait(app)
    snap(window, "letter")
    window.destroy()


def main():
    """Take all pictures."""
    OUT.mkdir(parents=True, exist_ok=True)
    book = prepare()
    app = gui.App()
    app.geometry("2240x1240+0+0")
    app.name.set(NAME)
    wait(app, lambda: app.has_data() and not app._busy and app.tree.get_children())
    app.tabs.select(0)
    main_window(app, book)
    menus(app)
    assistant(app)
    (OUT / "targets.json").write_text(json.dumps(targets, ensure_ascii=False, indent=1), encoding="utf-8")
    app.destroy()


if __name__ == "__main__":
    main()
