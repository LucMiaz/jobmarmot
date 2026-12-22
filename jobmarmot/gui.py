"""
Window of JobMarmot (Tkinter).

Workflow: bring in the applications recorded by the Firefox extension (or a
CSV of another tracker) -> complete them from the cover letters -> check the
rows in Excel -> generate the ORP PDF of the month.
"""

from __future__ import annotations

import queue
import subprocess
import sys
import threading
import traceback
import webbrowser
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import __version__, config, firefox, form, importers, linkedin, sync, workbook
from .models import EXAMPLE_SOURCE, ROWS_PER_FORM, Application, linkedin_job_id
from .storage import StoreError, open_store

APP_NAME = "JobMarmot"


def open_path(p: Path) -> None:
    """Open a file or folder with the system's default program."""
    if sys.platform.startswith("win"):
        import os  # os.startfile exists on Windows only
        os.startfile(p)  # noqa: S606 - opening the user's own file
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(p)])
    else:
        subprocess.Popen(["xdg-open", str(p)])


def default_workbook() -> Path:
    """Workbook proposed at the first start, in the user's documents."""
    return Path.home() / "Documents" / "JobMarmot" / "Recherches_emploi.xlsx"


#: Icon of the windows, 128 px; ``packaging/icon.png`` is the same picture, larger.
ICON_FILE = Path(__file__).resolve().parent / "data" / "icon.png"


class App(tk.Tk):
    """Main window."""

    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME} {__version__}")
        # The image is kept in an attribute: Tk shows nothing once Python has
        # freed it. True applies it to the windows opened later too.
        self._icon = tk.PhotoImage(master=self, file=str(ICON_FILE))
        self.iconphoto(True, self._icon)
        self.geometry("1080x680")
        self.minsize(900, 560)
        self.cfg = config.load_config()
        self.xlsx = tk.StringVar(value=self.cfg.get("xlsx", str(default_workbook())))
        self.outdir = tk.StringVar(value=self.cfg.get("outdir", str(Path(self.xlsx.get()).parent / "PDF")))
        self.letters_dir = tk.StringVar(value=self.cfg.get(
            "letters_dir", str(workbook.default_letters_dir(Path(self.xlsx.get())))))
        self.name = tk.StringVar()
        self.avs = tk.StringVar()
        self.month = tk.StringVar()
        self.annex = tk.BooleanVar(value=self.cfg.get("annex", True))
        self.auto_sync = tk.BooleanVar(value=self.cfg.get("auto_sync", True))
        self.apps: list[Application] = []
        self._busy = False
        self._calls: queue.SimpleQueue = queue.SimpleQueue()
        self._build()
        self._drain()
        self.after(100, self._first_load)

    # ------------------------------------------------------------------ UI
    def _build(self):
        style = ttk.Style(self)
        if "vista" in style.theme_names():
            style.theme_use("vista")
        pad = {"padx": 6, "pady": 4}

        top = ttk.LabelFrame(self, text="Fichiers et identité")
        top.pack(fill="x", padx=10, pady=(10, 4))
        ttk.Label(top, text="Fichier Excel").grid(row=0, column=0, sticky="w", **pad)
        ttk.Entry(top, textvariable=self.xlsx).grid(row=0, column=1, columnspan=3, sticky="ew", **pad)
        ttk.Button(top, text="Parcourir…", command=self.pick_xlsx).grid(row=0, column=4, **pad)
        ttk.Button(top, text="Ouvrir l'Excel", command=self.open_xlsx).grid(row=0, column=5, **pad)
        ttk.Label(top, text="Dossier des PDF").grid(row=1, column=0, sticky="w", **pad)
        ttk.Entry(top, textvariable=self.outdir).grid(row=1, column=1, columnspan=3, sticky="ew", **pad)
        ttk.Button(top, text="Parcourir…", command=self.pick_outdir).grid(row=1, column=4, **pad)
        ttk.Button(top, text="Ouvrir le dossier", command=lambda: self._open_dir(self.outdir.get())).grid(row=1, column=5, **pad)
        ttk.Label(top, text="Lettres de motivation").grid(row=2, column=0, sticky="w", **pad)
        ttk.Entry(top, textvariable=self.letters_dir).grid(row=2, column=1, columnspan=3, sticky="ew", **pad)
        ttk.Button(top, text="Parcourir…", command=self.pick_letters_dir).grid(row=2, column=4, **pad)
        ttk.Button(top, text="Ouvrir le dossier",
                   command=lambda: self._open_dir(self.letters_dir.get())).grid(row=2, column=5, **pad)
        ttk.Label(top, text="Nom et prénoms").grid(row=3, column=0, sticky="w", **pad)
        ttk.Entry(top, textvariable=self.name, width=30).grid(row=3, column=1, sticky="w", **pad)
        ttk.Label(top, text="No AVS").grid(row=3, column=2, sticky="e", **pad)
        ttk.Entry(top, textvariable=self.avs, width=20).grid(row=3, column=3, sticky="w", **pad)
        ttk.Button(top, text="Enregistrer", command=self.save_identity).grid(row=3, column=4, **pad)
        top.columnconfigure(1, weight=1)
        top.columnconfigure(3, weight=1)

        imp = ttk.LabelFrame(self, text="1 · Importer")
        imp.pack(fill="x", padx=10, pady=4)
        line = ttk.Frame(imp)
        line.pack(fill="x")
        ttk.Button(line, text="Importer de l'extension Firefox",
                   command=self.import_extension).pack(side="left", **pad)
        ttk.Checkbutton(line, text="À chaque ouverture", variable=self.auto_sync,
                        command=self._persist).pack(side="left", **pad)
        ttk.Button(line, text="Extension et base de données…",
                   command=self.open_settings).pack(side="right", **pad)
        self.ext_lbl = ttk.Label(line, text="")
        self.ext_lbl.pack(side="right", **pad)
        line = ttk.Frame(imp)
        line.pack(fill="x")
        ttk.Button(line, text="Importer un CSV…", command=self.import_csv).pack(side="left", **pad)
        ttk.Button(line, text="Compléter depuis les lettres",
                   command=self.scan_letters).pack(side="left", **pad)
        ttk.Button(line, text="Récupérer les descriptions LinkedIn",
                   command=self.fetch_descriptions).pack(side="left", **pad)
        ttk.Button(line, text="Actualiser", command=self.reload).pack(side="right", **pad)

        gen = ttk.LabelFrame(self, text="2 · Générer le formulaire ORP")
        gen.pack(fill="x", padx=10, pady=4)
        ttk.Label(gen, text="Mois").pack(side="left", **pad)
        self.month_box = ttk.Combobox(gen, textvariable=self.month, width=10, state="readonly")
        self.month_box.pack(side="left", **pad)
        self.month_box.bind("<<ComboboxSelected>>", lambda e: self.refresh_table())
        ttk.Checkbutton(gen, text="Joindre les descriptions des postes en annexe", variable=self.annex).pack(side="left", **pad)
        ttk.Button(gen, text="Générer le PDF", command=self.generate).pack(side="left", **pad)
        self.count_lbl = ttk.Label(gen, text="")
        self.count_lbl.pack(side="right", **pad)

        mid = ttk.Frame(self)
        mid.pack(fill="both", expand=True, padx=10, pady=4)
        cols = ("date", "company", "title", "activity", "result", "desc")
        heads = ("Date", "Entreprise", "Poste", "Activité", "Résultat", "Description")
        widths = (90, 190, 300, 150, 95, 85)
        self.tree = ttk.Treeview(mid, columns=cols, show="headings", height=10)
        for c, h, w in zip(cols, heads, widths):
            self.tree.heading(c, text=h)
            self.tree.column(c, width=w, anchor="w", stretch=c in ("company", "title"))
        sb = ttk.Scrollbar(mid, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", self.open_link)

        self.log = tk.Text(self, height=7, wrap="word", state="disabled", font=("Consolas", 9))
        self.log.pack(fill="x", padx=10, pady=(4, 10))

    # ------------------------------------------------------------- helpers
    def _post(self, call):
        """Have the window's own thread run *call*; safe from any thread."""
        self._calls.put(call)

    def _drain(self):
        """Run what the working thread posted, then look again in 50 ms.

        Tkinter may only be used from the thread that created the window.
        """
        while not self._calls.empty():
            self._calls.get()()
        self.after(50, self._drain)

    def say(self, msg: str):
        """Add a line to the log; safe from any thread."""
        def _do():
            self.log.configure(state="normal")
            self.log.insert("end", msg + "\n")
            self.log.see("end")
            self.log.configure(state="disabled")
        self._post(_do)

    def path(self) -> Path:
        """The workbook chosen at the top of the window."""
        return Path(self.xlsx.get())

    def _persist(self):
        self.cfg.update(xlsx=self.xlsx.get(), outdir=self.outdir.get(), annex=self.annex.get(),
                        letters_dir=self.letters_dir.get(), auto_sync=self.auto_sync.get())
        # The settings window writes the "store" part; do not undo its work.
        self.cfg["store"] = config.load_config().get("store", {})
        config.save_config(self.cfg)

    def _ensure_workbook(self) -> bool:
        p = self.path()
        if p.exists():
            return True
        if not messagebox.askyesno(APP_NAME, f"Le fichier\n{p}\nn'existe pas. Le créer ?"):
            return False
        p.parent.mkdir(parents=True, exist_ok=True)
        workbook.create_workbook(p)
        self.say(f"Fichier créé: {p}")
        return True

    def _run(self, label: str, work, done=None):
        """Run work() in a thread so the window stays responsive."""
        if self._busy:
            return
        self._busy = True
        self.config(cursor="watch")
        self.say(f"— {label}…")

        def target():
            try:
                res = work()
                if done:
                    self._post(lambda: done(res))
            except PermissionError:
                self.say("Le fichier Excel est ouvert ailleurs: fermez-le puis recommencez.")
                self._post(lambda: messagebox.showwarning(
                    APP_NAME, "Fermez le fichier Excel puis recommencez."))
            except Exception as exc:  # show everything to the user
                self.say(f"Erreur: {exc}")
                self.say(traceback.format_exc(limit=3))
            finally:
                def fin():
                    self._busy = False
                    self.config(cursor="")
                self._post(fin)

        threading.Thread(target=target, daemon=True).start()

    # ------------------------------------------------------------- actions
    def pick_xlsx(self):
        """Ask for the workbook."""
        f = filedialog.asksaveasfilename(title="Fichier Excel de suivi", defaultextension=".xlsx",
                                         initialfile=self.path().name, initialdir=self.path().parent,
                                         filetypes=[("Excel", "*.xlsx")], confirmoverwrite=False)
        if f:
            self.xlsx.set(f)
            self._persist()
            self.reload()

    def pick_outdir(self):
        """Ask for the folder of the PDF files."""
        d = filedialog.askdirectory(title="Dossier des PDF", initialdir=self.outdir.get())
        if d:
            self.outdir.set(d)
            self._persist()

    def pick_letters_dir(self):
        """Ask for the folder of the cover letters."""
        d = filedialog.askdirectory(title="Dossier des lettres de motivation (Postulations)",
                                    initialdir=self.letters_dir.get())
        if d:
            self.letters_dir.set(d)
            self._persist()

    def _open_dir(self, d):
        Path(d).mkdir(parents=True, exist_ok=True)
        open_path(Path(d))

    def open_xlsx(self):
        """Open the workbook in Excel, creating it if needed."""
        if self._ensure_workbook():
            open_path(self.path())

    def open_link(self, _event):
        """Open the job post of the row that was double-clicked."""
        sel = self.tree.selection()
        if not sel:
            return
        a = self._row_apps.get(sel[0])
        if a and a.url:
            webbrowser.open(a.url)

    def save_identity(self):
        """Store the name and AVS number in the workbook."""
        if not self._ensure_workbook():
            return
        try:
            workbook.save_params(self.path(), self.name.get().strip(), self.avs.get().strip())
            self.say("Nom et No AVS enregistrés dans l'Excel (feuille Paramètres).")
        except PermissionError:
            messagebox.showwarning(APP_NAME, "Fermez le fichier Excel puis recommencez.")

    def reload(self):
        """Read the workbook again and refresh the table."""
        self._persist()
        if not self.path().exists():
            self.say(f"Aucun fichier Excel à {self.path()} — il sera créé au premier import.")
            self.apps = []
            self.refresh_months()
            return
        try:
            self.apps, params = workbook.load_workbook_data(self.path())
        except Exception as exc:
            self.say(f"Lecture de l'Excel impossible: {exc}")
            return
        self.name.set(params.get("name", ""))
        self.avs.set(params.get("avs", ""))
        self.refresh_months()

    def refresh_months(self):
        """Update the list of months."""
        months = workbook.months_available(self.apps)
        self.month_box["values"] = months
        if months and self.month.get() not in months:
            self.month.set(months[0])
        self.refresh_table()

    def refresh_table(self):
        """Show the applications of the selected month."""
        self.tree.delete(*self.tree.get_children())
        self._row_apps = {}
        rows = workbook.apps_for_month(self.apps, self.month.get()) if self.month.get() else []
        for a in rows:
            iid = self.tree.insert("", "end", values=(
                a.date.strftime("%d.%m.%Y"), a.company, a.title,
                (a.activity + (f" {a.rate}%" if a.rate else "")).strip(),
                a.result, "oui" if a.description else "—"))
            self._row_apps[iid] = a
        n = len(rows)
        forms = (n + ROWS_PER_FORM - 1) // ROWS_PER_FORM
        self.count_lbl.configure(text=f"{n} postulation(s) · {forms} formulaire(s)" if n else "")

    def _merge(self, path: Path, new_apps, origin):
        if not new_apps:
            self.say(f"Aucune postulation trouvée ({origin}).")
            return
        if not path.exists():
            workbook.create_workbook(path)
        added, updated = workbook.merge_into_workbook(path, new_apps)
        self.say(f"{origin}: {len(new_apps)} lue(s), {added} ajoutée(s), {updated} complétée(s).")

    def _first_load(self):
        self.reload()
        self.refresh_extension()
        if self.auto_sync.get() and firefox.is_registered():
            self.import_extension()

    def refresh_extension(self):
        """Show in the window whether Firefox can reach the application."""
        backend = config.BACKENDS[config.store_settings()["backend"]]
        self.ext_lbl.configure(text=f"Firefox relié · {backend}" if firefox.is_registered()
                               else "Firefox n'est pas encore relié")

    def open_settings(self):
        """Open the settings of the storage and of the link with Firefox."""
        SettingsWindow(self)

    def import_extension(self):
        """Copy the extension's records to the workbook."""
        path, folder = self.path(), self._letters_folder()

        def work():
            try:
                with open_store() as store:
                    report = sync.sync_store(path, store, folder)
            except StoreError as exc:
                self.say(f"Base de données inaccessible. {exc}")
                return
            for line in report.messages:
                self.say(line)
            self.say(f"Extension Firefox: {report.summary()}.")
        self._run("Import depuis l'extension", work, lambda _: self.reload())

    def _letters_folder(self) -> Path | None:
        d = Path(self.letters_dir.get())
        return d if d.is_dir() else None

    def _report_letters(self, path: Path, folder: Path):
        """Complete the workbook from the letters and print the report."""
        for line in workbook.apply_letters(path, folder):
            self.say(line)

    def import_csv(self):
        """Import a CSV of the extension or of another tracker."""
        f = filedialog.askopenfilename(title="Export CSV (extension ou autre outil de suivi)",
                                       filetypes=[("CSV", "*.csv"), ("Tous", "*.*")])
        if not f:
            return

        path, folder = self.path(), self._letters_folder()

        def work():
            if importers.is_records_file(Path(f)):
                # Written by the extension: full records, with every date.
                from .storage.csvfile import CSVStore
                report = sync.sync_store(path, CSVStore(Path(f)), folder)
                for line in report.messages:
                    self.say(line)
                self.say(f"CSV de l'extension: {report.summary()}.")
                return
            apps = importers.read_tracker_csv(Path(f))
            if folder is not None:
                # Letter dates replace the "saved on" dates of Job Tracker
                # before the rows are written, since merging never overwrites.
                n = workbook.prefer_letter_dates(apps, folder)
                if n:
                    self.say(f"{n} postulation(s) datée(s) d'après leur lettre de motivation.")
            self._merge(path, apps, "CSV")
            if folder is not None and path.exists():
                self._report_letters(path, folder)
        self._run("Import CSV", work, lambda _: self.reload())

    def scan_letters(self):
        """Complete the workbook from the cover letters."""
        if not self._ensure_workbook():
            return
        path, folder = self.path(), self._letters_folder()
        if folder is None:
            self.say(f"Dossier des lettres introuvable: {self.letters_dir.get()}")
            return
        self._run("Lettres de motivation", lambda: self._report_letters(path, folder),
                  lambda _: self.reload())

    def fetch_descriptions(self):
        """Fetch the missing descriptions from LinkedIn."""
        if not self.path().exists():
            return
        todo = [a for a in self.apps if a.source != EXAMPLE_SOURCE
                and not a.description and linkedin_job_id(a.url)]
        if not todo:
            self.say("Toutes les postulations LinkedIn ont déjà une description.")
            return
        path = self.path()

        def work():
            done = []
            for i, a in enumerate(todo, 1):
                ok = linkedin.enrich_from_linkedin(a)
                self.say(f"[{i}/{len(todo)}] {a.company or '?'} — {a.title or a.url}: "
                         + ("ok" if a.description else "pas de description (offre fermée ou connexion requise)"))
                if ok:
                    done.append(a)
            if done:
                workbook.update_rows(path, done, ("description", "company", "title", "address",
                                                 "activity", "rate"))
            self.say(f"{len(done)} description(s) enregistrée(s).")
        self._run("Descriptions LinkedIn", work, lambda _: self.reload())

    def generate(self):
        """Generate the PDF of the selected month and open it."""
        m = self.month.get()
        if not m:
            messagebox.showinfo(APP_NAME, "Aucun mois disponible: importez d'abord des postulations.")
            return
        template = form.find_template([self.path().parent])
        if not template:
            f = filedialog.askopenfilename(title="Formulaire 716.007 f vierge (PDF)", filetypes=[("PDF", "*.pdf")])
            if not f:
                return
            template = Path(f)
        if not self.name.get().strip() or not self.avs.get().strip():
            if not messagebox.askyesno(APP_NAME, "Nom ou No AVS vide. Générer quand même ?"):
                return
        params = {"name": self.name.get().strip(), "avs": self.avs.get().strip()}
        missing = [a for a in workbook.apps_for_month(self.apps, m) if not a.activity]
        if missing:
            self.say(f"Attention: {len(missing)} ligne(s) sans « Activité » (plein temps / temps partiel).")
        self._persist()

        apps, out, annex = self.apps, Path(self.outdir.get()), self.annex.get()

        def work():
            return form.generate_month_pdf(apps, params, m, out, template, annex)

        def done(files):
            for f in files:
                self.say(f"PDF créé: {f}")
            if files:
                open_path(files[0])
        self._run(f"PDF {m}", work, done)


class SettingsWindow(tk.Toplevel):
    """Choice of the storage back end, and link with Firefox."""

    #: Fields shown for each kind of back end, as (key, label, is a path).
    FIELDS = {
        "sqlite": [("sqlite_path", "Fichier", True)],
        "csv": [("csv_path", "Fichier", True)],
        "server": [("host", "Serveur", False), ("port", "Port", False),
                   ("database", "Base de données", False), ("user", "Utilisateur", False)],
    }

    def __init__(self, app: App):
        super().__init__(app)
        self.app = app
        self.title("Extension Firefox et base de données")
        self.transient(app)
        self.resizable(False, False)
        self.settings = config.store_settings()
        self.labels = {label: key for key, label in config.BACKENDS.items()}
        self.backend = tk.StringVar(value=config.BACKENDS[self.settings["backend"]])
        self.vars: dict[str, tk.Variable] = {}
        self.password = tk.StringVar()
        self.tls = tk.BooleanVar(value=bool(self.settings["tls"]))
        self._build()
        self._show_fields()

    def _build(self):
        pad = {"padx": 8, "pady": 5}
        db = ttk.LabelFrame(self, text="1 · Où enregistrer les postulations")
        db.pack(fill="x", padx=10, pady=8)
        ttk.Label(db, text="Type").grid(row=0, column=0, sticky="w", **pad)
        box = ttk.Combobox(db, textvariable=self.backend, state="readonly", width=30,
                           values=list(self.labels))
        box.grid(row=0, column=1, sticky="w", **pad)
        box.bind("<<ComboboxSelected>>", lambda _e: self._show_fields(changed=True))
        self.fields = ttk.Frame(db)
        self.fields.grid(row=1, column=0, columnspan=2, sticky="ew")
        self.result = ttk.Label(db, text="", wraplength=520, justify="left")
        self.result.grid(row=2, column=0, columnspan=2, sticky="w", **pad)
        buttons = ttk.Frame(db)
        buttons.grid(row=3, column=0, columnspan=2, sticky="e")
        ttk.Button(buttons, text="Tester", command=self.test).pack(side="left", **pad)
        ttk.Button(buttons, text="Tester et enregistrer",
                   command=lambda: self.test(save=True)).pack(side="left", **pad)

        fx = ttk.LabelFrame(self, text="2 · Relier Firefox")
        fx.pack(fill="x", padx=10, pady=8)
        ttk.Label(fx, justify="left", wraplength=520, text=(
            "Autorise l'extension « JobMarmot » à transmettre les annonces à cette application. "
            "À refaire si vous déplacez l'application.")).pack(anchor="w", **pad)
        row = ttk.Frame(fx)
        row.pack(fill="x")
        ttk.Button(row, text="Relier Firefox", command=self.link).pack(side="left", **pad)
        ttk.Button(row, text="Supprimer le lien", command=self.unlink).pack(side="left", **pad)
        self.link_lbl = ttk.Label(row)
        self.link_lbl.pack(side="left", **pad)
        self._show_link()
        ttk.Button(self, text="Fermer", command=self.destroy).pack(anchor="e", padx=10, pady=8)

    def _kind(self) -> str:
        return self.labels[self.backend.get()]

    def _show_fields(self, changed: bool = False):
        """Rebuild the entry fields for the selected back end."""
        for child in self.fields.winfo_children():
            child.destroy()
        pad = {"padx": 8, "pady": 3}
        kind = self._kind()
        if changed and kind in config.DEFAULT_PORTS:
            self.settings["port"] = config.DEFAULT_PORTS[kind]
        self.vars = {}
        rows = self.FIELDS.get(kind, self.FIELDS["server"])
        for r, (key, label, is_path) in enumerate(rows):
            var = tk.StringVar(value=str(self.settings[key]))
            self.vars[key] = var
            ttk.Label(self.fields, text=label, width=16).grid(row=r, column=0, sticky="w", **pad)
            ttk.Entry(self.fields, textvariable=var, width=52).grid(row=r, column=1, **pad)
            if is_path:
                ttk.Button(self.fields, text="…", width=3,
                           command=lambda v=var, k=kind: self._pick(v, k)).grid(row=r, column=2)
        if kind in config.DEFAULT_PORTS:
            r = len(rows)
            ttk.Label(self.fields, text="Mot de passe", width=16).grid(row=r, column=0,
                                                                       sticky="w", **pad)
            ttk.Entry(self.fields, textvariable=self.password, width=52,
                      show="•").grid(row=r, column=1, **pad)
            ttk.Checkbutton(self.fields, text="Connexion chiffrée (TLS) — recommandée si le "
                            "serveur n'est pas sur cet ordinateur",
                            variable=self.tls).grid(row=r + 1, column=1, sticky="w", **pad)
            ttk.Label(self.fields, text="Laissez le mot de passe vide pour garder celui déjà "
                      "enregistré.").grid(row=r + 2, column=1, sticky="w", **pad)

    def _pick(self, var: tk.StringVar, kind: str):
        ext, name = (".csv", "CSV") if kind == "csv" else (".sqlite3", "SQLite")
        current = Path(var.get())
        f = filedialog.asksaveasfilename(
            parent=self, title="Fichier des postulations", defaultextension=ext,
            initialdir=current.parent, initialfile=current.name,
            filetypes=[(name, f"*{ext}"), ("Tous", "*.*")], confirmoverwrite=False)
        if f:
            var.set(f)

    def _collect(self) -> dict:
        """The settings as typed. Raises ValueError for a port that is not a number."""
        s = {**self.settings, "backend": self._kind(), "tls": self.tls.get()}
        s.update({k: v.get().strip() for k, v in self.vars.items()})
        s["port"] = int(s["port"] or 0)
        return s

    def test(self, save: bool = False):
        """Open the store with the typed settings; keep them if *save*."""
        try:
            s = self._collect()
        except ValueError:
            self.result.configure(text="Le port doit être un nombre.")
            return
        self.result.configure(text="Connexion…")
        self.update_idletasks()
        try:
            with open_store(s, self.password.get() or None) as store:
                text = f"Connexion réussie. {store.label} · {len(store.list())} annonce(s)."
            if save:
                if self.password.get():
                    config.set_password(s, self.password.get())
                cfg = config.load_config()
                cfg["store"] = {k: s[k] for k in ("backend", "sqlite_path", "csv_path", "host",
                                                  "port", "database", "user", "tls")}
                config.save_config(cfg)
                self.settings = s
                text += " Réglages enregistrés."
                self.app.refresh_extension()
        except (StoreError, RuntimeError, OSError) as exc:
            text = f"Échec. {exc}"
        self.result.configure(text=text)

    def _show_link(self):
        self.link_lbl.configure(text="Firefox est relié." if firefox.is_registered()
                                else "Firefox n'est pas relié.")
        self.app.refresh_extension()

    def link(self):
        """Register the application with Firefox."""
        try:
            firefox.register()
        except OSError as exc:
            messagebox.showerror(APP_NAME, f"Impossible de relier Firefox: {exc}", parent=self)
        self._show_link()

    def unlink(self):
        """Remove the registration."""
        firefox.unregister()
        self._show_link()


def main() -> int:
    """Open the window; returns when it is closed."""
    App().mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
