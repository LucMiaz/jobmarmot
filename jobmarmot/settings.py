"""
What the user sets once: asked by an assistant at the first start, and changed later from
the menu of the settings.

Each subject is a :class:`Page`. :class:`Assistant` shows all of them one after the other,
:class:`SettingsWindow` shows a single one.
"""

from __future__ import annotations

import os
import threading
import tkinter as tk
import traceback
import webbrowser
from collections.abc import Sequence
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import browsers, cantons, chromium, config, firefox, i18n, theme
from .i18n import mark, tr
from .models import APP_NAME
from .storage import StoreError, open_store

PAD = {"padx": 8, "pady": 5}


class Page(ttk.Frame):
    """One subject of the settings.

    Parameters
    ----------
    parent : tkinter.Misc
        The window that shows the page.
    app : jobmarmot.gui.App
        The main window, which holds the values.
    """

    #: Title of the page, and a sentence below it.
    TITLE = ""
    HELP = ""
    #: Whether there is something to save; otherwise each button acts at once.
    SAVES = True

    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        ttk.Label(self, text=tr(self.HELP), wraplength=theme.px(self, 620),
                  justify="left").pack(anchor="w", padx=8, pady=(0, 8))
        self.body = ttk.Frame(self)
        self.body.pack(fill="both", expand=True)
        self.body.columnconfigure(1, weight=1)
        self.build()

    def build(self):
        """Create the widgets in ``self.body``."""

    def save(self, done, failed):
        """Save the page.

        Parameters
        ----------
        done : callable
            Called without argument once everything is saved.
        failed : callable
            Called with a text for the user otherwise.
        """
        done()

    def entry(self, row: int, label: str, var: tk.StringVar, **options) -> ttk.Entry:
        """Add a line with a label and an entry field."""
        ttk.Label(self.body, text=label).grid(row=row, column=0, sticky="w", **PAD)
        widget = ttk.Entry(self.body, textvariable=var, **options)
        widget.grid(row=row, column=1, sticky="ew", **PAD)
        return widget


class LanguagePage(Page):
    """Welcome, and the language of the application."""

    TITLE = mark("Bienvenue dans JobMarmot")
    HELP = mark("JobMarmot suit vos postulations et prépare le document à remettre chaque mois. "
                "Répondez à quelques questions pour commencer. Chaque réponse peut être changée "
                "plus tard dans le menu « Réglages ».")

    def build(self):
        ttk.Label(self.body, text=tr("Langue")).grid(row=0, column=0, sticky="nw", **PAD)
        for row, (code, name) in enumerate(i18n.LANGUAGES.items()):
            ttk.Radiobutton(self.body, text=name, value=code, variable=self.app.language,
                            command=self.app.language_chosen).grid(row=row, column=1, sticky="w",
                                                                    **PAD)


class FilesPage(Page):
    """The workbook and the two folders."""

    TITLE = mark("Fichiers et dossiers")
    HELP = mark("Vos postulations sont tenues dans un fichier Excel. S'il n'existe pas encore, "
                "JobMarmot le crée. Vous pouvez garder les emplacements proposés.")

    #: Values of the page: attribute of the main window → label.
    KEYS = {"xlsx": mark("Fichier Excel"), "outdir": mark("Dossier des PDF"),
            "letters_dir": mark("Lettres de motivation")}

    def build(self):
        self.vars = {key: tk.StringVar(value=getattr(self.app, key).get()) for key in self.KEYS}
        for row, (key, label) in enumerate(self.KEYS.items()):
            self.entry(row, tr(label), self.vars[key], width=46)
            pick = self.pick_xlsx if key == "xlsx" else (lambda k=key: self.pick_folder(k))
            ttk.Button(self.body, text=tr("Parcourir…"), command=pick).grid(
                row=row, column=2, **PAD
            )
        ttk.Label(self.body, justify="left", wraplength=theme.px(self, 440), text=tr(
            "JobMarmot peut lire vos lettres de motivation (.docx) pour compléter la personne de "
            "contact, l'adresse et la référence.")).grid(row=3, column=1, columnspan=2,
                                                         sticky="w", **PAD)

    def pick_xlsx(self):
        """Ask for the workbook; an existing one is not overwritten."""
        now = Path(self.vars["xlsx"].get())
        f = filedialog.asksaveasfilename(
            parent=self, title=tr("Fichier Excel"), defaultextension=".xlsx",
            initialfile=now.name, initialdir=now.parent, filetypes=[("Excel", "*.xlsx")],
            confirmoverwrite=False)
        if f:
            self.vars["xlsx"].set(f)

    def pick_folder(self, key: str):
        """Ask for one of the folders."""
        f = filedialog.askdirectory(parent=self, title=tr(self.KEYS[key]),
                                    initialdir=self.vars[key].get())
        if f:
            self.vars[key].set(f)

    def save(self, done, failed):
        values = {key: var.get().strip() for key, var in self.vars.items()}
        if not values["xlsx"].lower().endswith(".xlsx"):
            failed(tr("Le fichier Excel doit se terminer par « .xlsx »."))
        elif not values["outdir"] or not values["letters_dir"]:
            failed(tr("Choisissez aussi les deux dossiers."))
        else:
            self.app.save_values(values, done, lambda: failed(tr("Rien n'a été enregistré.")))


class PersonPage(Page):
    """Who fills the forms, and where."""

    TITLE = mark("Nom, No AVS et canton")
    HELP = mark("Ces données sont imprimées sur les formulaires. Elles restent sur votre "
                "ordinateur. Le nom et le No AVS sont gardés dans l'Excel, qui doit être fermé "
                "pour les changer.")

    def build(self):
        self.vars = {
            key: tk.StringVar(value=getattr(self.app, key).get()) for key in ("name", "avs")
        }
        self.entry(0, tr("Nom et prénoms"), self.vars["name"], width=46)
        self.entry(1, tr("No AVS"), self.vars["avs"], width=46)
        ttk.Label(self.body, text=tr("Canton")).grid(row=2, column=0, sticky="w", **PAD)
        self.canton = tk.StringVar(value=cantons.label(self.app.canton.get()))
        ttk.Combobox(self.body, textvariable=self.canton, state="readonly", width=30,
                     values=cantons.labels()).grid(row=2, column=1, sticky="w", **PAD)
        ttk.Label(self.body, justify="left", wraplength=theme.px(self, 440), text=tr(
            "Le canton choisit la langue du formulaire. Hors de Suisse, JobMarmot prépare une "
            "liste simple.")).grid(row=3, column=1, sticky="w", **PAD)

    def save(self, done, failed):
        code = cantons.code_of(self.canton.get())

        def saved():
            if code != self.app.canton.get():
                self.app.choose_canton(code)
            done()
        self.app.save_values({key: var.get().strip() for key, var in self.vars.items()}, saved,
                             lambda: failed(tr("Rien n'a été enregistré.")))


class StoragePage(Page):
    """The storage back end the browser and the application share."""

    TITLE = mark("Base de données")
    HELP = mark("L'extension du navigateur et JobMarmot partagent une base de données. SQLite "
                "convient sans aucun réglage. Choisissez MariaDB ou PostgreSQL seulement si vous "
                "avez un tel serveur.")

    #: Fields shown for each kind of back end, as (key, label, is a path).
    FIELDS = {
        "sqlite": [("sqlite_path", mark("Fichier"), True)],
        "csv": [("csv_path", mark("Fichier"), True)],
        "server": [("host", mark("Serveur"), False), ("port", mark("Port"), False),
                   ("database", mark("Base de données"), False),
                   ("user", mark("Utilisateur"), False)],
    }

    def build(self):
        self.settings = config.store_settings()
        self.labels = {tr(label): key for key, label in config.BACKENDS.items()}
        self.backend = tk.StringVar(value=tr(config.BACKENDS[self.settings["backend"]]))
        self.vars: dict[str, tk.Variable] = {}
        self.password = tk.StringVar()
        self.tls = tk.BooleanVar(value=bool(self.settings["tls"]))
        ttk.Label(self.body, text=tr("Type"), width=18).grid(row=0, column=0, sticky="w", **PAD)
        box = ttk.Combobox(self.body, textvariable=self.backend, state="readonly", width=30,
                           values=list(self.labels))
        box.grid(row=0, column=1, sticky="w", **PAD)
        box.bind("<<ComboboxSelected>>", lambda _e: self.show_fields(changed=True))
        self.fields = ttk.Frame(self.body)
        self.fields.grid(row=1, column=0, columnspan=2, sticky="ew")
        self.fields.columnconfigure(1, weight=1)
        self.test_btn = ttk.Button(self.body, text=tr("Tester la connexion"), command=self.test)
        self.test_btn.grid(row=2, column=1, sticky="w", **PAD)
        self.result = ttk.Label(self.body, wraplength=theme.px(self, 600), justify="left")
        self.result.grid(row=3, column=0, columnspan=2, sticky="w", **PAD)
        self.show_fields()

    def kind(self) -> str:
        """Key of the back end that is chosen."""
        return self.labels[self.backend.get()]

    def show_fields(self, changed: bool = False):
        """Rebuild the entry fields for the selected back end."""
        for child in self.fields.winfo_children():
            child.destroy()
        kind = self.kind()
        if changed and kind in config.DEFAULT_PORTS:
            self.settings["port"] = config.DEFAULT_PORTS[kind]
        self.vars = {}
        rows = self.FIELDS.get(kind, self.FIELDS["server"])
        for r, (key, label, is_path) in enumerate(rows):
            var = self.vars[key] = tk.StringVar(value=str(self.settings[key]))
            ttk.Label(self.fields, text=tr(label), width=18).grid(
                row=r, column=0, sticky="w", **PAD
            )
            ttk.Entry(self.fields, textvariable=var, width=46).grid(row=r, column=1, sticky="ew",
                                                                    **PAD)
            if is_path:
                ttk.Button(self.fields, text=tr("Parcourir…"),
                           command=lambda v=var, k=kind: self._pick(v, k)).grid(row=r, column=2,
                                                                                **PAD)
        if kind in config.DEFAULT_PORTS:
            r = len(rows)
            ttk.Label(self.fields, text=tr("Mot de passe"), width=18).grid(row=r, column=0,
                                                                           sticky="w", **PAD)
            ttk.Entry(self.fields, textvariable=self.password, width=46,
                      show="•").grid(row=r, column=1, sticky="ew", **PAD)
            ttk.Checkbutton(self.fields, variable=self.tls, text=tr(
                "Connexion chiffrée (TLS), recommandée si le serveur est sur un autre "
                "ordinateur")).grid(row=r + 1, column=0, columnspan=3, sticky="w", **PAD)
            ttk.Label(self.fields, text=self._password_notice(), wraplength=theme.px(self, 440),
                      justify="left").grid(row=r + 2, column=1, sticky="w", **PAD)

    @staticmethod
    def _password_notice() -> str:
        """Tell the user who else could read the password."""
        if config.PASSWORD_ENV in os.environ:
            return tr("Le mot de passe est lu dans la variable {name}. Tous les programmes lancés "
                      "dans votre session peuvent la lire.").format(name=config.PASSWORD_ENV)
        name, protected = config.password_store()
        keep = tr("Laissez le champ vide pour garder le mot de passe déjà enregistré.") + " "
        if protected:
            return keep + tr(
                "Il est gardé dans le {name}, pas dans les réglages de JobMarmot. Les autres "
                "utilisateurs de l'ordinateur ne peuvent pas le lire, mais un programme lancé dans "
                "votre session le peut. Utilisez donc un compte réservé à cette base."
            ).format(name=tr(name))
        return keep + tr("Attention: cet ordinateur n'a pas de gestionnaire de mots de passe "
                         "protégé.")

    def _pick(self, var: tk.StringVar, kind: str):
        ext, name = (".csv", "CSV") if kind == "csv" else (".sqlite3", "SQLite")
        current = Path(var.get())
        f = filedialog.asksaveasfilename(
            parent=self, title=tr("Fichier des postulations"), defaultextension=ext,
            initialdir=current.parent, initialfile=current.name,
            filetypes=[(name, f"*{ext}"), (tr("Tous"), "*.*")], confirmoverwrite=False)
        if f:
            var.set(f)

    def _collect(self) -> dict:
        """The settings as typed. Raises ValueError for a port that is not a number."""
        s = {**self.settings, "backend": self.kind(), "tls": self.tls.get()}
        s.update({k: v.get().strip() for k, v in self.vars.items()})
        s["port"] = int(s["port"] or 0)
        return s

    def save(self, done, failed):
        """Keep the settings if the store can be opened with them."""
        self.test(done, failed)

    def test(self, done=None, failed=None):
        """Open the store with the typed settings; keep them if *done* is given.

        The connection is made in a thread: a server that does not answer must not
        block the windows.
        """
        save = done is not None
        failed = failed or (lambda text: self.result.configure(text=text))
        try:
            s = self._collect()
        except ValueError:
            failed(tr("Le port doit être un nombre."))
            return
        # A password typed before the type was changed is not for a file.
        password = self.password.get() if s["backend"] in config.DEFAULT_PORTS else ""
        if save and password:
            name, protected = config.password_store()
            if not protected and not messagebox.askyesno(APP_NAME, tr(
                    "Cet ordinateur n'a pas de gestionnaire de mots de passe protégé ({name}). "
                    "D'autres programmes ou utilisateurs pourraient lire le mot de passe.\n\n"
                    "L'enregistrer quand même ?").format(name=tr(name)), parent=self):
                failed(tr("Rien n'a été enregistré."))
                return
        self.result.configure(text=tr("Connexion…"))
        self.test_btn.state(["disabled"])

        def work():
            try:
                with open_store(s, password or None) as store:
                    text = tr("Connexion réussie. {store} · {n} annonce(s).").format(
                        store=store.label, n=len(store.list()))
                if save and password:
                    config.set_password(s, password)
                ok = True
            except (StoreError, RuntimeError) as exc:
                ok, text = False, tr("Échec. {error}").format(error=exc)
            except Exception as exc:  # noqa: BLE001 - whatever it is, the user must see it
                ok, text = False, tr("Échec. {error}").format(error=f"{type(exc).__name__}: {exc}")
                self.app.say(traceback.format_exc(limit=-3))
            self.app.post(lambda: self._tested(s, ok, text, done, failed))
        threading.Thread(target=work, daemon=True).start()

    def _tested(self, s: dict, ok: bool, text: str, done, failed):
        """Show the result of :meth:`test`, and keep the settings if asked to."""
        if ok and done:
            cfg = config.load_config()
            cfg["store"] = {k: s[k] for k in ("backend", "sqlite_path", "csv_path", "host",
                                              "port", "database", "user", "tls")}
            try:
                config.save_config(cfg)
            except OSError as exc:
                ok, text = False, tr("Échec. {error}").format(error=exc)
        if ok and s["backend"] in config.DEFAULT_PORTS and not s["tls"] and not is_local(s["host"]):
            text += " " + tr(
                "Attention: sans TLS, l'identité du serveur n'est pas vérifiée et la connexion "
                "peut ne pas être chiffrée. Quelqu'un sur le réseau pourrait lire les données ou "
                "le mot de passe.")
            if done:  # the page is about to be closed
                messagebox.showwarning(APP_NAME, text)
        if done and ok:
            self.app.say(text)
            self.app.storage_changed()
        if not self.winfo_exists():  # the window was closed meanwhile
            if not (done and ok):
                self.app.say(text)
            return
        self.test_btn.state(["!disabled"])
        self.result.configure(text=text if ok or not done else "")
        if done and ok:
            done()
        elif not ok:
            failed(text)


class BrowserPage(Page):
    """The link with the browser, and the extension."""

    TITLE = mark("Navigateur et extension")
    HELP = mark("L'extension JobMarmot enregistre une annonce en un clic dans votre navigateur. "
                "L'application se relie d'elle-même au navigateur; il ne reste qu'à installer "
                "l'extension.")
    SAVES = False

    def build(self):
        row = ttk.Frame(self.body)
        row.pack(fill="x")
        if firefox.EXTENSION_FILE.exists():
            ttk.Button(row, text=tr("Installer dans {browser}").format(browser="Firefox"),
                       style="Accent.TButton",
                       command=self.add_extension).pack(side="left", **PAD)
        for browser in chromium.BROWSERS:
            if browser.page:
                ttk.Button(row, text=tr("Installer dans {browser}").format(browser=browser.name),
                           command=lambda page=browser.page: webbrowser.open(page)).pack(
                               side="left", **PAD)
        self.link_lbl = ttk.Label(self.body)
        self.link_lbl.pack(anchor="w", padx=8, pady=(12, 0))
        row = ttk.Frame(self.body)
        row.pack(fill="x")
        ttk.Button(row, text=tr("Relier le navigateur"), command=self.link).pack(side="left", **PAD)
        ttk.Button(row, text=tr("Supprimer le lien"), command=self.unlink).pack(side="left", **PAD)
        ttk.Label(self.body, wraplength=theme.px(self, 620), justify="left", text=tr(
            "Reliez de nouveau le navigateur si vous déplacez l'application.")).pack(
                anchor="w", **PAD)
        self._show_link()

    def _show_link(self):
        self.link_lbl.configure(text=tr("Le navigateur est relié.") if browsers.is_registered()
                                else tr("Le navigateur n'est pas relié."))
        self.app.refresh_extension()

    def link(self):
        """Register the application with the browsers."""
        try:
            browsers.register()
        except OSError as exc:
            messagebox.showerror(APP_NAME, tr("Impossible de relier le navigateur: {error}").format(
                error=exc), parent=self)
        self._show_link()

    def add_extension(self):
        """Open the shipped extension with Firefox."""
        try:
            firefox.open_extension()
        except OSError as exc:
            messagebox.showerror(APP_NAME, tr("{error}\n\nOuvrez ce fichier avec "
                                              "Firefox:\n{file}").format(
                
                error=exc, file=firefox.EXTENSION_FILE), parent=self)

    def unlink(self):
        """Remove the registration."""
        browsers.unregister()
        self._show_link()


class _PageWindow(tk.Toplevel):
    """What the two windows below share: a title, a page, a message and buttons."""

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.transient(app)
        self.page: Page | None = None
        self.bind("<Return>", lambda _e: self.save())

    def _show(self, page: type[Page]):
        """Fill the window with a page."""
        for child in self.winfo_children():
            child.destroy()
        self.title(tr(page.TITLE))
        ttk.Label(self, text=tr(page.TITLE), font="SunValleySubtitleFont").pack(
            anchor="w", padx=20, pady=(16, 8))
        # The buttons are placed first, so that a long page never pushes them out.
        self.foot = ttk.Frame(self)
        self.foot.pack(side="bottom", fill="x", padx=16, pady=12)
        self.message = ttk.Label(self, foreground=theme.colour(self, "error"),
                                 wraplength=theme.px(self, 620), justify="left")
        self.message.pack(side="bottom", anchor="w", padx=20)
        self.page = page(self, self.app)
        self.page.pack(fill="both", expand=True, padx=12)

    def save(self):
        """Save the page, then go on with :meth:`saved`."""
        if self.save_btn.instate(["disabled"]):
            return
        self.message.configure(text="")
        self.save_btn.state(["disabled"])
        self.page.save(self.saved, self._failed)

    def saved(self):
        """Called once the page is saved."""

    def _failed(self, text: str):
        if self.winfo_exists():
            self.save_btn.state(["!disabled"])
            self.message.configure(text=text)


class SettingsWindow(_PageWindow):
    """One page of the settings, opened from the menu."""

    def __init__(self, app, page: type[Page]):
        super().__init__(app)
        self.resizable(False, False)
        self._show(page)
        self.save_btn = ttk.Button(
            self.foot, style="Accent.TButton" if page.SAVES else "TButton", command=self.save,
            text=tr("Enregistrer") if page.SAVES else tr("Fermer"))
        self.save_btn.pack(side="right", padx=4)
        if page.SAVES:
            ttk.Button(self.foot, text=tr("Annuler"), command=self.destroy).pack(side="right",
                                                                                 padx=4)
        self.bind("<Escape>", lambda _e: self.destroy())

    def saved(self):
        self.destroy()


class Assistant(_PageWindow):
    """The questions of the first start, one page after the other.

    Each page is saved before the next one is shown, so nothing is lost if the
    window is closed half-way.

    Parameters
    ----------
    app : jobmarmot.gui.App
        The main window.
    pages : sequence of type
        The pages, in the order in which they are asked.
    """

    def __init__(self, app, pages: Sequence[type[Page]]):
        super().__init__(app)
        self.pages = pages
        self.step = 0
        self.geometry(f"{theme.px(self, 720)}x{theme.px(self, 620)}")
        self.minsize(theme.px(self, 660), theme.px(self, 480))
        self.protocol("WM_DELETE_WINDOW", self.finish)
        self.show()

    def show(self):
        """Show the page of the current step, in the current language."""
        self._show(self.pages[self.step])
        last = self.step == len(self.pages) - 1
        self.save_btn = ttk.Button(self.foot, style="Accent.TButton", command=self.save,
                                   text=tr("Terminer") if last else tr("Suivant"))
        self.save_btn.pack(side="right", padx=4)
        back = ttk.Button(self.foot, text=tr("Précédent"), command=self.back)
        back.pack(side="right", padx=4)
        back.state(["disabled" if self.step == 0 else "!disabled"])
        if not last:
            ttk.Button(self.foot, text=tr("Plus tard"), command=self.finish).pack(
                side="left", padx=4
            )
        ttk.Label(self.foot, text=tr("Étape {n} sur {total}").format(
            n=self.step + 1, total=len(self.pages))).pack(side="left", padx=12)

    def back(self):
        """Return to the previous page; what was typed on this one is dropped."""
        self.step -= 1
        self.show()

    def saved(self):
        if self.step == len(self.pages) - 1:
            self.finish()
        else:
            self.step += 1
            self.show()

    def finish(self):
        """Close the assistant, also before its last page, and start the work."""
        self.destroy()
        self.app.assistant_done()


def is_local(host: str) -> bool:
    """Whether *host* is this computer, so that nothing crosses a network."""
    return host.lower() in ("localhost", "::1") or host.startswith("127.")
