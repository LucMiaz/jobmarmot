"""Window with the texts of one application: cover letter, e-mail, answers to a form."""

from __future__ import annotations

import datetime as dt
import tkinter as tk
from dataclasses import replace
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import dossier, theme
from .i18n import mark, tr
from .models import APP_NAME

#: Where a text comes from, if not from a file.
ORIGINS = {"ai": mark("IA"), "user": mark("écrit ici"), "file": ""}


class DossierWindow(tk.Toplevel):
    """The texts stored with an application or a post, to read, correct and add to.

    What is typed is kept when another text is chosen and when the window is closed.

    Parameters
    ----------
    app : jobmarmot.gui.App
        The main window, which holds the texts.
    title : str
        Employer and title of the post.
    names : set of str
        From :func:`jobmarmot.dossier.references`.
    key : str
        The one under which new texts are stored.
    """

    def __init__(self, app, title: str, names: set[str], key: str):
        super().__init__(app)
        self.app, self.names, self.key = app, names | {key}, key
        self.title(f"{tr('Textes du dossier')}: {title}"[:110])
        self.geometry(f"{theme.px(self, 860)}x{min(theme.px(self, 620), self.winfo_screenheight() - 90)}")
        self.minsize(theme.px(self, 660), theme.px(self, 400))
        self.transient(app)
        self.kind = tk.StringVar()
        self._shown: dossier.StoredText | None = None
        self._rows: dict[str, dossier.StoredText] = {}
        self._build()
        self.refresh()
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda _e: self.close())
        self.bind("<Control-s>", lambda _e: self.keep())

    def _build(self):
        pad = {"padx": 4, "pady": 4}
        ttk.Label(self, justify="left", wraplength=theme.px(self, 820), text=tr(
            "JobMarmot garde ici une copie du texte, sans les adresses. Elle reste même si le "
            "fichier est modifié ou effacé.")).pack(anchor="w", padx=10, pady=(10, 2))
        foot = ttk.Frame(self)
        foot.pack(side="bottom", fill="x", padx=8, pady=8)
        ttk.Button(foot, text=tr("Ajouter un fichier…"), command=self.add_file).pack(
            side="left", **pad)
        ttk.Button(foot, text=tr("Nouveau texte"), command=self.add_text).pack(side="left", **pad)
        self.delete_btn = ttk.Button(foot, text=tr("Supprimer"), command=self.delete)
        self.delete_btn.pack(side="left", **pad)
        ttk.Button(foot, text=tr("Fermer"), style="Accent.TButton", command=self.close).pack(
            side="right", **pad)
        self.tree = ttk.Treeview(self, columns=("kind", "source", "saved"), show="headings",
                                 height=4, selectmode="browse")
        for name, label, width in (("kind", tr("Type"), 190), ("source", tr("Source"), 400),
                                   ("saved", tr("Enregistré le"), 110)):
            self.tree.heading(name, text=label)
            self.tree.column(name, width=theme.px(self, width), stretch=name == "source")
        self.tree.pack(fill="x", padx=10, pady=4)
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._chosen())
        line = ttk.Frame(self)
        line.pack(fill="x", padx=8)
        ttk.Label(line, text=tr("Type")).pack(side="left", **pad)
        self.kind_box = ttk.Combobox(line, textvariable=self.kind, state="readonly", width=26,
                                     values=[tr(name) for name in dossier.KINDS.values()])
        self.kind_box.pack(side="left", **pad)
        frame = ttk.Frame(self)
        frame.pack(fill="both", expand=True, padx=10, pady=4)
        self.text = tk.Text(frame, wrap="word", undo=True, relief="flat", height=8, padx=8, pady=6,
                            font="SunValleyBodyFont")
        bar = ttk.Scrollbar(frame, orient="vertical", command=self.text.yview)
        self.text.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.text.pack(side="left", fill="both", expand=True)

    # ------------------------------------------------------------- content
    def refresh(self, choose: str = ""):
        """Show the texts as they are stored now.

        Parameters
        ----------
        choose : str, optional
            The ``uid`` of the one to show; by default the same as before.
        """
        choose = choose or (self._shown.uid if self._shown else "")
        self.tree.delete(*self.tree.get_children())
        self._rows = {}
        for d in self.app.dossier.of(self.names):
            day = dt.date.fromisoformat(d.saved).strftime("%d.%m.%Y") if d.saved else ""
            self.tree.insert("", "end", iid=d.uid, values=(
                tr(dossier.KINDS[d.kind]), d.source or tr(ORIGINS.get(d.origin, "")), day))
            self._rows[d.uid] = d
        row = choose if choose in self._rows else next(iter(self._rows), None)
        self._show(self._rows.get(row))
        if row:
            self.tree.selection_set(row)

    def _show(self, document: dossier.StoredText | None):
        self._shown = document
        state = "normal" if document else "disabled"
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("1.0", document.text if document else tr(
            "Aucun texte pour l'instant. Ajoutez le fichier de votre lettre (Word, PDF ou LaTeX), "
            "ou collez un texte avec « Nouveau texte »."))
        self.text.edit_reset()
        self.text.configure(state=state)
        self.kind.set(tr(dossier.KINDS[document.kind]) if document else "")
        self.kind_box.configure(state="readonly" if document else "disabled")
        self.delete_btn.state(["!disabled" if document else "disabled"])

    def _chosen(self):
        rows = self.tree.selection()
        if rows and (not self._shown or rows[0] != self._shown.uid) and rows[0] in self._rows:
            self.keep()
            self.refresh(rows[0])

    # ------------------------------------------------------------- actions
    def keep(self):
        """Store what was typed in the text shown, if it was changed."""
        old = self._shown
        if not old:
            return
        text = self.text.get("1.0", "end").strip()
        kind = next(k for k, name in dossier.KINDS.items() if tr(name) == self.kind.get())
        if (text, kind) == (old.text, old.kind):
            return
        if not text:
            self.app.dossier.remove(old)
            self._shown = None
            self.refresh()
        else:
            self._shown = replace(old, text=text[:dossier.LONGEST], kind=kind, origin="user",
                                  saved=dt.date.today().isoformat())
            self.app.dossier.put(self._shown, self.names)
            if old.uid in self._rows:
                self._rows[old.uid] = self._shown
                self.tree.set(old.uid, "kind", tr(dossier.KINDS[kind]))
            else:
                self.refresh()
        self.app.texts_changed(self)

    def add_file(self):
        """Read the text of a file the user chooses."""
        folder = Path(self.app.letters_dir.get())
        name = filedialog.askopenfilename(
            parent=self, title=tr("Lettre ou autre document"),
            initialdir=folder if folder.is_dir() else None,
            filetypes=[(tr("Documents"), " ".join(f"*{s}" for s in dossier.SUFFIXES)),
                       (tr("Tous"), "*.*")])
        if not name:
            return
        self.keep()
        path = Path(name)
        # The name tells a CV; everything else is most often the letter.
        words = path.stem.lower().replace("-", "_").replace(" ", "_").split("_")
        kind = "cv" if {"cv", "lebenslauf", "curriculum"} & set(words) else "letter"
        try:
            text = dossier.read_file(path, kind)
        except ValueError as exc:
            messagebox.showerror(APP_NAME, str(exc), parent=self)
            return
        # The user asked for it, so it also replaces a text that was corrected or deleted.
        for d in self.app.dossier.of(self.names, deleted=True):
            if d.source == path.name:
                self.app.dossier.documents.pop(d.uid)
        new = dossier.new_document(self.key, kind, text, path.name, "file")
        self.app.dossier.put(new, self.names)
        self.refresh(new.uid)
        self.app.texts_changed(self)

    def add_text(self):
        """Begin an empty text; it is stored once something is written."""
        self.keep()
        self.refresh()
        self.tree.selection_set(())
        self._show(dossier.new_document(self.key, "letter" if not self._rows else "other", ""))
        self.text.focus_set()

    def delete(self):
        """Delete the text shown, after a question."""
        old = self._shown
        if not old:
            return
        if old.uid in self._rows and not messagebox.askyesno(APP_NAME, tr(
                "Supprimer cette copie du texte ? Le fichier d'origine n'est pas touché."),
                parent=self):
            return
        self.app.dossier.remove(old)
        self._shown = None
        self.refresh()
        self.app.texts_changed(self)

    def close(self):
        """Keep what was typed, and close the window."""
        self.keep()
        self.destroy()
