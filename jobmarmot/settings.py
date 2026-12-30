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

from . import browsers, cantons, chromium, config, firefox, i18n, jobroom, theme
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
    """Where all data are kept: in a database, or in CSV files."""

    TITLE = mark("Stockage des données")
    HELP = mark("JobMarmot garde au même endroit vos postulations, les annonces, vos choix, votre "
                "profil et vos critères. L'extension du navigateur y enregistre aussi. SQLite "
                "convient sans aucun réglage.")

    #: The two choices, before the kind of database.
    PLACES = {"database": mark("Dans une base de données"), "csv": mark("Dans des fichiers CSV")}

    #: Fields shown for each kind of back end, as (key, label, is a path).
    FIELDS = {
        "sqlite": [("sqlite_path", mark("Fichier"), True)],
        "csv": [("csv_path", mark("Fichier des postulations"), True)],
        "server": [("host", mark("Serveur"), False), ("port", mark("Port"), False),
                   ("database", mark("Base de données"), False),
                   ("user", mark("Utilisateur"), False)],
    }

    def build(self):
        self.settings = config.store_settings()
        now = self.settings["backend"]
        self.labels = {tr(label): key for key, label in config.BACKENDS.items() if key != "csv"}
        self.place = tk.StringVar(value="csv" if now == "csv" else "database")
        self.backend = tk.StringVar(value=tr(config.BACKENDS["sqlite" if now == "csv" else now]))
        self.vars: dict[str, tk.Variable] = {}
        self.password = tk.StringVar()
        self.tls = tk.BooleanVar(value=bool(self.settings["tls"]))
        self.copy = tk.BooleanVar(value=True)
        ttk.Label(self.body, font="SunValleyBodyStrongFont", text=tr("Actuellement: {place}").format(
            place=place_name(self.settings)), wraplength=theme.px(self, 600), justify="left").grid(
                row=0, column=0, columnspan=2, sticky="w", **PAD)
        choice = ttk.Frame(self.body)
        choice.grid(row=1, column=0, columnspan=2, sticky="w")
        for key, label in self.PLACES.items():
            ttk.Radiobutton(choice, text=tr(label), value=key, variable=self.place,
                            command=lambda: self.show_fields(changed=True)).pack(side="left", **PAD)
        self.fields = ttk.Frame(self.body)
        self.fields.grid(row=2, column=0, columnspan=2, sticky="ew")
        self.fields.columnconfigure(1, weight=1)
        ttk.Checkbutton(self.body, variable=self.copy, text=tr(
            "Copier les données actuelles dans le nouveau stockage")).grid(
                row=3, column=0, columnspan=2, sticky="w", **PAD)
        ttk.Label(self.body, font="SunValleyCaptionFont", wraplength=theme.px(self, 600),
                  justify="left", text=tr(
                      "L'ancien stockage n'est jamais effacé. Si le nouveau contient déjà des "
                      "données, elles sont complétées.")).grid(row=4, column=0, columnspan=2, sticky="w", padx=8)
        self.test_btn = ttk.Button(self.body, text=tr("Tester la connexion"), command=self.test)
        self.test_btn.grid(row=5, column=0, sticky="w", **PAD)
        self.result = ttk.Label(self.body, wraplength=theme.px(self, 600), justify="left")
        self.result.grid(row=6, column=0, columnspan=2, sticky="w", padx=8)
        self.show_fields()

    def kind(self) -> str:
        """Key of the back end that is chosen."""
        return "csv" if self.place.get() == "csv" else self.labels[self.backend.get()]

    def show_fields(self, changed: bool = False):
        """Rebuild the entry fields for the selected back end."""
        for child in self.fields.winfo_children():
            child.destroy()
        kind = self.kind()
        if changed and kind in config.DEFAULT_PORTS:
            self.settings["port"] = config.DEFAULT_PORTS[kind]
        self.vars = {}
        rows = self.FIELDS.get(kind, self.FIELDS["server"])
        if kind != "csv":
            ttk.Label(self.fields, text=tr("Type"), width=18).grid(row=0, column=0, sticky="w",
                                                                   **PAD)
            box = ttk.Combobox(self.fields, textvariable=self.backend, state="readonly", width=30,
                               values=list(self.labels))
            box.grid(row=0, column=1, sticky="w", **PAD)
            box.bind("<<ComboboxSelected>>", lambda _e: self.show_fields(changed=True))
        r = 0
        for key, label, is_path in rows:
            var = self.vars[key] = tk.StringVar(value=str(self.settings[key]))
            if key == "port":  # beside the server, to keep the window low
                line = ttk.Frame(self.fields)
                line.grid(row=r, column=2, sticky="w", **PAD)
                ttk.Label(line, text=tr(label)).pack(side="left", padx=(0, 8))
                ttk.Entry(line, textvariable=var, width=6).pack(side="left")
                continue
            r += 1
            ttk.Label(self.fields, text=tr(label), width=18).grid(
                row=r, column=0, sticky="w", **PAD
            )
            ttk.Entry(self.fields, textvariable=var, width=46).grid(row=r, column=1, sticky="ew",
                                                                    **PAD)
            if is_path:
                ttk.Button(self.fields, text=tr("Parcourir…"),
                           command=lambda v=var, k=kind: self._pick(v, k)).grid(row=r, column=2,
                                                                                **PAD)
        if kind == "csv":
            ttk.Label(self.fields, wraplength=theme.px(self, 440), justify="left", text=tr(
                "Les autres fichiers (annonces, choix, profil…) sont créés à côté et portent le "
                "même début de nom. Fermez-les dans Excel avant d'utiliser JobMarmot.")).grid(
                    row=2, column=1, sticky="w", **PAD)
        if kind in config.DEFAULT_PORTS:
            r += 1
            ttk.Label(self.fields, text=tr("Mot de passe"), width=18).grid(row=r, column=0,
                                                                           sticky="w", **PAD)
            ttk.Entry(self.fields, textvariable=self.password, width=46,
                      show="•").grid(row=r, column=1, sticky="ew", **PAD)
            ttk.Checkbutton(self.fields, variable=self.tls, text=tr(
                "Connexion chiffrée (TLS), recommandée si le serveur est sur un autre "
                "ordinateur")).grid(row=r + 1, column=0, columnspan=3, sticky="w", **PAD)
            ttk.Label(self.fields, text=self._password_notice(), wraplength=theme.px(self, 640),
                      font="SunValleyCaptionFont", justify="left").grid(
                          row=r + 2, column=0, columnspan=3, sticky="w", **PAD)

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
        """Open the store with the typed settings; move there if *done* is given.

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
        copy, data = self.copy.get(), None

        def work():
            nonlocal data
            try:
                with open_store(s, password or None) as store:
                    text = tr("Connexion réussie. {store} · {n} postulation(s).").format(
                        store=store.label, n=len(store.list()))
                    if save:
                        self.app.post(lambda: self.winfo_exists() and self.result.configure(
                            text=tr("Copie des données…") if copy else tr("Lecture des données…")))
                        n = self._leave_old(store, s, copy)
                        if n:
                            text += " " + tr("{n} ligne(s) copiée(s).").format(n=n)
                if save:
                    if password:
                        config.set_password(s, password)
                    data = self._move(s, password or None)
                ok = True
            except (StoreError, RuntimeError) as exc:
                ok, text = False, tr("Échec. {error}").format(error=exc)
            except Exception as exc:  # noqa: BLE001 - whatever it is, the user must see it
                ok, text = False, tr("Échec. {error}").format(error=f"{type(exc).__name__}: {exc}")
                self.app.say(traceback.format_exc(limit=-3))
            self.app.post(lambda: self._tested(s, ok, text, done, failed, data))
        threading.Thread(target=work, daemon=True).start()

    def _leave_old(self, store, s: dict, copy: bool) -> int:
        """Finish with the storage used until now, and copy it if asked to.

        Returns
        -------
        int
            Number of rows copied.
        """
        old = config.store_settings()
        keeper = self.app.keeper
        if place_name(old) == place_name(s):
            return 0
        try:
            keeper.flush()  # the last changes belong there
            if not copy:
                return 0
            with open_store(old) as source:
                return sum(store.copy_from(source).values())
        except StoreError as exc:
            if not copy:
                keeper.forget_waiting()
                return 0
            raise StoreError(tr("La copie a échoué: {error} Pour changer sans copier, décochez "
                                "« Copier les données actuelles… ».").format(error=exc)) from exc

    def _move(self, s: dict, password: str | None):
        """Keep the settings and read the data there; the old settings return on failure."""
        cfg = config.load_config()
        before = cfg.get("store")
        cfg["store"] = {k: s[k] for k in ("backend", "sqlite_path", "csv_path", "host",
                                          "port", "database", "user", "tls")}
        config.save_config(cfg)
        try:
            return self.app.keeper.load(s, password)
        except Exception:
            config.save_config({**config.load_config(), "store": before or {}})
            raise

    def _tested(self, s: dict, ok: bool, text: str, done, failed, data):
        """Show the result of :meth:`test`, and the data of the new storage."""
        if ok and s["backend"] in config.DEFAULT_PORTS and not s["tls"] and not is_local(s["host"]):
            text += " " + tr(
                "Attention: sans TLS, l'identité du serveur n'est pas vérifiée et la connexion "
                "peut ne pas être chiffrée. Quelqu'un sur le réseau pourrait lire les données ou "
                "le mot de passe.")
            if done:  # the page is about to be closed
                messagebox.showwarning(APP_NAME, text)
        if done and ok:
            self.app.say(text)
            self.app.use_data(data)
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


class JobRoomPage(Page):
    """What is written in the Job-Room where a post says too little."""

    TITLE = mark("Remplissage de Job-Room")
    HELP = mark("L'extension remplit le formulaire de Job-Room, le site des ORP. Choisissez ce "
                "qu'elle y écrit quand l'annonce ne le dit pas clairement. Vous vérifiez toujours "
                "avant d'enregistrer.")

    #: Answers to the question about the workload.
    WORKLOADS = {"max": mark("Le taux le plus élevé de l'annonce (80-100 % devient plein temps)"),
                 "preferred": mark("Le taux de l'annonce le plus proche de celui que je préfère"),
                 "empty": mark("Ne pas remplir ce champ, je le fais moi-même")}

    #: Registers asked for addresses, see :data:`jobmarmot.registers.CHOICES`.
    LOOKUPS = {"none": mark("Ne pas les chercher"),
               "zefix": mark("Les chercher dans Zefix, l'index officiel des registres du commerce"),
               "both": mark("Les chercher dans Zefix, puis dans OpenStreetMap")}

    def build(self):
        chosen = self.app.jobroom_options()
        self.workload = tk.StringVar(value=chosen["workload"])
        self.percent = tk.StringVar(value=str(chosen["percent"]))
        self.contact = tk.BooleanVar(value=chosen["contact"])
        ttk.Label(self.body, font="SunValleyBodyStrongFont", text=tr(
            "« Pour quel taux d'occupation avez-vous postulé ? »")).grid(
                row=0, column=0, columnspan=2, sticky="w", **PAD)
        for row, (key, label) in enumerate(self.WORKLOADS.items(), start=1):
            ttk.Radiobutton(self.body, text=tr(label), value=key, variable=self.workload,
                            command=self._show_percent).grid(row=row, column=0, columnspan=2,
                                                             sticky="w", **PAD)
        line = ttk.Frame(self.body)
        line.grid(row=4, column=0, columnspan=2, sticky="w", padx=(32, 8), pady=5)
        ttk.Label(line, text=tr("Taux préféré (%)")).pack(side="left", padx=(0, 8))
        self.box = ttk.Spinbox(line, from_=10, to=100, increment=10, width=6,
                               textvariable=self.percent)
        self.box.pack(side="left")
        ttk.Label(self.body, justify="left", wraplength=theme.px(self, 600), text=tr(
            "Job-Room ne connaît que « A plein temps » (100 %) et « A temps partiel ». Si vous "
            "préférez 80 %, une annonce à 80-100 % est donc notée « A temps partiel ».")).grid(
                row=5, column=0, columnspan=2, sticky="w", **PAD)
        ttk.Label(self.body, font="SunValleyBodyStrongFont", text=tr("Personne de contact")).grid(
            row=6, column=0, columnspan=2, sticky="w", padx=8, pady=(16, 5))
        ttk.Checkbutton(self.body, variable=self.contact, text=tr(
            "Si l'annonce ne nomme personne, écrire « {text} »").format(
                text=tr(jobroom.NO_CONTACT))).grid(row=7, column=0, columnspan=2, sticky="w", **PAD)
        self.lookup = tk.StringVar(value=chosen["lookup"])
        ttk.Label(self.body, font="SunValleyBodyStrongFont", text=tr(
            "Adresses d'employeurs manquantes")).grid(
                row=8, column=0, columnspan=2, sticky="w", padx=8, pady=(16, 5))
        for row, (key, label) in enumerate(self.LOOKUPS.items(), start=9):
            ttk.Radiobutton(self.body, text=tr(label), value=key, variable=self.lookup).grid(
                row=row, column=0, columnspan=2, sticky="w", **PAD)
        ttk.Label(self.body, justify="left", wraplength=theme.px(self, 600), text=tr(
            "La recherche ne part que si vous cliquez sur « Importer → Compléter depuis les sites "
            "des employeurs ». Ces services reçoivent alors le nom de l'employeur et la localité "
            "du poste, rien d'autre.")).grid(row=12, column=0, columnspan=2, sticky="w", **PAD)
        self._show_percent()

    def _show_percent(self):
        self.box.state(["!disabled" if self.workload.get() == "preferred" else "disabled"])

    def save(self, done, failed):
        text = self.percent.get().strip(" %")
        if self.workload.get() == "preferred" and not (
                text.isdecimal() and 10 <= int(text) <= 100):
            failed(tr("Le taux préféré doit être un nombre entre 10 et 100."))
            return
        self.app.remember(jobroom=jobroom.options({
            "workload": self.workload.get(), "contact": self.contact.get(),
            "lookup": self.lookup.get(),
            "percent": int(text) if text.isdecimal() else None}))
        self.app.refresh_review()
        done()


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
        self._initial: list | None = None
        self.contour = theme.Contour(self)
        self._watch()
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
        self._initial = None
        self.after_idle(self._remember)

    def _remember(self):
        if self.winfo_exists():
            self._initial = theme.typed(self.page)

    def changed(self) -> bool:
        """Whether something was typed or chosen on the page that is not saved."""
        return bool(self.page and self.page.SAVES and self._initial is not None
                    and self.page.winfo_exists() and theme.typed(self.page) != self._initial)

    def _watch(self):
        """Show around the window whether something is not saved."""
        self.contour.show(not self.changed())
        self._watching = self.after(300, self._watch)

    def destroy(self):
        """Close the window without asking."""
        theme.cancel(self, self._watching)
        super().destroy()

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
        # The page of the storage is the highest; 90 pixels are for the bars of the system.
        height = min(theme.px(self, 690), self.winfo_screenheight() - theme.px(self, 90))
        self.geometry(f"{theme.px(self, 720)}x{height}")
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


def place_name(s: dict) -> str:
    """The kind of storage and where it is, for the user and to compare two of them."""
    kind = s["backend"]
    where = s.get(f"{kind}_path") or "{database} @ {host}:{port}".format(**s)
    return f"{tr(config.BACKENDS[kind])} · {where}"


def is_local(host: str) -> bool:
    """Whether *host* is this computer, so that nothing crosses a network."""
    return host.lower() in ("localhost", "::1") or host.startswith("127.")
