"""
Page of the settings for the profile of the user, and for the opinion of an AI.

JobMarmot does not talk to an AI. The user copies the instructions or takes the files to
the AI of their choice, and brings the answer back.
"""

from __future__ import annotations

import datetime as dt
import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import profiles, theme
from .i18n import mark, tr
from .settings import PAD, Page

#: Lists of a profile, for the user.
KIND_NAMES: dict[str, str] = {
    "roles": mark("Métiers"), "fields": mark("Domaines"), "skills": mark("Compétences"),
    "avoid": mark("À éviter")}


class ProfilePage(Page):
    """The profile, and the exchange with an AI. Each button acts at once."""

    TITLE = mark("Profil et comparaison")
    HELP = mark("JobMarmot compare les annonces avec votre profil: métiers, domaines, compétences, "
                "langues et diplôme. Une IA de votre choix le prépare d'après votre CV. JobMarmot "
                "n'envoie rien lui-même.")
    SAVES = False

    def build(self):
        self.body.columnconfigure(0, weight=1)
        mine = self._box(0, tr("Votre profil"), tr(
            "Copiez les instructions, collez-les dans votre IA avec votre CV, puis rapportez sa "
            "réponse ici. Le profil ne contient ni votre nom ni vos employeurs."))
        self.profile_lbl = self._label(mine)
        self._buttons(mine, (tr("Copier les instructions"), self.copy_instructions),
                      (tr("Coller le profil"), lambda: self._paste(self.use_profile)),
                      (tr("Choisir un fichier…"), lambda: self._pick(self.use_profile)))
        self.profile_btns = self._buttons(
            mine, (tr("Ouvrir le profil"), lambda: self.app.open_path(profiles.profile_path())),
            (tr("Supprimer le profil"), self.remove))
        self.by_profile = tk.BooleanVar(value=self.app.search.by_profile)
        ttk.Checkbutton(
            mine, variable=self.by_profile,
            text=tr("Montrer aussi les annonces sans mot cherché, si elles vont bien avec le profil"),
            command=lambda: self.app.show_by_profile(self.by_profile.get())).pack(anchor="w", **PAD)

        other = self._box(1, tr("Avis d'une IA"), tr(
            "JobMarmot ne compte que des mots. Une IA lit les annonces et juge mieux. Préparez "
            "les fichiers, donnez-les tous à votre IA, puis rapportez sa réponse. Le fournisseur "
            "de l'IA reçoit alors votre profil et la liste de vos postulations, sans contacts."))
        self.notes_lbl = self._label(other)
        self.ai_btns = self._buttons(
            other, (tr("Préparer les fichiers"), self.prepare),
            (tr("Coller la réponse"), lambda: self._paste(self.use_answer)),
            (tr("Choisir un fichier…"), lambda: self._pick(self.use_answer)))
        self.message = ttk.Label(self.body, justify="left", wraplength=theme.px(self, 600))
        self.message.grid(row=2, column=0, sticky="w", **PAD)
        self.refresh()

    # ------------------------------------------------------------- widgets
    def _box(self, row: int, title: str, text: str) -> ttk.LabelFrame:
        box = ttk.LabelFrame(self.body, text=title)
        box.grid(row=row, column=0, sticky="ew", padx=8, pady=6)
        self._label(box, text)
        return box

    def _label(self, box: ttk.LabelFrame, text: str = "") -> ttk.Label:
        label = ttk.Label(box, text=text, justify="left", wraplength=theme.px(self, 580))
        label.pack(anchor="w", **PAD)
        return label

    @staticmethod
    def _buttons(box: ttk.LabelFrame, *buttons: tuple[str, Callable]) -> list[ttk.Button]:
        line = ttk.Frame(box)
        line.pack(anchor="w")
        made = [ttk.Button(line, text=text, command=command) for text, command in buttons]
        for button in made:
            button.pack(side="left", **PAD)
        return made

    def refresh(self):
        """Say what there is, and offer what can be done."""
        profile, notes = self.app.profile, self.app.notes
        if profile:
            parts = [f"{tr(KIND_NAMES[k])}: {len(getattr(profile, k))}" for k in KIND_NAMES]
            text = " · ".join(parts)
            try:
                text += " · " + dt.date.fromisoformat(profile.updated).strftime("%d.%m.%Y")
            except ValueError:
                pass  # written by an AI, which may have put anything there
        elif profiles.profile_path().exists():
            text = tr("Le fichier du profil ne peut pas être lu.")
        else:
            text = tr("Pas encore de profil.")
        self.profile_lbl.configure(text=text, font="SunValleyBodyStrongFont")
        self.notes_lbl.configure(font="SunValleyBodyStrongFont", text=tr(
            "Annonces jugées: {n}").format(n=len(notes)))
        for button in (*self.profile_btns, *self.ai_btns):
            button.state(["!disabled" if profile else "disabled"])

    def _tell(self, text: str, bad: bool = False):
        self.message.configure(text=text, foreground=theme.colour(
            self, "error" if bad else "text"))

    # ------------------------------------------------------------- actions
    def copy_instructions(self):
        """Put the instructions that turn a CV into a profile on the clipboard."""
        self.clipboard_clear()
        self.clipboard_append(profiles.instructions("cv_to_profile"))
        self._tell(tr("Copié. Collez les instructions dans votre IA et joignez votre CV."))

    def _paste(self, use: Callable[[str], None]):
        try:
            text = self.clipboard_get()
        except tk.TclError:
            text = ""  # empty, or a picture
        self._use(use, text)

    def _pick(self, use: Callable[[str], None]):
        name = filedialog.askopenfilename(
            parent=self, title=tr("Choisir un fichier…"),
            filetypes=[("JSON", "*.json"), (tr("Tous"), "*.*")])
        if not name:
            return
        try:
            text = Path(name).read_text(encoding="utf-8-sig")
        except (OSError, ValueError) as exc:
            self._tell(str(exc), bad=True)
            return
        self._use(use, text)

    def _use(self, use: Callable[[str], None], text: str):
        try:
            # They hold an example, which would be taken for the answer.
            if any("".join(text.split()) == "".join(profiles.instructions(name).split())
                   for name in ("cv_to_profile", "match_jobs")):
                raise ValueError(tr("Ce sont les instructions, et non la réponse de l'IA."))
            use(text)
        except (OSError, ValueError) as exc:
            self._tell(str(exc), bad=True)
        self.refresh()

    def use_profile(self, text: str):
        """Take over a profile, in place of the one there is."""
        profile = profiles.Profile.from_text(text)
        if self.app.profile and not messagebox.askyesno(
                tr("Votre profil"), tr("Remplacer le profil actuel?"), parent=self):
            return
        self.app.profile_changed(profile)
        self._tell(tr("Le profil est enregistré."))

    def remove(self):
        """Delete the profile, after a question."""
        if messagebox.askyesno(tr("Votre profil"), tr("Supprimer le profil?"), parent=self):
            self.app.profile_changed(None)
            self._tell("")
            self.refresh()

    def prepare(self):
        """Write the files for an AI and show them."""
        try:
            n = self.app.export_for_ai()
        except OSError as exc:
            self._tell(str(exc), bad=True)
            return
        if not n:
            self._tell(tr("Il n'y a pas d'annonce que l'IA n'ait pas déjà jugée."))
            return
        self._tell(tr("{n} annonces préparées. Donnez les quatre fichiers du dossier à votre IA et "
                      "demandez-lui de suivre « INSTRUCTIONS.md ».").format(n=n))
        self.app.open_path(profiles.ai_folder())

    def use_answer(self, text: str):
        """Take over what the AI has answered."""
        self._tell(tr("L'IA a jugé {n} annonce(s).").format(n=self.app.use_ai_answer(text)))
