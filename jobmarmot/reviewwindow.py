"""Window that lists what the Job-Room would ask for and the applications do not say."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from . import identifiers, jobroom, tables, theme
from .i18n import tr
from .models import EXAMPLE_SOURCE, Application
from .workbook import apps_for_month, months_available


class ReviewWindow(tk.Toplevel):
    """The applications of a month, or of all, with what they lack.

    Parameters
    ----------
    app : jobmarmot.gui.App
        The main window. It calls :meth:`refresh` each time its applications were read.
    """

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title(tr("Vérifier pour Job-Room"))
        self.geometry(f"{theme.px(self, 980)}x{min(theme.px(self, 560), self.winfo_screenheight() - 90)}")
        self.minsize(theme.px(self, 720), theme.px(self, 360))
        self.transient(app)
        self._rows: dict[str, Application] = {}
        self.month = tk.StringVar(value=app.month.get() or tr("Tous les mois"))
        self.only = tk.BooleanVar(value=True)
        self._build()
        self.refresh()
        self.bind("<Escape>", lambda _e: self.destroy())

    def _build(self):
        ttk.Label(self, justify="left", wraplength=theme.px(self, 940), text=tr(
            "« Obligatoire »: Job-Room n'enregistre pas la postulation sans cela. « Utile »: le "
            "formulaire a un champ pour cela. Double-cliquez sur une ligne pour la compléter.")
                  ).pack(anchor="w", padx=12, pady=(12, 4))
        line = ttk.Frame(self)
        line.pack(fill="x", padx=8, pady=4)
        ttk.Label(line, text=tr("Mois")).pack(side="left", padx=4)
        self.months = ttk.Combobox(line, textvariable=self.month, state="readonly", width=16)
        self.months.pack(side="left", padx=4)
        self.months.bind("<<ComboboxSelected>>", lambda _e: self.refresh())
        ttk.Checkbutton(line, text=tr("Seulement ce qui est incomplet"), variable=self.only,
                        command=self.refresh).pack(side="left", padx=12)

        # The buttons are placed before the table, so that it never pushes them out.
        foot = ttk.Frame(self)
        foot.pack(side="bottom", fill="x", padx=8, pady=8)
        self.edit_btn = ttk.Button(foot, text=tr("Compléter…"), style="Accent.TButton",
                                   command=self.edit)
        self.edit_btn.pack(side="left", padx=4)
        self.open_btn = ttk.Button(foot, text=tr("Ouvrir l'annonce"), command=self.open)
        self.open_btn.pack(side="left", padx=4)
        ttk.Button(foot, text=tr("Chercher sur les sites des employeurs"),
                   command=self.app.complete_records).pack(side="left", padx=4)
        ttk.Button(foot, text=tr("Fermer"), command=self.destroy).pack(side="right", padx=4)
        self.summary = ttk.Label(self, wraplength=theme.px(self, 940), justify="left")
        self.summary.pack(side="bottom", anchor="w", padx=12, pady=(4, 0))

        table = ttk.Frame(self)
        table.pack(fill="both", expand=True, padx=12)
        columns = {"date": (tr("Date"), 90), "company": (tr("Entreprise"), 170),
                   "title": (tr("Poste"), 210), "required": (tr("Obligatoire"), 220),
                   "advised": (tr("Utile"), 240)}
        self.tree = ttk.Treeview(table, columns=tuple(columns), show="headings",
                                 selectmode="browse")
        for key, (label, width) in columns.items():
            self.tree.heading(key, text=label, anchor="w")
            self.tree.column(key, width=theme.px(self, width), anchor="w",
                             stretch=key in ("title", "required", "advised"))
        self.sorter = tables.Sorter(self.tree, {"date": tables.by_day})
        bar = ttk.Scrollbar(table, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._show_choice())
        self.tree.bind("<Double-1>", lambda e: self.tree.identify_row(e.y) and self.edit())
        self.tree.bind("<Return>", lambda _e: self.edit())

    def refresh(self):
        """Read the applications of the main window again; the chosen line stays chosen."""
        apps, everything = self.app.apps, tr("Tous les mois")
        months = months_available(apps)
        self.months.configure(values=[everything, *months])
        if self.month.get() not in months:
            self.month.set(everything)
        if self.month.get() == everything:
            shown = sorted((a for a in apps if a.date and a.source != EXAMPLE_SOURCE),
                           key=lambda a: a.date, reverse=True)
        else:
            shown = apps_for_month(apps, self.month.get())
        chosen, before = self.app.jobroom_options(), self._chosen()
        self.tree.delete(*self.tree.get_children())
        self._rows.clear()
        blocked = links = 0
        for a in shown:
            required, advised = jobroom.gaps(a, chosen)
            blocked += bool(required)
            board = identifiers.is_job_board(a.url) and not a.post_url
            links += board
            if board and not a.ref:
                advised.append(tr("référence et lien de l'employeur"))
            if self.only.get() and not (required or advised):
                continue
            row = self.tree.insert("", "end", values=(
                f"{a.date:%d.%m.%Y}", a.company, a.title, ", ".join(required), ", ".join(advised)))
            self._rows[row] = a
            if before and a.key() == before.key():
                self.tree.selection_set(row)
        self.sorter.apply()
        text = tr("{n} postulation(s), dont {blocked} à compléter avant Job-Room.").format(
            n=len(shown), blocked=blocked)
        if links:
            text += " " + tr(
                "{n} n'ont que l'adresse d'un site d'emploi: ouvrez l'annonce, puis cliquez sur "
                "le bouton JobMarmot du navigateur, là et sur le site de l'employeur.").format(n=links)
        self.summary.configure(text=text)
        self._show_choice()

    def _chosen(self) -> Application | None:
        return next((self._rows[row] for row in self.tree.selection()), None)

    def _show_choice(self):
        a = self._chosen()
        self.edit_btn.state(["!disabled" if a else "disabled"])
        self.open_btn.state(["!disabled" if a and (a.post_url or a.url) else "disabled"])

    def edit(self):
        """Open the chosen application in the window where it is corrected."""
        if a := self._chosen():
            self.app.edit(a)

    def open(self):
        """Open the post of the chosen application in the browser."""
        if a := self._chosen():
            self.app.open_post(a)
