"""The page that gives the kept posts to an AI, to adapt a cover letter to each."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

from . import chatbots, coverletters, dossier, i18n, posts, tables, theme
from .i18n import mark, tr
from .settings import PAD, Page


class LettersPage(Page):
    """Choose among the posts kept, and hand them over. Each button acts at once."""

    TITLE = mark("Lettres pour les annonces gardées")
    HELP = mark("Une IA de votre choix adapte votre lettre de motivation à chaque annonce cochée. "
                "JobMarmot prépare les annonces et les instructions. Vous ajoutez votre lettre, "
                "relisez le résultat et envoyez vous-même.")
    SAVES = False

    def build(self):
        self.body.rowconfigure(0, weight=1)
        self.body.columnconfigure(0, weight=1)
        self.found: dict[str, posts.Match] = {}
        self.wanted: set[str] = set()  # lines ticked
        self.tree = ttk.Treeview(self.body, columns=("on", "title", "company", "closes"),
                                 show="headings", height=9, selectmode="browse")
        for key, label, width in (("on", "✓", 40), ("title", tr("Poste"), 300),
                                  ("company", tr("Entreprise"), 220),
                                  ("closes", tr("Jusqu'au"), 100)):
            self.tree.heading(key, text=label)
            self.tree.column(key, width=theme.px(self, width), stretch=key in ("title", "company"),
                             anchor="center" if key == "on" else "w")
        self.tree.heading("on", command=self.toggle_all)
        self.sorter = tables.Sorter(self.tree, {"closes": tables.by_day}, skip=("on",))
        bar = ttk.Scrollbar(self.body, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=bar.set)
        self.tree.grid(row=0, column=0, sticky="nsew", padx=(8, 0), pady=5)
        bar.grid(row=0, column=1, sticky="ns", padx=(0, 8), pady=5)
        self.tree.bind("<Button-1>", self._clicked)
        self.tree.bind("<space>", lambda _e: self.toggle(*self.tree.selection()))
        line = ttk.Frame(self.body)
        line.grid(row=1, column=0, columnspan=2, sticky="w")
        self.open_btn = ttk.Button(line, style="Accent.TButton", command=self.open_chat, text=tr(
            "Ouvrir {name}").format(name=chatbots.chosen(self.app.cfg).name))
        self.files_btn = ttk.Button(line, text=tr("Préparer les fichiers"), command=self.show_files)
        self.all_btn = ttk.Button(line, text=tr("Tout cocher ou décocher"),
                                  command=self.toggle_all)
        self.take_btn = ttk.Button(line, text=tr("Reprendre les textes…"), command=self.take_texts)
        for button in (self.open_btn, self.files_btn, self.all_btn, self.take_btn):
            button.pack(side="left", **PAD)
        self._label(2, tr("L'IA reçoit les annonces cochées et votre profil, sans votre nom. Elle voit "
                          "aussi la lettre et le CV que vous ajoutez. Vous choisissez l'IA sous "
                          "« Profil et comparaison… ».")).configure(font="SunValleyCaptionFont")
        self.message = self._label(3)
        self._fill()

    def _label(self, row: int, text: str = "") -> ttk.Label:
        label = ttk.Label(self.body, text=text, justify="left", wraplength=theme.px(self, 660))
        label.grid(row=row, column=0, columnspan=2, sticky="w", **PAD)
        return label

    def _fill(self):
        for hit in coverletters.by_deadline(
                [*self.app.chosen_posts("preparing"), *self.app.chosen_posts("kept")]):
            closes = posts.shown_deadline(hit.post)
            row = self.tree.insert("", "end", values=(
                "✓", hit.version.title, hit.version.company,
                closes.strftime("%d.%m.%Y") if closes else ""))
            self.found[row] = hit
        self.sorter.apply()
        self.wanted = set(self.found)
        self._enable()
        if not self.found:
            self._tell(tr("Vous n'avez pas encore gardé d'annonce. Cliquez sur « Garder » dans "
                          "l'onglet des annonces trouvées."))

    def _enable(self):
        for button in (self.open_btn, self.files_btn):
            button.state(["!disabled" if self.wanted else "disabled"])
        self.all_btn.state(["!disabled" if self.found else "disabled"])

    def _tell(self, text: str, bad: bool = False):
        self.message.configure(text=text, foreground=theme.colour(
            self, "error" if bad else "text"))

    # ------------------------------------------------------------- actions
    def _clicked(self, event):
        row = self.tree.identify_row(event.y)
        if row and self.tree.identify_column(event.x) == "#1":
            self.toggle(row)

    def toggle(self, *rows: str):
        """Tick these lines, or untick them."""
        for row in rows:
            self.wanted ^= {row}
            self.tree.set(row, "on", "✓" if row in self.wanted else "")
        self._enable()

    def toggle_all(self):
        """Tick every line, or none if all were ticked."""
        self.toggle(*(self.found.keys() - self.wanted or self.wanted))

    def take_texts(self):
        """Take over the texts from the clipboard, or from the file that the AI has given."""
        try:
            text = self.clipboard_get()
        except tk.TclError:  # empty, or a picture
            text = ""
        if dossier.ANSWER_FORMAT not in text:
            name = filedialog.askopenfilename(
                parent=self, title=tr("Fichier {name} de l'IA").format(name=dossier.ANSWER),
                filetypes=[("JSON", "*.json"), (tr("Tous"), "*.*")])
            if not name:
                return
            try:
                text = Path(name).read_text(encoding="utf-8-sig")
            except (OSError, ValueError) as exc:
                self._tell(str(exc), bad=True)
                return
        try:
            self._tell(tr("{n} texte(s) de l'IA gardé(s) avec les annonces.").format(
                n=self.app.use_ai_texts(text)))
        except ValueError as exc:
            self._tell(str(exc), bad=True)

    def _export(self) -> tuple[Path, list[str]] | None:
        """Write the files; None after saying why it failed."""
        try:
            return coverletters.export([self.found[row] for row in self.wanted], self.app.profile,
                                       self.app.notes, i18n.current(), self.app.ai_desktop())
        except OSError as exc:
            self._tell(str(exc), bad=True)
            return None

    def show_files(self):
        """Write the files and open their folder."""
        made = self._export()
        if made:
            self._tell(tr("{n} annonce(s) préparée(s). Donnez à votre IA les fichiers du dossier et votre "
                          "lettre de motivation, et demandez-lui de suivre « INSTRUCTIONS.md ».").format(
                              n=len(self.wanted)))
            self.app.open_path(made[0])

    def open_chat(self):
        """Write the files and open the chat, with a text that waits for the extension."""
        made = self._export()
        if not made:
            return
        try:
            self._tell(self.app.open_chat(tr(
                "Suivez les instructions du fichier INSTRUCTIONS.md pour adapter ma lettre de "
                "motivation à chaque annonce de kept_posts.json. Vérifiez d'abord les exigences de "
                "l'annonce. J'ajoute ma lettre et, si possible, mon CV."), *made, letter=True,
                answer=dossier.ANSWER))
        except OSError as exc:
            self._tell(str(exc), bad=True)
