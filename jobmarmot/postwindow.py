"""
Tab of the main window with the job posts found.

The posts come from :mod:`jobmarmot.sources` and are compared in :mod:`jobmarmot.posts`.
The tab shows three lists: those to look at, those kept, and those dismissed.
"""

from __future__ import annotations

import datetime as dt
import tkinter as tk
import webbrowser
from tkinter import ttk
from urllib.parse import urlsplit

from . import posts, theme
from .i18n import mark, tr
from .searchpages import SearchPage

#: Lists of the window: key → label with the number of posts.
VIEWS: dict[str, str] = {"new": mark("À voir ({n})"), "kept": mark("Gardées ({n})"),
                         "dismissed": mark("Écartées ({n})")}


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
        ttk.Button(top, text=tr("Critères de recherche") + "…",
                   command=lambda: self.app.open_settings(SearchPage)).pack(side="right", **pad)

        self.status = ttk.Label(self, font="SunValleyCaptionFont")
        self.status.pack(side="bottom", anchor="w", padx=10, pady=(0, 4))
        # The buttons are placed before the lists, which take the free space.
        foot = ttk.Frame(self)
        foot.pack(side="bottom", fill="x", padx=6, pady=2)
        self.buttons = {}
        for name, label, command in (
                ("keep", tr("Garder"), lambda: self._decide(self.app.box.keep)),
                ("dismiss", tr("Écarter"), lambda: self._decide(self.app.box.dismiss)),
                ("back", tr("Remettre à voir"), lambda: self._decide(self.app.box.put_back))):
            self.buttons[name] = ttk.Button(foot, text=label, command=command)
            self.buttons[name].pack(side="left", **pad)
        self.buttons["applied"] = ttk.Button(foot, text=tr("J'ai postulé…"),
                                             style="Accent.TButton", command=self.applied)
        self.buttons["applied"].pack(side="right", **pad)
        self.buttons["open"] = ttk.Button(foot, text=tr("Ouvrir l'annonce"), command=self.open)
        self.buttons["open"].pack(side="right", **pad)

        panes = ttk.PanedWindow(self, orient="vertical")
        panes.pack(fill="both", expand=True, padx=6, pady=4)
        upper = ttk.Frame(panes)
        panes.add(upper, weight=1)
        heads = {"title": (tr("Poste"), 280), "company": (tr("Entreprise"), 180),
                 "location": (tr("Lieu"), 125), "rate": (tr("Taux (%)"), 90),
                 "closes": (tr("Jusqu'au"), 90), "why": (tr("Mots trouvés"), 160),
                 "source": (tr("Site"), 110)}
        self.tree = ttk.Treeview(upper, columns=list(heads), show="headings", height=5)
        for key, (label, width) in heads.items():
            self.tree.heading(key, text=label)
            self.tree.column(key, width=theme.px(self, width), anchor="w",
                             stretch=key in ("title", "company", "why"))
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
        self.text.tag_configure("head", font="SunValleySubtitleFont", spacing3=theme.px(self, 4))
        self._colour()

    def _colour(self):
        """Show the words found in the colours of the theme."""
        self.text.tag_configure("found", background=theme.colour(self, "selection"),
                                foreground=theme.colour(self, "text"))

    # ------------------------------------------------------------- content
    def refresh(self):
        """Show the present posts; the one that was chosen stays chosen."""
        before, new = self.chosen(), self.app.matches()
        unseen = {m.post.key for m in self.app.box.unseen(new)}
        lists = {"new": new, "kept": self.app.chosen_posts("kept"),
                 "dismissed": self.app.chosen_posts("dismissed")}
        for key, button in self.tabs.items():
            button.configure(text=tr(VIEWS[key]).format(n=len(lists[key])))
        self.tree.delete(*self.tree.get_children())
        self._rows = {}
        for found in lists[self.view.get()]:
            post, version = found.post, found.version
            closes = posts.shown_deadline(post)
            rate = "" if not post.high else str(post.high) if post.low in (0, post.high) \
                else f"{post.low}–{post.high}"
            row = self.tree.insert("", "end", values=(
                version.title, version.company, version.location, rate,
                closes.strftime("%d.%m.%Y") if closes else "", self._why(found),
                self._site(post)), tags=("new",) if post.key in unseen else ())
            self._rows[row] = found
            if self.view.get() == "new" and self.app.posts_shown():
                self._shown.add(post.key)
        rows = list(self._rows)
        same = [r for r in rows if before and self._rows[r].post.key == before.post.key]
        if rows:
            self.tree.selection_set(same or rows[:1])
            self.tree.see((same or rows)[0])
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
        if self.app.searching:
            text = tr("Recherche en cours…")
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
        self.search_btn.state(["disabled" if self.app.searching else "!disabled"])

    def chosen(self) -> posts.Match | None:
        """The post chosen in the list."""
        rows = self.tree.selection()
        return self._rows.get(rows[0]) if rows else None

    def _show(self):
        """Show the text of the chosen post, with the words in colour."""
        found, view = self.chosen(), self.view.get()
        useful = {"keep": view != "kept", "dismiss": view != "dismissed", "back": view != "new",
                  "applied": True, "open": True}
        for name, button in self.buttons.items():
            button.state(["!disabled" if found and useful[name] else "disabled"])
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        if found:
            version = found.version
            self.text.insert("end", version.title + "\n", "head")
            facts = [version.company, version.location, found.post.ref, found.post.contact,
                     found.post.contact_info]
            self.text.insert("end", " · ".join(f for f in facts if f) + "\n\n")
            self.text.insert("end", version.description or version.text or tr(
                "Le texte n'a pas été lu. Ouvrez l'annonce pour la voir en entier."))
            content = self.text.get("1.0", "end-1c")
            for start, end in posts.spans(self.app.search.words, content):
                self.text.tag_add("found", f"1.0+{start}c", f"1.0+{end}c")
        else:
            self.text.insert("end", self._why_empty())
        self.text.configure(state="disabled")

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
        """Apply a decision to the chosen post, and go to the next one."""
        found = self.chosen()
        if not found:
            return
        rows = list(self._rows)
        place = rows.index(self.tree.selection()[0])
        action(found.post)
        self.app.box.save()
        self.refresh()
        rows = list(self._rows)
        if rows:
            row = rows[min(place, len(rows) - 1)]
            self.tree.selection_set(row)
            self.tree.see(row)
        self.app.show_posts_bar()

    def open(self):
        """Open the page of the chosen post."""
        found = self.chosen()
        if found and found.version.url:
            webbrowser.open(found.version.url)

    def applied(self):
        """Record an application for the chosen post; the user checks it first."""
        found = self.chosen()
        if found:
            self.app.add_application(posts.as_application(found.post, found.version))

    def leave(self):
        """Another tab is opened: what was listed here is not announced again."""
        if not self._shown:
            return
        today = dt.date.today().isoformat()
        for key in self._shown:
            self.app.box.seen.setdefault(key, today)
        self._shown.clear()
        self.app.box.save()
