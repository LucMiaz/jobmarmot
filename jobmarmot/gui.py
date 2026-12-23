"""
Window of JobMarmot (Tkinter).

Workflow: bring in the applications recorded by the browser extension (or a
CSV of another tracker) -> complete them from the cover letters -> check the
rows in Excel -> generate the PDF of the month, or prepare it for the Job-Room.
"""

from __future__ import annotations

import contextlib
import datetime as dt
import os
import queue
import subprocess
import sys
import threading
import traceback
import webbrowser
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import (__version__, browsers, cantons, chromium, config, documents, firefox, form,
               importers, jobroom, linkedin, pdfforms, signature, sync, texts, update,
               workbook)
from .dialogs import MappingWindow, SignatureWindow
from .editor import STATUS_LABELS, EditWindow
from .models import (APP_NAME, EXAMPLE_SOURCE, KEY_TO_HEADER, ROWS_PER_FORM, Application,
                     change_status, linkedin_job_id, status_of)
from .storage import StoreError, open_store


def open_path(p: Path) -> None:
    """Open a file or folder with the system's default program."""
    if sys.platform.startswith("win"):
        os.startfile(p)  # noqa: S606 - exists on Windows only; the user's own file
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
        self.geometry("1080x740")
        self.minsize(960, 600)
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
        self.canton = tk.StringVar(value=cantons.label(self.cfg.get("canton", "")))
        self.document = tk.StringVar()
        self.sign = tk.BooleanVar(value=self.cfg.get("sign", False))
        self.apps: list[Application] = []
        self._row_apps: dict[str, Application] = {}  # by line of the table
        self._editors: dict[int, EditWindow] = {}  # by row of the workbook
        self._busy = False
        self._calls: queue.SimpleQueue = queue.SimpleQueue()
        self._build()
        self._drain()
        self.protocol("WM_DELETE_WINDOW", self.close)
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
        self.update_btn = ttk.Button(top, text="Mises à jour…", command=self.look_for_update)
        self.update_btn.grid(row=3, column=5, **pad)
        top.columnconfigure(1, weight=1)
        top.columnconfigure(3, weight=1)

        imp = ttk.LabelFrame(self, text="1 · Importer")
        imp.pack(fill="x", padx=10, pady=4)
        line = ttk.Frame(imp)
        line.pack(fill="x")
        ttk.Button(line, text="Synchroniser avec l'extension",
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

        box = ttk.LabelFrame(self, text="2 · Générer le document du mois")
        box.pack(fill="x", padx=10, pady=4)
        gen = ttk.Frame(box)
        gen.pack(fill="x")
        ttk.Label(gen, text="Mois").pack(side="left", **pad)
        self.month_box = ttk.Combobox(gen, textvariable=self.month, width=10, state="readonly")
        self.month_box.pack(side="left", **pad)
        self.month_box.bind("<<ComboboxSelected>>", lambda e: self.refresh_table())
        ttk.Label(gen, text="Canton").pack(side="left", **pad)
        canton_box = ttk.Combobox(gen, textvariable=self.canton, width=25, state="readonly",
                                  values=cantons.labels())
        canton_box.pack(side="left", **pad)
        canton_box.bind("<<ComboboxSelected>>", lambda _e: self.choose_canton())
        ttk.Label(gen, text="Document").pack(side="left", **pad)
        self.document_box = ttk.Combobox(gen, textvariable=self.document, state="readonly")
        self.document_box.pack(side="left", fill="x", expand=True, **pad)
        self.document_box.bind("<<ComboboxSelected>>", lambda _e: self._document_changed())
        forms = ttk.Menubutton(gen, text="Mes formulaires")
        forms.pack(side="left", **pad)
        self.forms_menu = tk.Menu(forms, tearoff=False, postcommand=self._fill_forms_menu)
        forms.configure(menu=self.forms_menu)

        gen = ttk.Frame(box)
        gen.pack(fill="x")
        ttk.Checkbutton(gen, text="Joindre les descriptions des postes", variable=self.annex,
                        command=self._persist).pack(side="left", **pad)
        ttk.Checkbutton(gen, text="Signer", variable=self.sign,
                        command=self._sign_changed).pack(side="left", **pad)
        ttk.Button(gen, text="Signature…",
                   command=lambda: SignatureWindow(self, self._signature_changed)).pack(side="left", **pad)
        ttk.Button(gen, text="Générer le PDF", command=self.generate).pack(side="left", **pad)
        ttk.Button(gen, text="Préparer Job-Room", command=self.prepare_jobroom).pack(side="left", **pad)
        self.count_lbl = ttk.Label(gen, text="")
        self.count_lbl.pack(side="right", **pad)

        line = ttk.Frame(self)
        line.pack(fill="x", padx=10, pady=(4, 0))
        ttk.Label(line, text="Postulation choisie").pack(side="left", padx=6)
        self.edit_btn = ttk.Button(line, text="Modifier…", command=self.edit_selected)
        self.edit_btn.pack(side="left", padx=2)
        self.open_btn = ttk.Button(line, text="Ouvrir l'annonce", command=self.open_link)
        self.open_btn.pack(side="left", padx=2)
        ttk.Label(line, text="Statut").pack(side="left", padx=(16, 4))
        self.status_btns = {}
        for status, label in STATUS_LABELS.items():
            self.status_btns[status] = ttk.Button(
                line, text=label, command=lambda s=status: self.set_status(s))
            self.status_btns[status].pack(side="left", padx=2)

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
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._show_choice())
        self.tree.bind("<Double-1>", lambda e: self.tree.identify_row(e.y) and self.edit_selected())
        self.tree.bind("<Return>", lambda _e: self.edit_selected())
        self.row_menu = tk.Menu(self, tearoff=False)
        # The right button is number 2 on macOS and 3 elsewhere.
        self.tree.bind("<Button-2>" if sys.platform == "darwin" else "<Button-3>", self._open_row_menu)

        self.log = tk.Text(self, height=7, wrap="word", state="disabled", font=("Consolas", 9))
        self.log.pack(fill="x", padx=10, pady=(4, 10))
        self.refresh_documents(self.cfg.get("document", "orp:fr"))

    # ------------------------------------------------------------- helpers
    def _post(self, call):
        """Have the window's own thread run *call*; safe from any thread."""
        self._calls.put(call)

    def _drain(self):
        """Run what the working thread posted, then look again in 50 ms.

        Tkinter may only be used from the thread that created the window.
        """
        try:
            while not self._calls.empty():
                self._calls.get()()
        finally:
            # Also after an error: without the next look, no message would
            # appear any more and the application would seem frozen.
            with contextlib.suppress(tk.TclError):  # the window was just closed
                self.after(50, self._drain)

    def report_callback_exception(self, exc, val, tb):
        """Show an unexpected error; Tkinter would print it where nobody sees it."""
        self.say(f"Erreur inattendue: {val or exc.__name__}")
        self.say("".join(traceback.format_exception(exc, val, tb, limit=-3)))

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
                        letters_dir=self.letters_dir.get(), auto_sync=self.auto_sync.get(),
                        canton=cantons.code_of(self.canton.get()), sign=self.sign.get(),
                        document=self.chosen().key)
        # Written elsewhere: by the settings window and by the search for updates.
        saved = config.load_config()
        self.cfg["store"] = saved.get("store", {})
        for key in ("check_updates", "last_check"):
            if key in saved:
                self.cfg[key] = saved[key]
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

    def _run(self, label: str, work, done=None, failed=None):
        """Run work() in a thread so the window stays responsive.

        Then call done(result), or failed() after an error, in the window's thread.
        Nothing happens while another step is running.
        """
        if self._busy:
            return
        self._busy = True
        self.config(cursor="watch")
        self.say(f"— {label}…")

        def error():
            if failed:
                self._post(failed)

        def target():
            try:
                res = work()
                if done:
                    self._post(lambda: done(res))
            except workbook.RowNotFound as exc:
                message = str(exc)  # exc itself is gone when the window shows it
                self.say(message)
                self._post(lambda: messagebox.showwarning(APP_NAME, message))
                error()
            except PermissionError:
                error()
                self.say("Le fichier Excel est ouvert ailleurs: fermez-le puis recommencez.")
                self._post(lambda: messagebox.showwarning(
                    APP_NAME, "Fermez le fichier Excel puis recommencez."))
            except Exception as exc:  # show everything to the user
                error()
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

    def selected(self) -> list[Application]:
        """The applications chosen in the table."""
        return [self._row_apps[i] for i in self.tree.selection()]

    def _show_choice(self):
        """Enable the buttons that make sense for the chosen rows."""
        chosen = self.selected()
        one = len(chosen) == 1
        self.edit_btn.state(["!disabled" if one else "disabled"])
        self.open_btn.state(["!disabled" if one and chosen[0].url else "disabled"])
        for status, button in self.status_btns.items():
            useful = any(status_of(a) != status for a in chosen)
            button.state(["!disabled" if useful else "disabled"])

    def _open_row_menu(self, event):
        """Offer the same actions at the row under the pointer."""
        row = self.tree.identify_row(event.y)
        if not row:
            return
        if row not in self.tree.selection():
            self.tree.selection_set(row)
            self._show_choice()  # the event of Tk only comes later
        menu = self.row_menu
        menu.delete(0, "end")

        def add(label, button, command):
            menu.add_command(label=label, command=command, state="disabled"
                             if button.instate(["disabled"]) else "normal")
        add("Modifier…", self.edit_btn, self.edit_selected)
        add("Ouvrir l'annonce", self.open_btn, self.open_link)
        menu.add_separator()
        for status, label in STATUS_LABELS.items():
            add(label, self.status_btns[status], lambda s=status: self.set_status(s))
        menu.tk_popup(event.x_root, event.y_root)

    def open_link(self):
        """Open the job post of the chosen row."""
        chosen = self.selected()
        if chosen and chosen[0].url:
            webbrowser.open(chosen[0].url)

    def edit_selected(self):
        """Open the chosen application in a window of its own."""
        chosen = self.selected()
        if len(chosen) != 1:
            return
        a = chosen[0]
        window = self._editors.get(a.row)
        if window and window.winfo_exists():
            window.lift()
            window.focus_set()
            return
        self._editors[a.row] = EditWindow(
            self, a, lambda changes, done, failed: self.save_edits([(a, changes)], done, failed))

    def set_status(self, status: str):
        """Give the chosen applications another status."""
        edits = [(a, change_status(a, status)) for a in self.selected() if status_of(a) != status]
        if any(w.winfo_exists() for a, _ in edits if (w := self._editors.get(a.row))):
            messagebox.showinfo(APP_NAME, "Cette postulation est ouverte dans une autre fenêtre. "
                                "Changez son statut là-bas, ou fermez-la d'abord.")
        elif edits:
            self.save_edits(edits)

    def save_edits(self, edits, done=None, failed=None):
        """Write changes in the workbook, then send them to the extension.

        Parameters
        ----------
        edits : list of (Application, dict)
            As for :func:`jobmarmot.workbook.save_edits`.
        done, failed : callable, optional
            Called without argument at the end.
        """
        if self._busy:
            # A synchronisation may be running: the change waits for its end.
            self.after(100, lambda: self.save_edits(edits, done, failed))
            return
        path = self.path()

        def finish(_result):
            for a, changes in edits:
                # A date that is erased or a status that is changed can be
                # restored from this line of the log.
                parts = [f"{KEY_TO_HEADER[k]} « {self._short(getattr(a, k))} » → « {self._short(v)} »"
                         for k, v in changes.items() if k != "at_status"]
                self.say(f"{a.company}: {', '.join(parts) or changes.get('at_status', '')}")
                if changes.get("date"):
                    self.month.set(changes["date"].strftime("%Y-%m"))
            if done:
                done()
            self._changed()
        self._run("Modification", lambda: workbook.save_edits(path, edits), finish, failed)

    @staticmethod
    def _short(value) -> str:
        text = value.strftime("%d.%m.%Y") if isinstance(value, dt.date) else str(value or "")
        text = " ".join(text.split())
        return text if len(text) <= 40 else text[:39] + "…"

    def _close_editors(self) -> bool:
        """Close the windows of applications; False if one holds changes to keep."""
        return all(window.close() for window in self._editors.values() if window.winfo_exists())

    def close(self):
        """Close the application, unless a window holds changes to keep."""
        if self._close_editors():
            self.destroy()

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
        """Show the applications of the selected month; the choice is kept."""
        chosen = {a.row for a in self.selected()}
        self.tree.delete(*self.tree.get_children())
        self._row_apps = {}
        rows = workbook.apps_for_month(self.apps, self.month.get()) if self.month.get() else []
        for a in rows:
            iid = self.tree.insert("", "end", values=(
                a.date.strftime("%d.%m.%Y"), a.company, a.title,
                (a.activity + (f" {a.rate}%" if a.rate else "")).strip(),
                "retirée" if status_of(a) == "withdrawn" else a.result,
                "oui" if a.description else "—"))
            self._row_apps[iid] = a
        self.tree.selection_set([i for i, a in self._row_apps.items() if a.row in chosen])
        if self.tree.selection():
            self.tree.see(self.tree.selection()[0])
        self._show_choice()
        n = len(rows)
        size = {"orp": ROWS_PER_FORM, "list": n}.get(self.chosen().kind) or next(
            (f.rows for f in pdfforms.saved_forms() if f.title == self.chosen().name), 0) or n
        forms = (n + size - 1) // size if n else 0
        self.count_lbl.configure(text=f"{n} postulation(s) · {forms} document(s)" if n else "")

    def _merge(self, path: Path, new_apps, origin):
        if not new_apps:
            self.say(f"Aucune postulation trouvée ({origin}).")
            return
        if not path.exists():
            workbook.create_workbook(path)
        added, updated = workbook.merge_into_workbook(path, new_apps)
        self.say(f"{origin}: {len(new_apps)} lue(s), {added} ajoutée(s), {updated} complétée(s).")

    def _first_load(self):
        try:
            browsers.link_at_start()
        except OSError as exc:
            self.say(f"Le navigateur n'a pas pu être relié: {exc}")
        self.reload()
        self.refresh_extension()
        if self.auto_sync.get() and browsers.is_registered():
            self.import_extension()
        self._daily_update_check()

    def refresh_extension(self):
        """Show in the window whether the browser can reach the application."""
        backend = config.BACKENDS[config.store_settings()["backend"]]
        self.ext_lbl.configure(text=f"Navigateur relié · {backend}" if browsers.is_registered()
                               else "Le navigateur n'est pas encore relié")

    def open_settings(self):
        """Open the settings of the storage and of the link with the browser."""
        SettingsWindow(self)

    def import_extension(self):
        """Bring the workbook and the extension's records to the same state."""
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
            self.say(f"Extension: {report.summary()}.")
        self._run("Synchronisation avec l'extension", work, lambda _: self.reload())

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
                report = sync.sync_store(path, CSVStore(Path(f)), folder, push=False)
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
        self._run("Import CSV", work, lambda _: self._changed())

    def _changed(self):
        """Show the new rows, and send them to the extension."""
        self.reload()
        if self.auto_sync.get() and browsers.is_registered():
            # Not at once: the step that changed the workbook is still running.
            self.after(200, self.import_extension)

    def scan_letters(self):
        """Complete the workbook from the cover letters."""
        if not self._ensure_workbook():
            return
        path, folder = self.path(), self._letters_folder()
        if folder is None:
            self.say(f"Dossier des lettres introuvable: {self.letters_dir.get()}")
            return
        self._run("Lettres de motivation", lambda: self._report_letters(path, folder),
                  lambda _: self._changed())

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

    # ----------------------------------------------------------- documents
    def chosen(self) -> documents.Document:
        """The document selected in the window."""
        return self._documents[self.document.get()]

    def refresh_documents(self, key: str = ""):
        """Update the list of documents and select the one with *key*."""
        key = key or self.chosen().key
        self._documents = {d.label: d for d in documents.available()}
        self.document_box["values"] = list(self._documents)
        # A form deleted since the last time gives way to the French one.
        labels = [label for label, d in self._documents.items() if d.key == key]
        self.document.set(labels[0] if labels else next(iter(self._documents)))

    def choose_canton(self):
        """Select the document used in the canton."""
        self.refresh_documents(documents.for_canton(cantons.code_of(self.canton.get())).key)
        self._document_changed()

    def _document_changed(self):
        self._persist()
        self.refresh_table()

    def _fill_forms_menu(self):
        """Offer what can be done now, each time the menu opens."""
        menu, chosen = self.forms_menu, self.chosen()
        menu.delete(0, "end")
        menu.add_command(label="Ajouter un formulaire PDF…", command=self.add_form)
        if chosen.kind == "custom":
            menu.add_command(label=f"Modifier « {chosen.name} »…", command=self.edit_form)
            menu.add_command(label=f"Supprimer « {chosen.name} »", command=self.delete_form)
        menu.add_separator()
        for lang in form.OFFICIAL_LANGUAGES[1:]:
            menu.add_command(label=f"Ajouter le 716.007 officiel en {texts.LANGUAGES[lang]}…",
                             command=lambda x=lang: self.add_official(x))

    def _map_form(self, source: Path, own=None):
        def saved(new):
            self.say(f"Formulaire enregistré: {new.title} ({len(new.entries)} champs).")
            self.refresh_documents(f"custom:{new.title}")
            self._document_changed()

        rows = workbook.apps_for_month(self.apps, self.month.get()) if self.month.get() else []
        person = {"name": self.name.get().strip(), "avs": self.avs.get().strip()}
        try:
            MappingWindow(self, source, open_path, saved, own, rows,
                          person if person["name"] else None)
        except ValueError as exc:
            messagebox.showwarning(APP_NAME, str(exc))

    def add_form(self):
        """Add a fillable PDF of the user's own."""
        f = filedialog.askopenfilename(title="Formulaire PDF à remplir", filetypes=[("PDF", "*.pdf")])
        if f:
            self._map_form(Path(f))

    def _own_form(self) -> pdfforms.CustomForm | None:
        return next((f for f in pdfforms.saved_forms() if f.title == self.chosen().name), None)

    def edit_form(self):
        """Change the entries of the selected form."""
        own = self._own_form()
        if own:
            self._map_form(own.path, own)

    def delete_form(self):
        """Forget the selected form."""
        own = self._own_form()
        if own and messagebox.askyesno(APP_NAME, f"Supprimer « {own.title} » de JobMarmot ?\n"
                                       "Votre fichier d'origine n'est pas touché."):
            pdfforms.delete(own)
            self.refresh_documents("orp:fr")
            self._document_changed()

    def add_official(self, lang: str) -> bool:
        """Add the official form of another language; returns whether it is there."""
        name = f"716.007 en {texts.LANGUAGES[lang]}"
        if not messagebox.askokcancel(APP_NAME, (
                f"Le formulaire {name} n'est pas fourni avec JobMarmot. Il suffit de l'ajouter "
                "une fois.\n\nLa page de l'assurance-chômage va s'ouvrir. Enregistrez-y le "
                "formulaire 716.007, puis choisissez ici le fichier enregistré.")):
            return False
        webbrowser.open(form.OFFICIAL_PAGES[lang])
        f = filedialog.askopenfilename(title=f"Formulaire {name}", filetypes=[("PDF", "*.pdf")])
        if not f:
            return False
        try:
            form.add_official(lang, Path(f))
        except (ValueError, OSError) as exc:
            messagebox.showwarning(APP_NAME, str(exc))
            return False
        self.say(f"Formulaire {name} ajouté.")
        return True

    def _sign_changed(self):
        if self.sign.get() and not signature.signature_path().exists():
            SignatureWindow(self, self._signature_changed)
        self._persist()

    def _signature_changed(self):
        self.sign.set(signature.signature_path().exists())
        self._persist()

    def generate(self):
        """Generate the PDF of the selected month and open it."""
        m, document = self.month.get(), self.chosen()
        if not m:
            messagebox.showinfo(APP_NAME, "Aucun mois disponible: importez d'abord des postulations.")
            return
        folder = [self.path().parent]
        if document.kind == "orp" and form.official_form(document.name, folder) is None \
                and not self.add_official(document.name):
            return
        if self.sign.get() and not signature.signature_path().exists():
            messagebox.showinfo(APP_NAME, "Enregistrez d'abord votre signature.")
            SignatureWindow(self, self._signature_changed)
            return
        params = {"name": self.name.get().strip(), "avs": self.avs.get().strip()}
        missing = [w for w, key in (("le nom", "name"), ("le No AVS", "avs"))
                   if not params[key] and (key == "name" or document.kind == "orp")]
        if missing and not messagebox.askyesno(
                APP_NAME, f"Il manque {' et '.join(missing)}. Générer quand même ?"):
            return
        blank = [a for a in workbook.apps_for_month(self.apps, m) if not a.activity]
        if blank:
            self.say(f"Attention: {len(blank)} ligne(s) sans « Activité » (plein temps / temps partiel).")
        self._persist()

        apps, out, annex, signed = self.apps, Path(self.outdir.get()), self.annex.get(), self.sign.get()

        def work():
            return documents.generate(document, apps, params, m, out, annex, signed, folder)

        def done(files):
            for f in files:
                self.say(f"PDF créé: {f}")
            if files:
                open_path(files[0])
        self._run(f"{document.label}, {m}", work, done)

    def prepare_jobroom(self):
        """Hand the selected month to the extension, for the site of the ORP."""
        if not self.month.get():
            messagebox.showinfo(APP_NAME, "Aucun mois disponible: importez d'abord des postulations.")
            return
        try:
            n = jobroom.prepare(self.apps, self.month.get())
        except (ValueError, OSError) as exc:
            messagebox.showwarning(APP_NAME, str(exc))
            return
        self.say(f"{n} postulation(s) de {self.month.get()} prêtes pour Job-Room. Dans le navigateur, "
                 "ouvrez job-room.ch, « Recherches d'emploi », le mois, puis « Saisir », et cliquez "
                 "sur le bouton JobMarmot.")
        if not browsers.is_registered():
            self.say("Attention: le navigateur n'est pas encore relié "
                     "(« Extension et base de données… »).")

    # ------------------------------------------------------------- updates
    def _daily_update_check(self):
        """Look for a new version at most once a day, without disturbing."""
        today = dt.date.today().isoformat()
        cfg = config.load_config()
        if not cfg.get("check_updates", True) or cfg.get("last_check") == today:
            return

        def work():
            try:
                release = update.latest()
            except update.UpdateError:
                return  # no network: tomorrow is soon enough
            cfg = config.load_config()
            cfg["last_check"] = today
            config.save_config(cfg)
            if update.is_newer(release):
                self.say(f"JobMarmot {release.version} est disponible: cliquez sur « Mettre à jour ».")
                self._post(lambda: self.update_btn.configure(text="Mettre à jour…"))
        threading.Thread(target=work, daemon=True).start()

    def look_for_update(self):
        """Look for a new version and offer to install it."""
        def work():
            try:
                return update.latest()
            except update.UpdateError as exc:
                return exc

        def done(found):
            if isinstance(found, update.UpdateError):
                self.say(str(found))
                messagebox.showwarning(APP_NAME, str(found))
            elif not update.is_newer(found):
                self.say(f"JobMarmot est à jour (version {__version__}).")
                messagebox.showinfo(APP_NAME, f"JobMarmot est à jour (version {__version__}).")
            elif not (update.installed() and update.installer_name(found)):
                if messagebox.askyesno(APP_NAME, f"La version {found.version} est disponible (vous avez "
                                       f"la {__version__}).\n\nOuvrir la page de téléchargement ?"):
                    webbrowser.open(found.page)
            elif messagebox.askyesno(APP_NAME, f"La version {found.version} est disponible (vous avez "
                                     f"la {__version__}).\n\nFermez le navigateur, puis répondez Oui: "
                                     "JobMarmot télécharge l'installateur, le vérifie et se ferme."):
                self._install(found)
        self._run("Recherche d'une nouvelle version", work, done)

    def _install(self, release: update.Release):
        """Download the new version, start its installer and close."""
        if not self._close_editors():
            return
        def work():
            try:
                return update.download(release)
            except update.UpdateError as exc:
                return exc

        def done(result):
            if isinstance(result, update.UpdateError):
                self.say(str(result))
                messagebox.showwarning(APP_NAME, str(result))
                return
            try:
                update.start_installer(result)
            except OSError as exc:
                messagebox.showwarning(APP_NAME, f"L'installateur n'a pas pu démarrer: {exc}")
                return
            self.destroy()
        # Not at once: the step that ends the search is still running.
        self.after(200, lambda: self._run(f"Téléchargement de la version {release.version}", work, done))


def _is_local(host: str) -> bool:
    """Whether *host* is this computer, so that nothing crosses a network."""
    return host.lower() in ("localhost", "::1") or host.startswith("127.")


class SettingsWindow(tk.Toplevel):
    """Choice of the storage back end, and link with the browser."""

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
        self.title("Extension et base de données")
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
        self.test_buttons = [
            ttk.Button(buttons, text="Tester", command=self.test),
            ttk.Button(buttons, text="Tester et enregistrer", command=lambda: self.test(save=True))]
        for button in self.test_buttons:
            button.pack(side="left", **pad)

        fx = ttk.LabelFrame(self, text="2 · Navigateur")
        fx.pack(fill="x", padx=10, pady=8)
        ttk.Label(fx, justify="left", wraplength=520, text=(
            "Autorise l'extension « JobMarmot » à transmettre les annonces à cette application. "
            "À refaire si vous déplacez l'application.")).pack(anchor="w", **pad)
        row = ttk.Frame(fx)
        row.pack(fill="x")
        ttk.Button(row, text="Relier le navigateur", command=self.link).pack(side="left", **pad)
        ttk.Button(row, text="Supprimer le lien", command=self.unlink).pack(side="left", **pad)
        if firefox.EXTENSION_FILE.exists():
            ttk.Button(row, text="Installer dans Firefox",
                       command=self.add_extension).pack(side="left", **pad)
        for browser in chromium.BROWSERS:
            if browser.page:
                ttk.Button(row, text=f"Installer dans {browser.name}",
                           command=lambda page=browser.page: webbrowser.open(page)).pack(
                               side="left", **pad)
        self.link_lbl = ttk.Label(row)
        self.link_lbl.pack(side="left", **pad)
        self._show_link()

        self.check_updates = tk.BooleanVar(value=config.load_config().get("check_updates", True))
        ttk.Checkbutton(self, text="Chercher une fois par jour si une nouvelle version est disponible "
                        "sur GitHub", variable=self.check_updates,
                        command=self._save_check).pack(anchor="w", padx=16, pady=4)
        ttk.Button(self, text="Fermer", command=self.destroy).pack(anchor="e", padx=10, pady=8)

    def _save_check(self):
        cfg = config.load_config()
        cfg["check_updates"] = self.check_updates.get()
        config.save_config(cfg)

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
            ttk.Label(self.fields, text=self._password_notice(), wraplength=420,
                      justify="left").grid(row=r + 2, column=1, sticky="w", **pad)

    @staticmethod
    def _password_notice() -> str:
        """Tell the user who else could read the password."""
        if config.PASSWORD_ENV in os.environ:
            return (f"Le mot de passe est lu dans la variable {config.PASSWORD_ENV}. Tous les "
                    "programmes lancés dans votre session peuvent la lire.")
        name, protected = config.password_store()
        keep = "Laissez le champ vide pour garder le mot de passe déjà enregistré. "
        if protected:
            return keep + (
                f"Il est gardé dans le {name}, pas dans les réglages de JobMarmot. Les autres "
                "utilisateurs de l'ordinateur ne peuvent pas le lire, mais un programme lancé dans "
                "votre session le peut. Utilisez donc un compte réservé à cette base.")
        return keep + "Attention: cet ordinateur n'a pas de gestionnaire de mots de passe protégé."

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
        """Open the store with the typed settings; keep them if *save*.

        The connection is made in a thread: a server that does not answer
        must not block the windows.
        """
        try:
            s = self._collect()
        except ValueError:
            self.result.configure(text="Le port doit être un nombre.")
            return
        # A password typed before the type was changed is not for a file.
        password = self.password.get() if s["backend"] in config.DEFAULT_PORTS else ""
        if save and password:
            name, protected = config.password_store()
            if not protected and not messagebox.askyesno(APP_NAME, (
                    "Cet ordinateur n'a pas de gestionnaire de mots de passe protégé "
                    f"({name}). D'autres programmes ou utilisateurs pourraient lire le mot de "
                    "passe.\n\nL'enregistrer quand même ?"), parent=self):
                return
        self.result.configure(text="Connexion…")
        for button in self.test_buttons:
            button.state(["disabled"])

        def work():
            saved = False
            try:
                with open_store(s, password or None) as store:
                    text = f"Connexion réussie. {store.label} · {len(store.list())} annonce(s)."
                if save:
                    if password:
                        config.set_password(s, password)
                    saved = True
            except (StoreError, RuntimeError) as exc:
                text = f"Échec. {exc}"
            except Exception as exc:  # noqa: BLE001 - whatever it is, the user must see it
                text = f"Échec. {type(exc).__name__}: {exc}"
                self.app.say(traceback.format_exc(limit=-3))
            self.app._post(lambda: self._tested(s, text, saved))
        threading.Thread(target=work, daemon=True).start()

    def _tested(self, s: dict, text: str, save: bool):
        """Show the result of :meth:`test`, and keep the settings if asked to."""
        if save:
            cfg = config.load_config()
            cfg["store"] = {k: s[k] for k in ("backend", "sqlite_path", "csv_path", "host",
                                              "port", "database", "user", "tls")}
            try:
                config.save_config(cfg)
            except OSError as exc:
                text = f"Échec. {exc}"
            else:
                text += " Réglages enregistrés."
                self.app.refresh_extension()
                # The applications already in the workbook go to the new storage.
                self.app.import_extension()
        if not self.winfo_exists():
            self.app.say(text)  # the window was closed meanwhile
            return
        if text.startswith("Connexion") and s["backend"] in config.DEFAULT_PORTS \
                and not s["tls"] and not _is_local(s["host"]):
            text += (" Attention: sans TLS, l'identité du serveur n'est pas vérifiée et la "
                     "connexion peut ne pas être chiffrée. Quelqu'un sur le réseau pourrait lire "
                     "les données ou le mot de passe.")
        if save and text.startswith("Connexion"):
            self.settings = s
        self.result.configure(text=text)
        for button in self.test_buttons:
            button.state(["!disabled"])

    def _show_link(self):
        self.link_lbl.configure(text="Le navigateur est relié." if browsers.is_registered()
                                else "Le navigateur n'est pas relié.")
        self.app.refresh_extension()

    def link(self):
        """Register the application with the browsers."""
        try:
            browsers.register()
        except OSError as exc:
            messagebox.showerror(APP_NAME, f"Impossible de relier le navigateur: {exc}", parent=self)
        self._show_link()

    def add_extension(self):
        """Open the shipped extension with Firefox."""
        try:
            firefox.open_extension()
        except OSError as exc:
            messagebox.showerror(APP_NAME, f"{exc}\n\nOuvrez ce fichier avec Firefox:\n"
                                 f"{firefox.EXTENSION_FILE}", parent=self)

    def unlink(self):
        """Remove the registration."""
        browsers.unregister()
        self._show_link()


def main() -> int:
    """Open the window; returns when it is closed."""
    App().mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
