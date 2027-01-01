"""
Page of the settings for the profile of the user, and for the opinion of an AI.

JobMarmot does not talk to an AI. The user opens the chat of their choice, where the extension
puts in the text, adds the files there, and brings the answer back.
"""

from __future__ import annotations

import datetime as dt
import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import chatbots, profiles, theme
from .config import exchange_dir
from .i18n import mark, tr
from .palettes import SECTIONS
from .settings import PAD, Page

#: Lists of a profile, for the user.
KIND_NAMES: dict[str, str] = {
    "roles": mark("Métiers"), "fields": mark("Domaines"), "skills": mark("Compétences"),
    "avoid": mark("À éviter")}


class ProfilePage(Page):
    """The profile, and the exchange with an AI. Each button acts at once."""

    TITLE = mark("Profil et comparaison")
    HELP = mark("JobMarmot compare les annonces avec votre profil: métiers, domaines, compétences, "
                "langues et diplôme. Il n'envoie rien lui-même.")
    SAVES = False
    #: Width of the texts. It keeps the window low enough for a laptop that enlarges by half.
    WIDTH = 790

    def build(self):
        self.body.columnconfigure(0, weight=1)
        self._build_choice()
        mine = self._box(1, tr("Votre profil"))
        self.profile_lbl = self._label(mine)
        self._label(mine, tr(
            "1. Ouvrez votre IA, ou copiez les instructions et collez-les vous-même."))
        cv_btn, _copy = self._buttons(mine, ("", self.open_for_profile),
                                      (tr("Copier les instructions"), self.copy_instructions))
        self._label(mine, tr(
            "2. Sur sa page, cliquez sur le bouton JobMarmot du navigateur: il insère les instructions. "
            "Ajoutez votre CV et si possible des lettres de motivation. Envoyez, puis répondez aux "
            "questions."))
        self._label(mine, tr("3. Copiez le profil qu'elle vous donne, ou enregistrez-le comme "
                             "fichier, puis rapportez-le ici."))
        # The last two act on the profile there is, see refresh().
        self.profile_btns = self._buttons(
            mine, (tr("Coller le profil"), lambda: self._paste(self.use_profile)),
            (tr("Choisir un fichier…"), lambda: self._pick(self.use_profile)),
            (tr("Ouvrir le profil"), self.open_profile),
            (tr("Supprimer le profil"), self.remove))[2:]
        self._label(mine, tr("Le fournisseur de l'IA voit vos documents. Le profil ne contient ni "
                             "votre nom ni vos employeurs.")).configure(font="SunValleyCaptionFont")
        self.by_profile = tk.BooleanVar(value=self.app.search.by_profile)
        ttk.Checkbutton(
            mine, variable=self.by_profile,
            text=tr("Montrer aussi les annonces sans mot cherché, si elles vont bien avec le profil"),
            command=lambda: self.app.show_by_profile(self.by_profile.get())).pack(anchor="w", **PAD)

        other = self._box(2, tr("Avis d'une IA"), tr(
            "JobMarmot ne compte que des mots. Une IA lit les annonces et juge mieux. Ouvrez-la "
            "de la même façon et ajoutez les quatre fichiers. Elle reçoit votre profil et la liste de "
            "vos postulations, sans contacts."))
        self.notes_lbl = self._label(other)
        self.ai_btns = self._buttons(
            other, ("", self.open_for_posts), (tr("Préparer les fichiers"), self.prepare),
            (tr("Coller la réponse"), lambda: self._paste(self.use_answer)),
            (tr("Choisir un fichier…"), lambda: self._pick(self.use_answer)))
        self.message = ttk.Label(self.body, justify="left", wraplength=theme.px(self, self.WIDTH))
        self.message.grid(row=3, column=0, sticky="w", **PAD)
        self.open_btns = (cv_btn, self.ai_btns[0])
        self.refresh()

    def _build_choice(self):
        """The chat to open, and an address of the user's own."""
        line = ttk.Frame(self.body)
        line.grid(row=0, column=0, sticky="w")
        ttk.Label(line, text=tr("Votre IA:")).pack(side="left", **PAD)
        self.bot_box = ttk.Combobox(line, state="readonly", width=16)
        self.bot_box.pack(side="left", **PAD)
        self.bot_box.bind("<<ComboboxSelected>>", lambda _e: self.choose_bot())
        self.remove_btn = ttk.Button(line, text=tr("Retirer"), command=self.remove_bot)
        self.remove_btn.pack(side="left", **PAD)
        ttk.Label(line, text=tr("Autre adresse:")).pack(side="left", padx=(18, 6), pady=4)
        self.address = tk.StringVar()
        entry = ttk.Entry(line, textvariable=self.address, width=20)
        entry.pack(side="left", **PAD)
        entry.bind("<Return>", lambda _e: self.add_bot())
        ttk.Button(line, text=tr("Ajouter"), command=self.add_bot).pack(side="left", **PAD)

    # ------------------------------------------------------------- widgets
    def _box(self, row: int, title: str, text: str = "") -> ttk.LabelFrame:
        box = theme.section(self.body, title, SECTIONS[row % len(SECTIONS)])
        box.grid(row=row, column=0, sticky="ew", padx=8, pady=6)
        if text:
            self._label(box, text)
        return box

    def _label(self, box: ttk.LabelFrame, text: str = "") -> ttk.Label:
        label = ttk.Label(box, text=text, justify="left", wraplength=theme.px(self, self.WIDTH))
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
        self.bots, bot = chatbots.known(self.app.cfg), chatbots.chosen(self.app.cfg)
        # Two addresses of one host would look the same.
        names = [b.name for b in self.bots]
        self.bot_box.configure(values=[b.name if names.count(b.name) == 1 else b.url
                                       for b in self.bots])
        self.bot_box.current(self.bots.index(bot))
        self.remove_btn.state(["disabled" if bot in chatbots.CHATBOTS else "!disabled"])
        for button in self.open_btns:
            button.configure(text=tr("Ouvrir {name}").format(name=bot.name))
        profile, notes = self.app.profile, self.app.notes
        if profile:
            parts = [f"{tr(KIND_NAMES[k])}: {len(getattr(profile, k))}" for k in KIND_NAMES]
            text = " · ".join(parts)
            try:
                text += " · " + dt.date.fromisoformat(profile.updated).strftime("%d.%m.%Y")
            except ValueError:
                pass  # written by an AI, which may have put anything there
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
    def choose_bot(self):
        """Open the chosen chat from now on."""
        self.app.choose_chatbot(self.bots[self.bot_box.current()])
        self.refresh()

    def add_bot(self):
        """Add the address typed by the user, and choose it."""
        try:
            bot = chatbots.from_url(self.address.get(), self.app.ai_desktop())
        except ValueError as exc:
            self._tell(str(exc), bad=True)
            return
        self.app.choose_chatbot(bot)
        self.address.set("")
        self._tell("")
        self.refresh()

    def remove_bot(self):
        """Forget the chosen address, which the user has added."""
        self.app.forget_chatbot(self.bots[self.bot_box.current()])
        self.refresh()

    def _open_chat(self, text: str, folder: Path | None = None, files: tuple[str, ...] = (),
                   answer: str = ""):
        """Open the chat with a text."""
        try:
            self._tell(self.app.open_chat(text, folder, files, answer=answer))
        except OSError as exc:
            self._tell(str(exc), bad=True)

    def open_for_profile(self):
        """Open the chat to make a profile. The user adds the documents there."""
        text = profiles.instructions("cv_to_profile")
        if not self.app.ai_desktop():
            self._open_chat(text)
            return
        # Too long for a link; there the instructions are a file.
        folder = exchange_dir(True) / "ai-profile"
        try:
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "INSTRUCTIONS.md").write_text(text, encoding="utf-8")
        except OSError as exc:
            self._tell(str(exc), bad=True)
            return
        self._open_chat(tr("Suivez les instructions du fichier INSTRUCTIONS.md pour faire mon profil. "
                           "J'ajoute mon CV et, si possible, des lettres de motivation."),
                        folder, answer="profile.json")

    def open_for_posts(self):
        """Open the chat to have the posts judged."""
        if not self._export():
            return
        text = tr("Suivez les instructions du fichier INSTRUCTIONS.md. Les trois autres fichiers sont "
                  "mon profil, les annonces à juger et mes postulations. Vérifiez chaque exigence des "
                  "annonces.")
        if not chatbots.chosen(self.app.cfg).takes_folder:
            text += " " + tr("Répondez avec le JSON demandé, dans un seul bloc de code.")
        self._open_chat(text, profiles.ai_folder(self.app.ai_desktop()), profiles.AI_FILES,
                        answer="matches.json")

    def copy_instructions(self):
        """Put the instructions that turn a CV into a profile on the clipboard."""
        self.clipboard_clear()
        self.clipboard_append(profiles.instructions("cv_to_profile"))
        self._tell(tr("Copié. Collez maintenant les instructions dans votre IA et joignez votre CV."))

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

    def open_profile(self):
        """Show a copy of the profile, which can be changed and taken back."""
        try:
            path = profiles.write_copy(self.app.profile)
        except OSError as exc:
            self._tell(str(exc), bad=True)
            return
        self.app.open_path(path)
        self._tell(tr("C'est une copie: {path}. Si vous la modifiez, enregistrez-la et reprenez-la "
                      "avec « Choisir un fichier… ».").format(path=path))

    def remove(self):
        """Delete the profile, after a question."""
        if messagebox.askyesno(tr("Votre profil"), tr("Supprimer le profil?"), parent=self):
            self.app.profile_changed(None)
            self._tell("")
            self.refresh()

    def _export(self) -> int:
        """Write the files for an AI; returns the number of posts, 0 after saying why not."""
        try:
            n = self.app.export_for_ai()
        except OSError as exc:
            self._tell(str(exc), bad=True)
            return 0
        if not n:
            self._tell(tr("Il n'y a pas d'annonce que l'IA n'ait pas déjà jugée."))
        return n

    def prepare(self):
        """Write the files for an AI and show them."""
        n = self._export()
        if not n:
            return
        self._tell(tr("{n} annonces préparées. Donnez les quatre fichiers du dossier à votre IA et "
                      "demandez-lui de suivre « INSTRUCTIONS.md ».").format(n=n))
        self.app.open_path(profiles.ai_folder(self.app.ai_desktop()))

    def use_answer(self, text: str):
        """Take over what the AI has answered."""
        self._tell(tr("L'IA a jugé {n} annonce(s).").format(n=self.app.use_ai_answer(text)))
