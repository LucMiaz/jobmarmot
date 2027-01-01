"""
Pages of the settings for the search of new posts: what to look for, and on which sites.

Both are also asked by the assistant of the first start. The sites of
:data:`jobmarmot.sources.SOURCES` are proposed and ticked, those of
:data:`jobmarmot.moresites.MORE` are proposed by field and not ticked. The user can add web
pages and RSS feeds, change them and remove them.
"""

from __future__ import annotations

import dataclasses
import threading
import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from . import moresites, places, posts, sources, tables, theme, webpage
from .i18n import mark, tr
from .settings import PAD, Page

#: How a site is read, for the user.
KINDS: dict[str, str] = {"feed": mark("Flux RSS"), "page": mark("Page web")}


class SearchPage(Page):
    """What to look for, and where."""

    TITLE = mark("Critères de recherche")
    HELP = mark("JobMarmot lit chaque jour les annonces de plusieurs sites et montre celles qui contiennent "
                "au moins un de vos mots. Un mot doit être exact: « OFEV » ne trouve pas "
                "« OFEN ». Une étoile remplace la fin d'un mot, « Biblioth* » trouve "
                "« Bibliothekar ». Majuscules et accents ne comptent pas.")

    def build(self):
        search = self.app.search
        self.words = self._lines(0, tr("Mots cherchés"), ", ".join(search.words), 4)
        self._note(1, tr("Séparez-les par des virgules, dans les langues que vous lisez."))
        self.exclude = tk.StringVar(value=", ".join(search.exclude))
        self.entry(2, tr("Titres à écarter"), self.exclude, width=46)
        self.places = tk.StringVar(value=", ".join([*search.cantons, *search.places]))
        self.entry(3, tr("Lieux"), self.places, width=46)
        self._note(4, tr("Cantons (BE, JU), villes, régions ou pays (Lyon, Alsace, Suède); rien pour "
                         "tout montrer. FR est Fribourg: pour la France, écrivez « France »."))
        self.abroad = tk.BooleanVar(value=search.abroad)
        ttk.Checkbutton(self.body, text=tr(
            "Sans lieu indiqué, montrer aussi les postes à l'étranger"),
                        variable=self.abroad).grid(row=5, column=1, sticky="w", padx=8)

        ttk.Label(self.body, text=tr("Taux (%)")).grid(row=6, column=0, sticky="w", **PAD)
        line = ttk.Frame(self.body)
        line.grid(row=6, column=1, sticky="w", **PAD)
        self.low, self.high = tk.StringVar(value=search.low), tk.StringVar(value=search.high)
        ttk.Label(line, text=tr("de")).pack(side="left")
        ttk.Spinbox(line, textvariable=self.low, from_=0, to=100, increment=10, width=5).pack(
            side="left", padx=6)
        ttk.Label(line, text=tr("à")).pack(side="left")
        ttk.Spinbox(line, textvariable=self.high, from_=0, to=100, increment=10, width=5).pack(
            side="left", padx=6)

    def _lines(self, row: int, label: str, value: str, height: int) -> tk.Text:
        """Add a field of several lines."""
        ttk.Label(self.body, text=label).grid(row=row, column=0, sticky="nw", **PAD)
        frame = ttk.Frame(self.body, style="Card.TFrame", padding=2)
        frame.grid(row=row, column=1, sticky="ew", **PAD)
        text = tk.Text(frame, height=height, width=46, wrap="word", relief="flat", undo=True,
                       font="SunValleyBodyFont", padx=6, pady=4)
        text.pack(fill="both", expand=True)
        text.insert("1.0", value)

        def new_line(_event):
            text.insert("insert", "\n")
            return "break"  # otherwise the window takes the key and saves

        def leave(event):
            event.widget.tk_focusNext().focus_set()
            return "break"
        text.bind("<Return>", new_line)
        text.bind("<Tab>", leave)
        return text

    def _note(self, row: int, text: str):
        ttk.Label(self.body, text=text, justify="left", font="SunValleyCaptionFont",
                  wraplength=theme.px(self, 440)).grid(row=row, column=1, sticky="w", padx=8)

    def criteria(self) -> posts.Search:
        """The criteria as they are shown.

        Raises
        ------
        ValueError
            If something cannot be used; the message is for the user.
        """
        words = posts.split_words(self.words.get("1.0", "end"))
        cantons, wanted = places.split(posts.split_words(self.places.get()))
        wrong = next((w for w in [*words, *wanted] if posts.pattern(w) is None), None)
        if wrong:
            raise ValueError(tr("« {word} » ne contient ni lettre ni chiffre.").format(word=wrong))
        try:
            low, high = int(self.low.get() or 0), int(self.high.get() or 100)
        except ValueError:
            low, high = 1, 0
        if not 0 <= low <= high <= 100:
            raise ValueError(tr("Le taux va de 0 à 100, le plus petit d'abord."))
        return dataclasses.replace(
            self.app.search, words=words, exclude=posts.split_words(self.exclude.get()),
            cantons=cantons, places=wanted, abroad=self.abroad.get(),
            low=low, high=high)

    def save(self, done, failed):
        try:
            search = self.criteria()
        except ValueError as exc:
            failed(str(exc))
            return
        self.app.search_changed(search)
        done()


class SitesPage(Page):
    """Which sites are read, with those the user has added."""

    TITLE = mark("Sites et flux RSS")
    HELP = mark("JobMarmot lit les sites cochés. D'autres sont proposés par domaine: cliquez sur la "
                "première colonne pour cocher ceux qui vous intéressent. Vous pouvez aussi ajouter "
                "la page des offres d'un employeur ou un flux RSS.")

    def build(self):
        search = self.app.search
        self.sites = [dict(site) for site in search.sites]
        self.read = moresites.chosen(search)  # keys of the sites ticked
        self.dialog: SiteDialog | None = None
        self.body.rowconfigure(0, weight=1)
        self.body.columnconfigure(0, weight=1)
        self.tree = ttk.Treeview(self.body, columns=("on", "name", "kind", "url"),
                                 show="headings", height=11, selectmode="browse")
        for key, label, width in (("on", tr("Lu"), 44), ("name", tr("Site"), 250),
                                  ("kind", tr("Type"), 110), ("url", tr("Adresse"), 230)):
            self.tree.heading(key, text=label)
            self.tree.column(key, width=theme.px(self, width), stretch=key in ("name", "url"),
                             anchor="center" if key == "on" else "w")
        self.sorter = tables.Sorter(self.tree)
        bar = ttk.Scrollbar(self.body, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=bar.set)
        self.tree.grid(row=0, column=0, columnspan=2, sticky="nsew", padx=(8, 0), pady=5)
        bar.grid(row=0, column=2, sticky="ns", padx=(0, 8), pady=5)
        self.tree.bind("<Button-1>", self._clicked)
        self.tree.bind("<space>", lambda _e: self.toggle())
        self.tree.bind("<Delete>", lambda _e: self.remove())
        self.tree.bind("<Double-1>", lambda e: self.tree.identify_row(e.y)
                       and self.tree.identify_column(e.x) != "#1"
                       and self.edit())
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._enable())
        row = ttk.Frame(self.body)
        row.grid(row=1, column=0, columnspan=3, sticky="w")
        ttk.Button(row, text=tr("Ajouter…"), command=self.add).pack(side="left", **PAD)
        self.edit_btn = ttk.Button(row, text=tr("Modifier…"), command=self.edit)
        self.edit_btn.pack(side="left", **PAD)
        self.remove_btn = ttk.Button(row, text=tr("Supprimer"), command=self.remove)
        self.remove_btn.pack(side="left", **PAD)
        self.refresh()

    def refresh(self, chosen: str = ""):
        """Show the sites; *chosen* is the key of the one to select."""
        self.tree.delete(*self.tree.get_children())
        def proposed(sites, kind):
            # The names end with the address in brackets, which has a column here.
            return [(key, tr(site.name).partition(" (")[0], kind, key)
                    for key, site in sites.items()]
        rows = proposed(sources.SOURCES, tr("Général"))
        rows += [(s["url"], s["name"], tr(KINDS[s["kind"]]), s["url"]) for s in self.sites]
        for field, sites in moresites.FIELDS.items():
            rows += proposed(sites, tr(field))
        for key, *values in rows:
            self.tree.insert("", "end", iid=key,
                             values=("✓" if key in self.read else "", *values))
        self.sorter.apply()
        if chosen:
            self.tree.selection_set(chosen)
            self.tree.see(chosen)
        self._enable()

    def _enable(self):
        # The sites proposed have a reader of their own: they are only ticked or not.
        state = "!disabled" if self._own() else "disabled"
        self.edit_btn.state([state])
        self.remove_btn.state([state])

    def _own(self) -> dict[str, str] | None:
        """The chosen site, if the user has added it."""
        chosen = self.tree.selection()
        return next((s for s in self.sites if chosen and s["url"] == chosen[0]), None)

    def _clicked(self, event):
        row = self.tree.identify_row(event.y)
        if row and self.tree.identify_column(event.x) == "#1":
            self.tree.selection_set(row)
            self.toggle()

    def toggle(self):
        """Read the chosen site or not."""
        for key in self.tree.selection():
            self.read ^= {key}
            # The list is not filled again, so that it does not jump under the mouse.
            self.tree.set(key, "on", "✓" if key in self.read else "")

    def add(self):
        """Ask for a new site."""
        self._ask(None)

    def edit(self):
        """Change the address or the name of the chosen site."""
        site = self._own()
        if site:
            self._ask(site)

    def remove(self):
        """Forget the chosen site."""
        site = self._own()
        if site:
            self.sites.remove(site)
            self.read.discard(site["url"])
            self.refresh()

    def _ask(self, site: dict[str, str] | None):
        if self.dialog and self.dialog.winfo_exists():
            self.dialog.lift()
            return

        def keep(new: dict[str, str]):
            if not self.winfo_exists():
                return
            if site in self.sites:
                self.sites[self.sites.index(site)] = new
                if site["url"] in self.read:
                    self.read = self.read - {site["url"]} | {new["url"]}
            else:
                self.sites.append(new)
                self.read.add(new["url"])
            self.refresh(new["url"])
        taken = {s["url"] for s in self.sites if s is not site}
        self.dialog = SiteDialog(self, site, taken, keep)

    def save(self, done, failed):
        if self.dialog and self.dialog.winfo_exists():
            self.dialog.lift()
            failed(tr("Terminez d'abord l'ajout du site."))
            return
        self.app.search_changed(moresites.tick(
            dataclasses.replace(self.app.search, sites=self.sites), self.read))
        done()


class SiteDialog(tk.Toplevel):
    """Address and name of a site. It is looked at before it is kept.

    Parameters
    ----------
    page : SitesPage
        The page that lists the sites.
    site : dict or None
        The site to change; None for a new one.
    taken : set of str
        Addresses already in the list.
    keep : callable
        Receives the site once it was read successfully.
    """

    #: Titles shown of what was found.
    EXAMPLES = 4

    def __init__(self, page: SitesPage, site: dict[str, str] | None, taken: set[str],
                 keep: Callable[[dict[str, str]], None]):
        super().__init__(page)
        self.app, self._taken, self._keep = page.app, taken, keep
        # Address typed, and what was found there. A site already in the list was read before,
        # so that its name can be changed while it does not answer.
        self._found: tuple[str, webpage.Found] | None = site and (
            site["url"], webpage.Found(site["url"], site["kind"], site["name"], []))
        self.title(tr("Modifier un site") if site else tr("Ajouter un site"))
        self.transient(page.winfo_toplevel())
        self.resizable(False, False)
        self.url = tk.StringVar(value=site["url"] if site else "")
        self.name = tk.StringVar(value=site["name"] if site else "")
        body = ttk.Frame(self)
        body.pack(fill="both", expand=True, padx=12, pady=(14, 0))
        for row, (label, var) in enumerate(((tr("Adresse"), self.url), (tr("Nom"), self.name))):
            ttk.Label(body, text=label).grid(row=row, column=0, sticky="w", **PAD)
            field = ttk.Entry(body, textvariable=var, width=58)
            field.grid(row=row, column=1, sticky="ew", **PAD)
            if row == 0:
                field.focus_set()
        self.message = ttk.Label(body, justify="left", wraplength=theme.px(self, 520), text=tr(
            "La page qui montre la liste des offres, ou un flux RSS. Le nom est facultatif."))
        self.message.grid(row=2, column=0, columnspan=2, sticky="w", **PAD)
        foot = ttk.Frame(self)
        foot.pack(fill="x", padx=16, pady=12)
        self.save_btn = ttk.Button(foot, style="Accent.TButton", command=self.save,
                                   text=tr("Enregistrer") if site else tr("Ajouter"))
        self.save_btn.pack(side="right", padx=4)
        self.test_btn = ttk.Button(foot, text=tr("Tester"), command=self.test)
        self.test_btn.pack(side="right", padx=4)
        ttk.Button(foot, text=tr("Annuler"), command=self.destroy).pack(side="left", padx=4)
        self.bind("<Return>", lambda _e: self.save())
        self.bind("<Escape>", lambda _e: self.destroy())

    def save(self):
        """Keep the site, after a test if there was none for this address."""
        if self._found and self._found[0] == self.url.get().strip():
            found = self._found[1]
            self._keep({"url": found.url, "kind": found.kind,
                        "name": self.name.get().strip() or found.name or found.url})
            self.destroy()
        else:
            self.test(self.save)

    def test(self, then: Callable[[], None] | None = None):
        """Read the address in the background, and show what was found.

        Parameters
        ----------
        then : callable, optional
            Called if posts were found.
        """
        if self.test_btn.instate(["disabled"]):
            return
        typed = self.url.get().strip()
        try:
            url = webpage.complete_address(typed)
        except ValueError as exc:
            self._tell(str(exc), bad=True)
            return
        for button in (self.test_btn, self.save_btn):
            button.state(["disabled"])
        self._tell(tr("Lecture de la page…"))

        def work():
            found, problem = None, ""
            try:
                found = webpage.probe(url)
                if found.url in self._taken:
                    found, problem = None, tr("ce site est déjà dans la liste")
            except sources.SourceError as exc:
                problem = str(exc)
            except Exception as exc:  # noqa: BLE001 - any page may be typed
                problem = f"{type(exc).__name__}: {exc}"
            self.app.post(lambda: tested(found, problem))

        def tested(found, problem):
            if not self.winfo_exists():
                return
            for button in (self.test_btn, self.save_btn):
                button.state(["!disabled"])
            if found is None:
                self._tell(tr("Échec. {error}").format(error=problem) + ".", bad=True)
                return
            self._found = typed, found
            if not self.name.get().strip():
                self.name.set(found.name)
            lines = [tr("{kind}, {n} annonces trouvées:").format(
                kind=tr(KINDS[found.kind]), n=len(found.titles))]
            lines += [f"• {title}" for title in found.titles[:self.EXAMPLES]]
            self._tell("\n".join(lines))
            if then:
                then()
        threading.Thread(target=work, daemon=True).start()

    def _tell(self, text: str, bad: bool = False):
        self.message.configure(text=text, foreground=theme.colour(
            self, "error" if bad else "text"))
