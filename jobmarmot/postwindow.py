"""
Tab of the main window with the job posts found.

The posts come from :mod:`jobmarmot.sources` and are compared in :mod:`jobmarmot.posts`.
The tab shows four lists: those to look at, those kept, those whose application is being prepared,
and those dismissed. A fifth one holds them all and says what was decided, so that a wrong decision is found and changed. With a profile
(:mod:`jobmarmot.profiles`) the tab also says how well each post fits.
"""

from __future__ import annotations

import datetime as dt
import tkinter as tk
import webbrowser
from tkinter import ttk
from urllib.parse import urlsplit

from . import headings, posts, profiles, tables, theme
from .i18n import mark, tr
from .letterpage import LettersPage
from .models import canonical_uid
from .profilepage import KIND_NAMES, ProfilePage
from .searchpages import SearchPage

#: Lists of the window: key → label with the number of posts.
VIEWS: dict[str, str] = {"new": mark("À voir ({n})"), "kept": mark("Gardées ({n})"),
                         "preparing": mark("En préparation ({n})"),
                         "dismissed": mark("Écartées ({n})"), "all": mark("Toutes ({n})")}
#: What the list of all posts says of each; the keys are those of the other lists.
DECISIONS: dict[str, str] = {"new": mark("À voir"), "kept": mark("Gardée"),
                             "preparing": mark("En préparation"),
                             "dismissed": mark("Écartée")}


def _verdict(score: int) -> str:
    """The colour that goes with how well a post fits."""
    return "good" if score >= profiles.GOOD else "warn" if score >= profiles.RELATED else ""


class PostsPanel(ttk.Frame):
    """The posts found, with their text and what to do with them.

    Parameters
    ----------
    parent : tkinter.Misc
        The notebook that holds the tab.
    app : jobmarmot.gui.App
        The main window, which holds the posts and the applications.
    """

    def __init__(self, parent: tk.Misc, app):
        super().__init__(parent)
        self.app = app
        self.view = tk.StringVar(value="new")
        self._rows: dict[str, posts.Match] = {}
        self._decided: dict[str, str] = {}  # row → key of DECISIONS
        self._shown: set[str] = set()  # keys listed since the tab was opened
        self._build()
        self.bind("<<ThemeChanged>>", lambda _e: self._colour())

    # ------------------------------------------------------------------ UI
    def _build(self):
        pad = {"padx": 4, "pady": 4}
        top = ttk.Frame(self)
        top.pack(fill="x", padx=6, pady=(6, 0))
        self.tabs = {}
        for key in VIEWS:
            self.tabs[key] = ttk.Radiobutton(top, variable=self.view, value=key,
                                             style="Toggle.TButton", command=self.refresh)
            self.tabs[key].pack(side="left", **pad)
        self.search_btn = ttk.Button(top, text=tr("Chercher maintenant"),
                                     command=self.app.search_posts)
        self.search_btn.pack(side="right", **pad)
        ttk.Button(top, text=tr("Critères") + "…",
                   command=lambda: self.app.open_settings(SearchPage)).pack(side="right", **pad)

        ttk.Button(top, text=tr("Profil") + "…",
                   command=lambda: self.app.open_settings(ProfilePage)).pack(side="right", **pad)

        self.status = ttk.Label(self, font="SunValleyCaptionFont", style="Muted.TLabel")
        self.status.pack(side="bottom", anchor="w", padx=10, pady=(0, 4))
        # The buttons are placed before the lists, which take the free space.
        foot = ttk.Frame(self)
        foot.pack(side="bottom", fill="x", padx=6, pady=2)
        self.buttons = {}
        for name, label, command in (
                ("keep", tr("Garder"), lambda: self._decide(self.app.box.keep)),
                ("prepare", tr("Préparer"),
                 lambda: self._decide(self.app.box.prepare)),
                ("dismiss", tr("Écarter"), lambda: self._decide(self.app.box.dismiss)),
                ("back", tr("Remettre à voir"), lambda: self._decide(self.app.box.put_back))):
            self.buttons[name] = ttk.Button(foot, text=label, command=command)
            self.buttons[name].pack(side="left", **pad)
        # What is written for a post has a line of its own, only shown where it is of use.
        self.foot, self.writing = foot, ttk.Frame(self)
        self.letter_btn = ttk.Button(self.writing, text=tr("Écrire la lettre…"), command=self.letter)
        self.letter_btn.pack(side="left", **pad)
        self.letters_btn = ttk.Button(self.writing, text=tr("Lettres avec une IA") + "…",
                                      command=lambda: self.app.open_settings(LettersPage))
        self.letters_btn.pack(side="left", **pad)
        self.texts_btn = ttk.Button(self.writing, command=self.texts)
        self.buttons["applied"] = ttk.Button(foot, text=tr("J'ai postulé…"),
                                             style="Accent.TButton", command=self.applied)
        self.buttons["applied"].pack(side="right", **pad)
        self.buttons["open"] = ttk.Button(foot, text=tr("Ouvrir l'annonce"), command=self.open)
        self.buttons["open"].pack(side="right", **pad)

        panes = ttk.PanedWindow(self, orient="vertical")
        panes.pack(fill="both", expand=True, padx=6, pady=4)
        upper = ttk.Frame(panes)
        panes.add(upper, weight=1)
        heads = {"decision": (tr("Décision"), 115), "fit": (tr("Profil"), 60), "ai": (tr("IA"), 50),
                 "title": (tr("Poste"), 240), "company": (tr("Entreprise"), 160), "location": (tr("Lieu"), 120),
                 "rate": (tr("Taux (%)"), 90),
                 "closes": (tr("Jusqu'au"), 90), "why": (tr("Mots trouvés"), 130),
                 "source": (tr("Site"), 110)}
        self.tree = ttk.Treeview(upper, columns=list(heads), show="headings", height=5)
        for key, (label, width) in heads.items():
            self.tree.heading(key, text=label)
            self.tree.column(key, width=theme.px(self, width),
                             anchor="center" if key in ("fit", "ai") else "w",
                             stretch=key in ("title", "company", "why"))
        self.sorter = tables.Sorter(
            self.tree, {"fit": tables.by_number, "ai": tables.by_number, "rate": tables.by_number,
                        "closes": tables.by_day}, best_first=("fit", "ai"), moved=self._stripe)
        self.tree.tag_configure("new", font="SunValleyBodyStrongFont")
        bar = ttk.Scrollbar(upper, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._show())
        self.tree.bind("<Double-1>", lambda e: self.tree.identify_row(e.y) and self.open())
        self.tree.bind("<Return>", lambda _e: self.open())
        self.tree.bind("<Delete>", lambda _e: self._decide(self.app.box.dismiss))

        lower = ttk.Frame(panes)
        panes.add(lower, weight=2)
        self.text = tk.Text(lower, wrap="word", relief="flat", state="disabled", height=6,
                            font="SunValleyBodyFont", padx=10, pady=8)
        bar = ttk.Scrollbar(lower, orient="vertical", command=self.text.yview)
        self.text.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.text.pack(side="left", fill="both", expand=True)
        def px(size):
            return theme.px(self, size)
        self.text.tag_configure("head", font="SunValleySubtitleFont", spacing3=px(4))
        self.text.tag_configure("section", font="SunValleyBodyStrongFont", spacing1=px(4),
                                spacing3=px(4))
        self.text.tag_configure("text", spacing1=px(3), spacing3=px(6))
        self.text.tag_configure("bullet", lmargin1=px(8), lmargin2=px(22), spacing3=px(3),
                                tabs=(px(22),))
        # An empty line between two sections.
        self.text.tag_configure("gap", font=("TkDefaultFont", -px(6)))
        theme.tag_sections(self.text)
        self.star = theme.Star(self.text, 56)  # shown while there is nothing else to see
        self._colour()

    def _colour(self):
        """Give the lists and the text the colours of the theme."""
        self.tree.tag_configure("stripe", background=theme.colour(self, "stripe"))
        self.text.tag_configure("text", lmargin1=theme.px(self, 8), lmargin2=theme.px(self, 8))

    def _stripe(self):
        """Shade every second line, whatever the order."""
        for n, row in enumerate(self.tree.get_children()):
            tags = [t for t in self.tree.item(row, "tags") if t != "stripe"]
            self.tree.item(row, tags=tags + ["stripe"] * (n % 2))

    # ------------------------------------------------------------- content
    def refresh(self):
        """Show the present posts; the one that was chosen stays chosen."""
        before, new = self.chosen(), self.app.matches()
        unseen = {m.post.key for m in self.app.box.unseen(new)}
        lists = {"new": new, "kept": self.app.chosen_posts("kept"),
                 "preparing": self.app.chosen_posts("preparing"),
                 "dismissed": self.app.chosen_posts("dismissed")}
        lines = {key: [(found, key) for found in some] for key, some in lists.items()}
        lines["all"] = [line for some in lines.values() for line in some]
        for key, button in self.tabs.items():
            button.configure(text=tr(VIEWS[key]).format(n=len(lines[key])))
        self.tree.delete(*self.tree.get_children())
        self._rows, self._decided = {}, {}
        # Without a profile or an answer of an AI, their columns would be empty. In the
        # other lists, the decision is the same for all.
        hidden = {"fit": not self.app.profile, "ai": not self.app.notes,
                  "decision": self.view.get() != "all"}
        self.tree.configure(displaycolumns=[c for c in self.tree["columns"]
                                            if not hidden.get(c)])
        for found, decision in lines[self.view.get()]:
            post, version = found.post, found.version
            closes = posts.shown_deadline(post)
            rate = "" if not post.high else str(post.high) if post.low in (0, post.high) \
                else f"{post.low}–{post.high}"
            note = self.app.notes.get(post.key)
            unread = decision == "new" and post.key in unseen
            row = self.tree.insert("", "end", values=(
                tr(DECISIONS[decision]),
                self.app.profile.fit(post).score if self.app.profile else "",
                note.score if note else "", version.title, version.company, version.location, rate,
                closes.strftime("%d.%m.%Y") if closes else "", self._why(found),
                self._site(post)), tags=["new"] * unread)
            self._rows[row], self._decided[row] = found, decision
            if decision == "new" and self.app.posts_shown():
                self._shown.add(post.key)
        self.sorter.apply()
        rows = self.tree.get_children()
        same = [r for r in rows if before and self._rows[r].post.key == before.post.key]
        if rows:
            self.tree.selection_set(same or rows[:1])
            self.tree.see((same or rows)[0])
        # Letters are for the posts kept, so the button is not in the way elsewhere.
        if self.view.get() in ("kept", "preparing") and lists[self.view.get()]:
            self.writing.pack(side="bottom", fill="x", padx=6, after=self.foot)
        else:
            self.writing.pack_forget()
        if self.view.get() == "preparing" and self._rows:
            self.texts_btn.pack(side="left", padx=4, pady=4)
            self.buttons["prepare"].pack_forget()  # no use here, and the line is full
        else:
            self.texts_btn.pack_forget()
            self.buttons["prepare"].pack(side="left", padx=4, pady=4, after=self.buttons["keep"])
        self._show()
        self._status()

    @staticmethod
    def _why(found: posts.Match) -> str:
        # The words of the title come first: they weigh more.
        return ", ".join([*found.in_title, *found.in_text])

    @staticmethod
    def _site(post: posts.Post) -> str:
        return urlsplit(post.source).hostname or post.source

    def _status(self):
        box = self.app.box
        if self.app.loading:
            text = tr("Lecture de vos données…")
        elif self.app.searching:
            text = tr("Recherche en cours…")
        elif not self.app.keeper.ready:
            text = tr("Vos données n'ont pas pu être lues, voir le journal en bas.")
        elif not self.app.search.words:
            text = tr("Indiquez d'abord ce que vous cherchez, sous « Critères de recherche… ».")
        elif not box.last:
            text = tr("Aucune recherche n'a encore été faite.")
        else:
            text = tr("{n} annonces lues, dernière recherche le {date}.").format(
                n=len(box.posts), date=dt.date.fromisoformat(box.last).strftime("%d.%m.%Y"))
            settled = self.app.settled_posts()
            if settled:
                text += " " + tr("{n} déjà traitée(s).").format(n=settled)
        self.status.configure(text=text)
        self.search_btn.state(["disabled" if self.app.searching or self.app.loading
                               else "!disabled"])

    def chosen(self) -> posts.Match | None:
        """The post chosen in the list."""
        rows = self.tree.selection()
        return self._rows.get(rows[0]) if rows else None

    def _show(self):
        """Show the text of the chosen post, with the words in colour."""
        found = self.chosen()
        decision = self._decided[self.tree.selection()[0]] if found else ""
        useful = {"keep": decision != "kept", "prepare": decision != "preparing",
                  "dismiss": decision != "dismissed",
                  "back": decision != "new",
                  "applied": True, "open": True}
        for name, button in self.buttons.items():
            button.state(["!disabled" if found and useful[name] else "disabled"])
        self.show_texts_button()
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        if found:
            version = found.version
            self.text.insert("end", version.title + "\n", "head")
            self._highlight("1.0")
            facts = [version.company, version.location, found.post.ref, found.post.contact,
                     found.post.contact_info]
            self.text.insert("end", " · ".join(f for f in facts if f) + "\n", "text")
            self._show_fit(found.post)
            self._show_note(found.post)
            self._gap()
            start = self.text.index("end-1c")
            lines = headings.sections(version.description or version.text or tr(
                "Le texte n'a pas été lu. Ouvrez l'annonce pour la voir en entier."))
            for form, kind, line in (found_line[1:] for found_line in lines):
                if form == "head":
                    self._section(line, kind)
                else:
                    self._line(line, form, kind)
            self._highlight(start)
        else:
            self.text.insert("end", self._why_empty())
        self.text.configure(state="disabled")
        waiting = not found and (self.app.loading or self.app.searching)
        self.star.turn(waiting)
        if waiting:
            self.star.place(relx=0.5, rely=0.5, anchor="center")
        else:
            self.star.place_forget()

    def show_texts_button(self):
        """Say how many texts are stored for the chosen post."""
        found = self.chosen()
        n = len(self.app.dossier.of(self.app.references(found.post))) if found and \
            self.view.get() == "preparing" else 0
        self.texts_btn.configure(text=tr("Textes") + (f" ({n})…" if n else "…"))

    def _highlight(self, start: str):
        """Colour the words searched from *start* to the end of the text."""
        for first, last in posts.spans(self.app.search.words, self.text.get(start, "end-1c")):
            self.text.tag_add("found", f"{start}+{first}c", f"{start}+{last}c")

    def _gap(self):
        self.text.insert("end", "\n", "gap")

    def _section(self, title: str, kind: str = ""):
        """Begin a section, in the colour of its kind."""
        self._gap()
        self.text.insert("end", " " + title + "\n", ("section", f"head-{kind}"))

    def _line(self, line: str, form: str = "bullet", kind: str = ""):
        body = f"body-{kind}"
        if form == "bullet":
            self.text.insert("end", "•", (form, body, f"mark-{kind}"), "\t", (form, body))
        self.text.insert("end", line + "\n", (form, body))

    def _show_fit(self, post: posts.Post):
        """Say how well a post fits the profile, and why."""
        if not self.app.profile:
            return
        fit = self.app.profile.fit(post)
        self._section(tr("Comparaison avec votre profil: {score} sur 100").format(score=fit.score),
                      _verdict(fit.score))
        for kind, names in fit.found.items():
            self._line(f"{tr(KIND_NAMES[kind])}: {', '.join(names)}")
        for gap in fit.gaps:
            self._line(tr("À vérifier: {gap}").format(gap=gap), kind="warn")
        if not fit.found and not fit.gaps:
            self._line(tr("Aucun mot de votre profil n'a été trouvé."), "text")

    def _show_note(self, post: posts.Post):
        """Show what the AI has answered about a post."""
        note = self.app.notes.get(post.key)
        if not note:
            return
        self._section(tr("Avis de l'IA: {score} sur 100").format(score=note.score),
                      _verdict(note.score))
        for reason in note.reasons:
            self._line(reason)
        for gap in note.gaps:
            self._line(tr("À vérifier: {gap}").format(gap=gap), kind="warn")
        if note.advice:
            self._line(note.advice, "text")

    def _why_empty(self) -> str:
        """What to do when there is nothing to look at."""
        if self.view.get() != "new" or self.app.searching or not self.app.box.last \
                or not self.app.search.words:
            return ""  # the line at the bottom says enough
        lines = [tr("Aucune annonce à voir pour vos mots: {words}.").format(
            words=", ".join(self.app.search.words))]
        settled = self.app.settled_posts()
        if settled:
            lines.append(tr("{n} annonce(s) correspondent, mais vous y avez déjà postulé, ou vous "
                            "les avez gardées ou écartées.").format(n=settled))
        lines.append(tr("Pour en trouver plus, ajoutez des mots sous « Critères de recherche… »: "
                        "une annonce est montrée dès qu'elle contient l'un d'eux."))
        return "\n\n".join(lines)

    # ------------------------------------------------------------- actions
    def _decide(self, action):
        """Apply a decision to the chosen post, and go to the next one.

        In the list of all posts, the same one stays chosen, as its line stays in the list.
        """
        found = self.chosen()
        if not found:
            return
        place = self.tree.index(self.tree.selection()[0])
        action(found.post)
        self.app.keeper.keep_posts(self.app.box)
        self.refresh()
        rows, now = self.tree.get_children(), self.chosen()
        if rows and now.post.key != found.post.key:
            row = rows[min(place, len(rows) - 1)]
            self.tree.selection_set(row)
            self.tree.see(row)
        self.app.show_posts_bar()

    def open(self):
        """Open the page of the chosen post."""
        found = self.chosen()
        if found and found.version.url:
            webbrowser.open(found.version.url)

    def texts(self):
        """Show the texts written for the chosen post."""
        found = self.chosen()
        if found:
            url = found.version.url
            self.app.show_texts(f"{found.version.company} — {found.version.title}", found.post,
                                canonical_uid(url) if url else found.post.key)

    def letter(self):
        """Write the letter for the chosen post, whose application is then in preparation."""
        found = self.chosen()
        if not found or not self.app.data_ready():
            return
        post, version = found.post, found.version
        if self._decided[self.tree.selection()[0]] != "preparing":
            self.app.box.prepare(post)
            self.app.keeper.keep_posts(self.app.box)
            self.view.set("preparing")
            self.refresh()
            self._choose(post.key)
        self.app.write_letter(post, posts.as_application(post, version),
                              canonical_uid(version.url) if version.url else post.key, found.language)

    def _choose(self, key: str):
        """Choose the post with this key in the list."""
        for row, found in self._rows.items():
            if found.post.key == key:
                self.tree.selection_set(row)
                self.tree.see(row)

    def applied(self):
        """Record an application for the chosen post; the user checks it first."""
        found = self.chosen()
        if found:
            new = posts.as_application(found.post, found.version)
            # The file of the letter that was written for it goes into the workbook.
            new.letter = next((d.source for d in self.app.dossier.of(
                self.app.references(found.post)) if d.kind == "letter" and d.source), "")
            self.app.add_application(new)

    def leave(self):
        """Another tab is opened: what was listed here is not announced again."""
        if not self._shown:
            return
        today = dt.date.today().isoformat()
        for key in self._shown:
            self.app.box.seen.setdefault(key, today)
        self._shown.clear()
        self.app.keeper.keep_decisions(self.app.box)
