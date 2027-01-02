"""
Window of JobMarmot (Tkinter).

Workflow: bring in the applications recorded by the browser extension (or a
CSV of another tracker) -> complete them from the cover letters -> check the
rows in Excel -> generate the PDF of the month, or prepare it for the Job-Room.
"""

from __future__ import annotations

import contextlib
import dataclasses
import datetime as dt
import os
import queue
import subprocess
import sys
import threading
import traceback
import webbrowser
from collections.abc import Sequence
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import (__version__, browsers, chatbots, completion, config, coverletters, documents, dossier, fonts, form, i18n, importers,
               jobroom, letterfields, linkedin, moresites, orppdf, palettes, pdfforms, posts, profiles, settings, signature, sources,
               sync, tables, texts, theme, update, userdata, workbook)
from .dialogs import MappingWindow, SignatureWindow
from .dossierwindow import DossierWindow
from .editor import STATUS_LABELS, EditWindow
from .i18n import mark, tr
from .letterpage import LettersPage
from .letterwindow import LetterOptionsPage, LetterWindow
from .models import (
    APP_NAME,
    EXAMPLE_SOURCE,
    KEY_TO_HEADER,
    MANUAL_SOURCE,
    ROWS_PER_FORM,
    Application,
    change_status,
    linkedin_job_id,
    status_of,
)
from .postwindow import PostsPanel
from .profilepage import ProfilePage
from .reviewwindow import ReviewWindow
from .searchpages import SearchPage, SitesPage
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
#: The guide for users, which exists in every language of the application.
GUIDE = "https://jobmarmot.readthedocs.io/en/latest/{language}/index.html"
#: Time between two looks at the theme of the desktop, in milliseconds.
SYSTEM_EVERY = 10_000


#: What the assistant asks at the first start, in this order.
ASSISTANT_PAGES = (settings.LanguagePage, settings.FilesPage, settings.PersonPage,
                   settings.StoragePage, SearchPage, SitesPage, settings.JobRoomPage,
                   settings.BrowserPage)

#: Pages that change what is in the storage.
DATA_PAGES = (SearchPage, SitesPage, ProfilePage, LettersPage, LetterOptionsPage,
              settings.JobRoomPage)


class App(tk.Tk):
    """Main window."""

    def __init__(self):
        theme.sharpen()
        fonts.load()
        super().__init__()
        self.title(f"{APP_NAME} {__version__}")
        # The image is kept in an attribute: Tk shows nothing once Python has
        # freed it. True applies it to the windows opened later too.
        self._icon = tk.PhotoImage(master=self, file=str(ICON_FILE))
        self.iconphoto(True, self._icon)
        self.cfg = config.load_config()
        i18n.use(i18n.preferred(self.cfg))
        #: The assistant asks its questions until it was finished once.
        self._first_start = self.cfg.get("assistant") == "open" or not self.cfg.get("xlsx")
        self.language = tk.StringVar(value=i18n.current())
        theme.apply(self, self.cfg.get("theme", "system"), self.cfg.get("palette", ""))
        self._size()
        self.xlsx = tk.StringVar(value=self.cfg.get("xlsx", str(default_workbook())))
        self.outdir = tk.StringVar(value=self.cfg.get("outdir", str(Path(self.xlsx.get()).parent / "PDF")))
        self.letters_dir = tk.StringVar(value=self.cfg.get(
            "letters_dir", str(workbook.default_letters_dir(Path(self.xlsx.get())))))
        self.name = tk.StringVar()
        self.avs = tk.StringVar()
        self.month = tk.StringVar()
        self.annex = tk.BooleanVar(value=self.cfg.get("annex", True))
        self.annex_texts = tk.BooleanVar(value=self.cfg.get("annex_texts", False))
        self.auto_sync = tk.BooleanVar(value=self.cfg.get("auto_sync", True))
        self.canton = tk.StringVar(value=self.cfg.get("canton", ""))  # code, not name
        self.document = tk.StringVar()
        self.sign = tk.BooleanVar(value=self.cfg.get("sign", False))
        # Not chosen yet: ticked as soon as there is a number, see _avs_changed.
        self.with_avs = tk.BooleanVar(value=self.cfg.get("with_avs", False))
        self.avs.trace_add("write", self._avs_changed)
        self.editable = tk.BooleanVar(value=self.cfg.get("editable", False))
        shown = self.cfg.get("theme")
        self.theme = tk.StringVar(value=shown if shown in theme.CHOICES else "system")
        shown = self.cfg.get("palette")
        self.palette = tk.StringVar(value=shown if shown in theme.PALETTES
                                    else palettes.DEFAULT)
        self._dark = theme.means_dark(self.theme.get())
        self._following = self.after(SYSTEM_EVERY, self._follow_system)
        self.check_updates = tk.BooleanVar(value=self.cfg.get("check_updates", True))
        self.daily_search = tk.BooleanVar(value=self.cfg.get("daily_search", True))
        # The next five are read from the storage once the window is open, see load_data().
        self.search = posts.Search()
        self.box = posts.PostBox()
        self.profile: profiles.Profile | None = None
        self.notes: dict[str, profiles.Note] = {}  # what an AI has said, by the key of the post
        self.dossier = dossier.Dossier()  # the texts sent with the applications
        self._texts_read = self.cfg.get("ai_texts", 0.0)  # time of the last file of an AI
        self._reading_letters = False
        self.keeper = userdata.Keeper(self._not_kept)
        self.loading = False
        self._answer_read = self.cfg.get("ai_answer", 0.0)  # time of its last file
        self.searching = False
        self._search_due = False  # the criteria were changed in the assistant
        self.apps: list[Application] = []
        self._row_apps: dict[str, Application] = {}  # by line of the table
        self._editors: dict[int, EditWindow] = {}  # by row of the workbook
        self._review: ReviewWindow | None = None
        self._newer: update.Release | None = None  # a version to offer
        self._signal = config.last_signal()  # last change by the browser that was noticed
        self._focused = True
        self._look_due = False  # the storage may hold something new
        self._looking = False
        self._sync_due = False  # an application was changed in the browser
        #: Applications at the last synchronisation: uid → time of the last change.
        self._synced: dict[str, str] | None = None
        self._busy = False
        self._closing = False  # the user has asked to close while a step was running
        self._calls: queue.SimpleQueue = queue.SimpleQueue()
        self.contour = theme.Contour(self)
        self._build()
        self._drain()
        self._watch()
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.after(100, self._first_load)

    # ------------------------------------------------------------------ UI
    def _size(self):
        """Give the window its size, or the one of a smaller screen."""
        width = min(theme.px(self, 1120), self.winfo_screenwidth() - 20)
        # 90 pixels for the title bar and the task bar.
        height = min(theme.px(self, 780), self.winfo_screenheight() - theme.px(self, 90))
        self.geometry(f"{width}x{height}")
        self.minsize(min(theme.px(self, 1020), width), min(theme.px(self, 520), height))

    def _build_menus(self):
        """The menu bar of the system: files, import, settings and help.

        Windows draws the bar itself and keeps it light when the theme is dark.
        """
        bar = tk.Menu(self)
        self.menus: dict[str, tk.Menu] = {}

        def menu(name: str, parent: tk.Menu = bar) -> tk.Menu:
            entries = self.menus[name] = tk.Menu(parent, tearoff=False)
            label = tr(name)
            # The underlined letter opens a menu together with Alt: the first one
            # that no other menu uses, whatever the language.
            place = next((i for i, c in enumerate(label.lower()) if c not in letters), -1)
            if parent is bar and place >= 0:
                letters.add(label[place].lower())
            parent.add_cascade(label=label, menu=entries,
                               underline=place if parent is bar else -1)
            return entries

        letters: set[str] = set()
        mac = sys.platform == "darwin"

        def shortcut(entries: tk.Menu, label: str, key: str, command):
            entries.add_command(label=label, command=command,
                                accelerator=f"Command-{key}" if mac else f"Ctrl+{key}")
            self.bind(f"<{'Command' if mac else 'Control'}-{key.lower()}>", lambda _e: command())

        files = menu(mark("Fichier"))
        shortcut(files, tr("Nouvelle postulation…"), "N", self.add_application)
        files.add_separator()
        shortcut(files, tr("Ouvrir l'Excel"), "O", self.open_xlsx)
        files.add_command(label=tr("Ouvrir le dossier des PDF"),
                          command=self.open_documents)
        files.add_command(label=tr("Ouvrir le dossier des lettres"),
                          command=lambda: self._open_dir(self.letters_dir.get()))
        files.add_command(label=tr("Actualiser"), command=self.reload, accelerator="F5")
        self.bind("<F5>", lambda _e: self.reload())
        files.add_separator()
        files.add_command(label=tr("Quitter"), command=self.close)

        entries = menu(mark("Importer"))
        entries.add_command(
            label=tr("Synchroniser avec l'extension"), command=self.import_extension
        )
        entries.add_separator()
        entries.add_command(label=tr("Importer un CSV…"), command=self.import_csv)
        entries.add_command(label=tr("Compléter depuis les lettres"), command=self.scan_letters)
        entries.add_command(label=tr("Compléter depuis les sites des employeurs"),
                            command=self.complete_records)
        entries.add_command(label=tr("Récupérer les descriptions LinkedIn"),
                            command=self.fetch_descriptions)

        entries = menu(mark("Annonces"))
        shortcut(entries, tr("Annonces trouvées…"), "J", self.open_posts)
        entries.add_command(label=tr("Chercher maintenant"), command=self.search_posts)
        entries.add_separator()
        entries.add_command(label=tr(SearchPage.TITLE) + "…",
                            command=lambda: self.open_settings(SearchPage))
        entries.add_command(label=tr(SitesPage.TITLE) + "…",
                            command=lambda: self.open_settings(SitesPage))
        entries.add_command(label=tr(ProfilePage.TITLE) + "…",
                            command=lambda: self.open_settings(ProfilePage))
        entries.add_command(label=tr(LettersPage.TITLE) + "…",
                            command=lambda: self.open_settings(LettersPage))
        entries.add_checkbutton(label=tr("Chercher chaque jour"), variable=self.daily_search,
                                command=self._persist)

        entries = menu(mark("Réglages"))
        for page in (settings.PersonPage, settings.FilesPage, settings.StoragePage,
                     LetterOptionsPage, settings.JobRoomPage, settings.BrowserPage):
            entries.add_command(label=tr(page.TITLE) + "…",
                                command=lambda p=page: self.open_settings(p))
        entries.add_command(label=tr("Signature…"), command=self.open_signature)
        entries.add_separator()
        look = menu(mark("Langue"), entries)
        for code, name in i18n.LANGUAGES.items():
            look.add_radiobutton(label=name, variable=self.language, value=code,
                                 command=self.language_chosen)
        look = menu(mark("Apparence"), entries)
        for choice, name in theme.CHOICES.items():
            look.add_radiobutton(label=tr(name), variable=self.theme, value=choice,
                                 command=self._theme_chosen)
        look = menu(mark("Couleurs"), entries)
        for choice, name in theme.PALETTES.items():
            look.add_radiobutton(label=name, variable=self.palette, value=choice,
                                 command=self._theme_chosen)
        entries.add_separator()
        entries.add_checkbutton(
            label=tr("Synchroniser à chaque ouverture"),
            variable=self.auto_sync,
            command=self._persist,
        )
        entries.add_checkbutton(label=tr("Chercher une mise à jour chaque jour"),
                                variable=self.check_updates, command=self._persist)
        entries.add_separator()
        entries.add_command(label=tr("Assistant de démarrage…"), command=self.open_assistant)

        entries = menu(mark("Aide"))
        entries.add_command(label=tr("Mode d'emploi…"), command=lambda: webbrowser.open(
            GUIDE.format(language=i18n.current())))
        entries.add_command(label=tr("Chercher une mise à jour…"), command=self.look_for_update)
        entries.add_separator()
        entries.add_command(label=tr("À propos de JobMarmot"), command=self._about)
        self.configure(menu=bar)

    def _about(self):
        messagebox.showinfo(APP_NAME, f"{APP_NAME} {__version__}\n\n"
                            + tr("Logiciel libre, licence MIT."))

    def _build(self):
        pad = {"padx": 6, "pady": 4}
        self._build_menus()

        # Only shown once a newer version is found.
        self.update_bar = ttk.Frame(self, style="Notice.TFrame")
        self.update_btn = ttk.Button(self.update_bar, style="Accent.TButton",
                                     command=self.look_for_update)
        self.update_btn.pack(side="right", **pad)
        self.update_lbl = ttk.Label(self.update_bar, style="Notice.TLabel")
        self.update_lbl.pack(side="right", **pad)

        # Only shown when posts were found that the user has not seen.
        self.posts_bar = ttk.Frame(self, style="Notice.TFrame")
        ttk.Button(self.posts_bar, text=tr("Voir…"), style="Accent.TButton",
                   command=self.open_posts).pack(side="right", **pad)
        self.posts_lbl = ttk.Label(self.posts_bar, style="Notice.TLabel")
        self.posts_lbl.pack(side="right", **pad)

        # The bottom is placed before the tabs, which take the free space.
        status = ttk.Frame(self)
        status.pack(side="bottom", fill="x", padx=10, pady=(0, 6))
        self.ext_lbl = ttk.Label(status, font="SunValleyCaptionFont")
        self.ext_lbl.pack(side="right", padx=6)
        self.star = theme.Star(status)
        self.star.pack(side="left", padx=(4, 0))
        self.state_lbl = ttk.Label(status, font="SunValleyCaptionFont")
        self.state_lbl.pack(side="left", padx=6)
        ttk.Label(status, font="SunValleyCaptionFont", style="Muted.TLabel",
                  textvariable=self.xlsx).pack(side="left", padx=6)
        self.log = tk.Text(self, height=6, wrap="word", state="disabled", relief="flat",
                           font="SunValleyCaptionFont", padx=8, pady=4)
        self.log.pack(side="bottom", fill="x", padx=10, pady=4)

        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True, padx=10, pady=(8, 4))
        mine = ttk.Frame(self.tabs)
        self.tabs.add(mine, text=tr("Mes postulations"))
        self.posts_panel = PostsPanel(self.tabs, self)
        self.tabs.add(self.posts_panel, text=tr("Annonces trouvées"))
        self.tabs.bind("<<NotebookTabChanged>>", lambda _e: self._tab_changed())

        box = theme.section(mine, tr("Document du mois"), "tasks")
        box.pack(fill="x", padx=6, pady=(6, 4))
        gen = ttk.Frame(box)
        gen.pack(fill="x")
        forms = ttk.Menubutton(gen, text=tr("Mes formulaires") + "   ")  # room for the arrow
        forms.pack(side="right", **pad)
        self.forms_menu = tk.Menu(forms, tearoff=False, postcommand=self._fill_forms_menu)
        forms.configure(menu=self.forms_menu)
        ttk.Label(gen, text=tr("Mois")).pack(side="left", **pad)
        self.month_box = ttk.Combobox(gen, textvariable=self.month, width=10, state="readonly")
        self.month_box.pack(side="left", **pad)
        self.month_box.bind("<<ComboboxSelected>>", lambda e: self.refresh_table())
        self.count_lbl = ttk.Label(gen, text="")
        self.count_lbl.pack(side="left", **pad)
        ttk.Label(gen, text=tr("Document")).pack(side="left", **pad)
        self.document_box = ttk.Combobox(gen, textvariable=self.document, state="readonly")
        self.document_box.pack(side="left", fill="x", expand=True, **pad)
        self.document_box.bind("<<ComboboxSelected>>", lambda _e: self._document_changed())

        gen = ttk.Frame(box)
        gen.pack(fill="x")
        ttk.Checkbutton(gen, text=tr("Joindre les descriptions des postes"), variable=self.annex,
                        command=self._annex_chosen).pack(side="left", **pad)
        self.annex_texts_box = ttk.Checkbutton(gen, text=tr("avec les textes du dossier"),
                                               variable=self.annex_texts, command=self._persist)
        self.annex_texts_box.pack(side="left", **pad)
        self.annex_texts_box.state(["!disabled" if self.annex.get() else "disabled"])
        ttk.Checkbutton(gen, text=tr("Insérer le No AVS"), variable=self.with_avs,
                        command=self._choose_avs).pack(side="left", **pad)
        ttk.Checkbutton(gen, text=tr("Signer"), variable=self.sign,
                        command=self._sign_changed).pack(side="left", **pad)
        ttk.Checkbutton(gen, text=tr("Garder modifiable"), variable=self.editable,
                        command=self._persist).pack(side="left", **pad)

        gen = ttk.Frame(box)
        gen.pack(fill="x")
        self.generate_btn = ttk.Button(gen, text=tr("Générer le PDF"), command=self.generate)
        self.generate_btn.pack(side="left", **pad)
        self.folder_btn = ttk.Button(gen, text=tr("Ouvrir le dossier"),
                                     command=self.open_documents)
        self.folder_btn.pack(side="left", **pad)
        ttk.Button(gen, text=tr("Vérifier pour Job-Room…"), command=self.open_review).pack(
            side="left", **pad)
        ttk.Button(gen, text=tr("Préparer Job-Room"), command=self.prepare_jobroom).pack(
            side="left", **pad
        )

        line = ttk.Frame(mine)
        line.pack(fill="x", padx=6, pady=(4, 0))
        ttk.Button(line, text=tr("Ajouter…"), command=self.add_application).pack(
            side="left", padx=2
        )
        self.edit_btn = ttk.Button(line, text=tr("Modifier…"), command=self.edit_selected)
        self.edit_btn.pack(side="left", padx=2)
        self.open_btn = ttk.Button(line, text=tr("Ouvrir l'annonce"), command=self.open_link)
        self.open_btn.pack(side="left", padx=2)
        ttk.Label(line, text=tr("Statut")).pack(side="left", padx=(20, 4))
        self.status_btns = {}
        for status, label in STATUS_LABELS.items():
            self.status_btns[status] = ttk.Button(
                line, text=tr(label), command=lambda s=status: self.set_status(s),
                image=theme.dot(self, theme.STATUS_HUES[status]), compound="left")
            self.status_btns[status].pack(side="left", padx=2)

        # Below the table, as the line above is full in a small window.
        line = ttk.Frame(mine)
        line.pack(side="bottom", fill="x", padx=6, pady=(0, 4))
        self.keep_btn = ttk.Button(line, text=tr("Remettre aux gardées"), command=self.keep_again)
        self.keep_btn.pack(side="left", padx=2)
        self.texts_btn = ttk.Button(line, text=tr("Textes du dossier") + "…", command=self.open_texts)
        self.texts_btn.pack(side="left", padx=2)
        self.letter_btn = ttk.Button(line, text=tr("Écrire la lettre…"), command=self.open_letter)
        self.letter_btn.pack(side="left", padx=2)

        mid = ttk.Frame(mine)
        mid.pack(fill="both", expand=True, padx=6, pady=4)
        cols = ("date", "company", "title", "activity", "result", "desc")
        heads = (
            tr("Date"),
            tr("Entreprise"),
            tr("Poste"),
            tr("Activité"),
            tr("Résultat"),
            tr("Description"),
        )
        widths = (90, 190, 300, 150, 95, 85)
        self.tree = ttk.Treeview(mid, columns=cols, show="headings",
                                 height=4)  # the least; it takes the free space
        for c, h, w in zip(cols, heads, widths):
            self.tree.heading(c, text=h)
            self.tree.column(c, width=theme.px(self, w), anchor="w", stretch=c in ("company", "title"))
        self.sorter = tables.Sorter(self.tree, {"date": tables.by_day})
        sb = ttk.Scrollbar(mid, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._show_choice())
        self.tree.bind("<Double-1>", lambda e: self.tree.identify_row(e.y) and self.edit_selected())
        self.tree.bind("<Return>", lambda _e: self.edit_selected())
        self._colour_rows()
        theme.on_change(self.tree, self._colour_rows)
        self.row_menu = tk.Menu(self, tearoff=False)
        # The right button is number 2 on macOS and 3 elsewhere.
        self.tree.bind("<Button-2>" if sys.platform == "darwin" else "<Button-3>", self._open_row_menu)

        for entries in (*self.menus.values(), self.forms_menu, self.row_menu):
            theme.colour_menu(entries)
        self.refresh_documents(self.cfg.get("document", "orp:fr"))

    def _colour_rows(self):
        """Give each line of the table the colour of its status."""
        for status, hue in theme.STATUS_HUES.items():
            # Most applications wait for an answer: only the others stand out.
            colours = {} if status == "applied" else {"foreground": theme.colour(self, "muted")} \
                if hue == "muted" else {"background": theme.colour(self, f"{hue}-head"),
                                        "foreground": theme.colour(self, f"{hue}-text")}
            self.tree.tag_configure(status, **colours)

    # ------------------------------------------------------------- helpers
    def unsaved(self) -> bool:
        """Whether something would be lost, or left half done, if the window closed now."""
        return self._busy or self.keeper.waiting() or any(
            isinstance(w, (EditWindow, settings.SettingsWindow, settings.Assistant)) and w.changed()
            for w in self.winfo_children())

    def _watch(self):
        """Show whether everything is saved, and whether something is being done."""
        saved = not self.unsaved()
        self.contour.show(saved)
        # In words too, for those who do not see the colours.
        text = {"": "", "good": "✓ " + tr("Tout est enregistré"),
                "bad": "● " + tr("Pas encore enregistré")}[self.contour.state]
        if self.state_lbl.cget("text") != text:
            self.state_lbl.configure(text=text, style=f"{self.contour.state or 'Muted'}.TLabel")
        self.star.turn(self._busy or self.loading or self.searching)
        self._notice_changes()
        self._watching = self.after(200, self._watch)

    def post(self, call):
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
        self.say(tr("Erreur inattendue: {error}").format(error=val or exc.__name__))
        self.say("".join(traceback.format_exception(exc, val, tb, limit=-3)))

    def say(self, msg: str):
        """Add a line to the log; safe from any thread."""
        def _do():
            self.log.configure(state="normal")
            self.log.insert("end", msg + "\n")
            self.log.see("end")
            self.log.configure(state="disabled")
        self.post(_do)

    def path(self) -> Path:
        """The workbook chosen by the user."""
        return Path(self.xlsx.get())

    def _persist(self):
        self.cfg.update(xlsx=self.xlsx.get(), outdir=self.outdir.get(), annex=self.annex.get(),
                        letters_dir=self.letters_dir.get(), auto_sync=self.auto_sync.get(),
                        canton=self.canton.get(), sign=self.sign.get(),
                        editable=self.editable.get(),
                        document=self.chosen().key, theme=self.theme.get(),
                        palette=self.palette.get(),
                        check_updates=self.check_updates.get(), language=i18n.current(),
                        daily_search=self.daily_search.get(),
                        ai_answer=self._answer_read, ai_texts=self._texts_read,
                        annex_texts=self.annex_texts.get())
        # Written elsewhere: by the settings window and by the search for updates.
        saved = config.load_config()
        self.cfg["store"] = saved.get("store", {})
        if "last_check" in saved:
            self.cfg["last_check"] = saved["last_check"]
        # These are in the storage. The file only has them until they were taken over from it.
        shared = {key: saved[key] for key in userdata.SHARED if key in saved}
        config.save_config({**{k: v for k, v in self.cfg.items() if k not in userdata.SHARED},
                            **shared})

    # ------------------------------------------------------- data in the storage
    def load_data(self, done=None):
        """Read the posts, the profile and the criteria from the storage, in a thread.

        Parameters
        ----------
        done : callable, optional
            Called without argument at the end, also if the storage could not be read.
        """
        if self.loading:
            return
        self.loading = True
        self._refresh_posts()

        def work():
            data, problem = None, ""
            try:
                data = self.keeper.load()
            except Exception as exc:  # noqa: BLE001 - shown; it can be tried again
                problem = str(exc) or type(exc).__name__
            self.post(lambda: finish(data, problem))

        def finish(data, problem):
            self.loading = False
            if data:
                self.use_data(data)
            else:
                self.say(tr("Vos annonces, votre profil et vos critères n'ont pas pu être lus. "
                            "{error}").format(error=problem))
                self._refresh_posts()
            if done:
                done()
        threading.Thread(target=work, daemon=True).start()

    def use_data(self, data: userdata.Data):
        """Show what was read from the storage."""
        self.box, self.profile, self.notes = data.box, data.profile, data.notes
        for window in self._text_windows():
            window.destroy()  # they belong to the other storage
        self.dossier = data.dossier
        self._anchor_texts()
        for key in userdata.SHARED:
            self.cfg.pop(key, None)
        self.cfg.update(data.settings)
        self.search = posts.Search.from_config(self.cfg)
        if data.imported:
            self.say(tr("Vos annonces, votre profil et vos critères sont maintenant dans le même "
                        "stockage que vos postulations. Les anciens fichiers sont gardés dans "
                        "{folder}.").format(folder=data.imported))
        self._refresh_posts()
        self._show_choice()
        self._read_letters()

    def has_data(self) -> bool:
        """Whether the data were read and are in use.

        The thread that reads them is done a moment before the window uses them. A page opened in
        between would show empty criteria, and saving it would replace the real ones.
        """
        return self.keeper.ready and not self.loading

    def data_ready(self) -> bool:
        """Whether the data were read. If not, tell the user and try again."""
        if self.has_data():
            return True
        if not self.loading:
            self.load_data()
        messagebox.showinfo(APP_NAME, tr(
            "Vos données ne sont pas encore lues. Réessayez dans un instant. Si cela dure, "
            "vérifiez « Réglages », « Stockage des données… »."))
        return False

    def _not_kept(self, exc: Exception):
        """Something could not be written; called from another thread."""
        self.say(tr("Vos derniers changements ne sont pas encore enregistrés. JobMarmot réessaiera "
                    "au prochain changement et à la fermeture. {error}").format(error=exc))

    def _keep_all(self) -> bool:
        """Write what still waits before the end. Returns False if the user wants to stay."""
        if not self.keeper.waiting():
            return True
        try:
            self.keeper.flush()
        except Exception as exc:  # noqa: BLE001 - the user decides
            return messagebox.askyesno(APP_NAME, tr(
                "Vos derniers changements n'ont pas pu être enregistrés. {error}\n\n"
                "Quitter quand même ?").format(error=exc), icon="warning")
        return True

    def _ensure_workbook(self) -> bool:
        p = self.path()
        if not p.exists() and not messagebox.askyesno(
                APP_NAME, tr("Le fichier\n{path}\nn'existe pas. Le créer ?").format(path=p)):
            return False
        self._make_workbook(p)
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
                self.post(failed)

        def target():
            try:
                res = work()
                if done:
                    self.post(lambda: done(res))
            except (workbook.RowNotFound, workbook.AlreadyThere) as exc:
                message = str(exc)  # exc itself is gone when the window shows it
                self.say(message)
                self.post(lambda: messagebox.showwarning(APP_NAME, message))
                error()
            except PermissionError:
                error()
                self.say(tr("Le fichier Excel est ouvert ailleurs: fermez-le puis recommencez."))
                self.post(lambda: messagebox.showwarning(
                    APP_NAME, tr("Fermez le fichier Excel puis recommencez.")))
            except Exception as exc:  # show everything to the user
                error()
                self.say(tr("Erreur: {error}").format(error=exc))
                self.say(traceback.format_exc(limit=3))
            finally:
                def fin():
                    self._busy = False
                    self.config(cursor="")
                self.post(fin)

        threading.Thread(target=target, daemon=True).start()

    # ------------------------------------------------------------- actions
    def _open_dir(self, d):
        Path(d).mkdir(parents=True, exist_ok=True)
        open_path(Path(d))

    def open_documents(self):
        """Open the folder that receives the documents of the month."""
        self._open_dir(self.outdir.get())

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
        self.open_btn.state(["!disabled" if one and (chosen[0].post_url or chosen[0].url) else "disabled"])
        for status, button in self.status_btns.items():
            useful = any(status_of(a) != status for a in chosen)
            button.state(["!disabled" if useful else "disabled"])
        self.keep_btn.state(["!disabled" if chosen else "disabled"])
        n = len(self.dossier.of(self.references(chosen[0]))) if one else 0
        self.texts_btn.configure(text=tr("Textes du dossier") + (f" ({n})…" if n else "…"))
        self.texts_btn.state(["!disabled" if one else "disabled"])
        self.letter_btn.state(["!disabled" if one else "disabled"])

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
        add(tr("Modifier…"), self.edit_btn, self.edit_selected)
        add(tr("Ouvrir l'annonce"), self.open_btn, self.open_link)
        menu.add_separator()
        for status, label in STATUS_LABELS.items():
            add(tr(label), self.status_btns[status], lambda s=status: self.set_status(s))
        menu.add_separator()
        add(tr("Textes du dossier") + "…", self.texts_btn, self.open_texts)
        add(tr("Écrire la lettre…"), self.letter_btn, self.open_letter)
        add(tr("Remettre aux gardées"), self.keep_btn, self.keep_again)
        menu.tk_popup(event.x_root, event.y_root)

    def open_link(self):
        """Open the job post of the chosen row."""
        chosen = self.selected()
        if chosen:
            self.open_post(chosen[0])

    def open_post(self, a: Application):
        """Open a post, at the employer if its address there is known."""
        if a.post_url or a.url:
            webbrowser.open(a.post_url or a.url)

    def edit_selected(self):
        """Open the chosen application in a window of its own."""
        chosen = self.selected()
        if len(chosen) != 1:
            return
        self.edit(chosen[0])

    def edit(self, a: Application):
        """Open an application in a window of its own."""
        window = self._editors.get(a.row)
        if window and window.winfo_exists():
            window.lift()
            window.focus_set()
            return
        self._editors[a.row] = EditWindow(
            self, a, lambda changes, done, failed: self.save_edits([(a, changes)], done, failed))

    # ------------------------------------------------- texts of the applications
    def references(self, item: Application | posts.Post) -> set[str]:
        """Every name of an application or a post, also those of the same post elsewhere."""
        names = dossier.references(item)
        for post in {**self.box.posts, **self.box.saved, **self.box.kept}.values():
            if post is not item and names & (more := dossier.references(post)):
                names |= more
        return names

    def open_texts(self):
        """Show the texts sent with the chosen application."""
        chosen = self.selected()
        if len(chosen) == 1:
            a = chosen[0]
            self.show_texts(f"{a.company} — {a.title}", a, a.key())

    def show_texts(self, title: str, item: Application | posts.Post, key: str):
        """Open the window with the texts of an application or a post."""
        if not self.data_ready():
            return
        names = self.references(item)
        if not self._lift(DossierWindow, names):
            DossierWindow(self, title, names, key)

    def _lift(self, kind: type, names: set[str]) -> bool:
        """Bring the window of this kind for a post to the front, if there is one."""
        for window in self._text_windows():
            if isinstance(window, kind) and window.names & names:
                window.lift()
                window.focus_set()
                return True
        return False

    def open_letter(self):
        """Write the letter for the chosen application."""
        chosen = self.selected()
        if len(chosen) == 1:
            self.write_letter(chosen[0], chosen[0], chosen[0].key())

    def write_letter(self, item: Application | posts.Post, job: Application, key: str,
                     language: str = ""):
        """Open the window in which a letter is written.

        Parameters
        ----------
        item : Application or Post
            What the letter is for.
        job : Application
            The same as an application.
        key : str
            Name under which its text is stored.
        language : str, optional
            Language of the post; by default it is guessed from its description.
        """
        if not self.data_ready():
            return
        names = self.references(item)
        if not self._lift(LetterWindow, names):
            LetterWindow(self, job, names, key, language or letterfields.guess_language(
                f"{job.title} {job.description}", i18n.current()))

    def letter_jobs(self) -> dict[str, Application]:
        """The applications and the posts kept, by every name of theirs; for the former letters."""
        found = {}
        for post in {**self.box.saved, **self.box.kept}.values():
            job = dataclasses.replace(posts.as_application(post, post.version(i18n.current())), date=None)
            found.update(dict.fromkeys(dossier.references(post), job))
        for a in self.apps:
            found.update(dict.fromkeys(dossier.references(a), a))
        return found

    def letter_options_changed(self):
        """The defaults of the letters were saved: the open ones use them."""
        for window in self._text_windows():
            if isinstance(window, LetterWindow):
                window.options_changed()

    def letter_templates_changed(self):
        """A template was added or deleted."""
        for window in self._text_windows():
            if isinstance(window, LetterWindow):
                window.templates_changed()

    def _text_windows(self) -> list[DossierWindow | LetterWindow]:
        return [w for w in self.winfo_children() if isinstance(w, (DossierWindow, LetterWindow))]

    def texts_changed(self, by: DossierWindow | LetterWindow | None = None):
        """Write the texts, and show them where they are seen; *by* has changed them."""
        self.keeper.keep_documents(self.dossier)
        for window in self._text_windows():
            if window is not by:
                window.keep()
                window.refresh()
        self._show_choice()
        self.posts_panel.show_texts_button()

    def _read_letters(self):
        """Store the text of the letters named in the workbook, in a thread."""
        folder = self._letters_folder()
        if folder is None or self._reading_letters or not self.has_data():
            return
        apps, known = [a for a in self.apps if a.letter], self.dossier
        if not apps:
            return
        self._reading_letters = True
        copy = dossier.Dossier(known.documents.values())

        def work():
            found = []
            try:
                found = dossier.read_letters(apps, folder, copy)
            except OSError as exc:  # e.g. a network drive that has gone
                self.say(str(exc))
            finally:
                self.post(lambda: finish(found))

        def finish(found):
            self._reading_letters = False
            if self.dossier is not known:
                self._read_letters()  # another storage was chosen meanwhile
                return
            new = sum(known.put(document, names) for document, names in found)
            if new:
                self.say(tr("Texte de {n} lettre(s) gardé avec les postulations.").format(n=new))
                self.texts_changed()
        threading.Thread(target=work, daemon=True).start()

    def use_ai_texts(self, text: str) -> int:
        """Keep the texts that an AI has written, and return their number.

        Raises
        ------
        ValueError
            If none can be used; the message is for the user.
        """
        # Posts that are only listed count too: one may have been put back meanwhile.
        items = [*self.box.saved.values(), *self.box.kept.values(), *self.box.posts.values(), *self.apps]
        known = [(names, item) for item in items if (names := dossier.references(item))]
        n = 0
        for document in dossier.read_answer(text):
            if any(document.application_uid in names for names, _ in known):
                n += 1
                names = next(self.references(item) for names, item in known
                             if document.application_uid in names)
                self.dossier.put(document, names)
        if not n:
            raise ValueError(tr("Ces textes ne vont avec aucune annonce connue."))
        self.texts_changed()
        return n

    def read_ai_texts(self):
        """Take over the texts that an AI working on this computer has left, if there are any."""
        answer = coverletters.new_answer(self._texts_read) if self.has_data() else None
        if not answer:
            return
        text, self._texts_read = answer
        self._persist()
        try:
            self.say(tr("{n} texte(s) de l'IA gardé(s) avec les annonces.").format(
                n=self.use_ai_texts(text)))
        except ValueError as exc:
            self.say(tr("Textes de l'IA non lus. {error}").format(error=exc))

    def _use_news(self, notes: dict[str, profiles.Note], documents: list[dossier.StoredText]):
        """Show what an AI with access to the database has written there."""
        if notes:
            self.notes |= notes
            self.keeper.keep_notes(self.notes)
            self._in_place(self._refresh_posts)
            self.say(tr("L'IA a jugé {n} annonce(s).").format(n=len(notes)))
        if documents:
            self.dossier.documents |= {d.uid: d for d in documents}
            self._anchor_texts()
            self.say(tr("{n} texte(s) repris de la base de données.").format(n=len(documents)))
            self.texts_changed()

    def _anchor_texts(self):
        """Store the texts of a post under its address, which stays when its site drops it.

        An AI that writes into the database only knows the key of the post.
        """
        stored = {d.application_uid for d in self.dossier.documents.values()}
        for post in {**self.box.posts, **self.box.saved, **self.box.kept}.values():
            if post.key in stored and (names := dossier.references(post) - {post.key}):
                self.dossier.move({post.key}, min(names))

    def _annex_chosen(self):
        """The letters are part of the annex, so they need it."""
        self.annex_texts_box.state(["!disabled" if self.annex.get() else "disabled"])
        self._persist()

    def add_application(self, blank: Application | None = None):
        """Open the window for an application that is not in the workbook yet.

        Parameters
        ----------
        blank : Application, optional
            What is known already, from a post; empty by default.
        """
        blank = blank or Application(date=dt.date.today(), assigned="non", mode="électronique",
                            result="en suspens", source=MANUAL_SOURCE, added=dt.date.today())

        def save(changes, done, failed):
            new = dataclasses.replace(blank, **changes)
            if self._busy:
                self.after(100, lambda: save(changes, done, failed))
                return
            path = self.path()

            def work():
                self._make_workbook(path)
                workbook.add_application(path, new)

            def finish(_result):
                self.say(
                    tr("Postulation ajoutée: {company} — {title}").format(
                        company=new.company, title=new.title
                    )
                )
                self.month.set(new.date.strftime("%Y-%m"))
                done()
                self._changed()
            self._run(tr("Nouvelle postulation"), work, finish, failed)
        window = EditWindow(self, blank, save, new=True)
        self._editors[-len(self._editors) - 1] = window  # it has no row yet

    def set_status(self, status: str):
        """Give the chosen applications another status."""
        self._change([(a, change_status(a, status)) for a in self.selected()
                      if status_of(a) != status])

    def keep_again(self):
        """Put the chosen applications back among the posts kept, e.g. after a wrong date.

        The row stays in the workbook without its dates, with what the user wrote there. It is
        completed when the post is applied to.
        """
        chosen = self.selected()

        def done():
            for a in chosen:
                self.box.keep_again(a.key())
                self.say(tr("{company} — {title}: remise parmi les annonces gardées.").format(
                    company=a.company, title=a.title))
            self.keeper.keep_decisions(self.box)
            # The posts kept are in the storage, so it is needed even without "at each start".
            self._sync_due = True
        self._change([(a, change_status(a, "saved")) for a in chosen], done)

    def _change(self, edits, done=None):
        """Save changes made in the table, unless one of the applications is open elsewhere."""
        if any(w.winfo_exists() for a, _ in edits if (w := self._editors.get(a.row))):
            messagebox.showinfo(
                APP_NAME,
                tr(
                    "Cette postulation est ouverte dans une autre fenêtre. "
                    "Changez son statut là-bas, ou fermez-la d'abord."
                ),
            )
        elif edits:
            self.save_edits(edits, done)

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
                parts = [
                    f"{tr(KEY_TO_HEADER[k])} « {self._short(getattr(a, k))} » → «"
                    f" {self._short(v)} »"
                    for k, v in changes.items()
                    if k != "at_status"
                ]
                self.say(f"{a.company}: {', '.join(parts) or tr(changes.get('at_status', ''))}")
                if changes.get("date"):
                    self.month.set(changes["date"].strftime("%Y-%m"))
            # A row typed by hand has no identity but its employer, title and date.
            moved = [self.dossier.move(dossier.references(a), dataclasses.replace(a, **changes).key())
                     for a, changes in edits if dataclasses.replace(a, **changes).key() != a.key()]
            if any(moved):
                self.texts_changed()
            if done:
                done()
            self._changed()
        self._run(tr("Modification"), lambda: workbook.save_edits(path, edits), finish, failed)

    @staticmethod
    def _short(value) -> str:
        text = value.strftime("%d.%m.%Y") if isinstance(value, dt.date) else tr(str(value or ""))
        text = " ".join(text.split())
        return text if len(text) <= 40 else text[:39] + "…"

    def _close_editors(self) -> bool:
        """Close the windows of applications; False if one holds changes to keep."""
        return all(window.close() for window in self._editors.values() if window.winfo_exists())

    def close(self):
        """Close the application, unless a window holds changes to keep.

        A step that is running may be writing the workbook, so its end is awaited. Who asks
        again meanwhile may close at once.
        """
        if self._busy:
            if self._closing:
                if messagebox.askyesno(APP_NAME, tr(
                        "JobMarmot n'a pas fini d'enregistrer. Quitter quand même ?"),
                        icon="warning"):
                    self.destroy()
                return
            self._closing = True
            self.say(tr("JobMarmot se fermera dès que tout sera enregistré."))
            self._close_when_done()
            return
        self._closing = False
        if self._close_editors():
            for window in self._text_windows():
                window.close()
            self.posts_panel.leave()
            if self._keep_all():
                self.destroy()

    def destroy(self):
        """Close the application without asking."""
        theme.cancel(self, self._watching)
        theme.cancel(self, self._following)
        super().destroy()

    def _close_when_done(self):
        if self._busy:
            self.after(100, self._close_when_done)
        else:
            self.close()

    def open_settings(self, page: type[settings.Page]):
        """Open one page of the settings, or bring it to the front."""
        if page in DATA_PAGES and not self.data_ready():
            return
        for window in self.winfo_children():
            if isinstance(window, settings.SettingsWindow) and isinstance(window.page, page):
                window.lift()
                return
        settings.SettingsWindow(self, page)

    def open_signature(self):
        """Open the window of the signature."""
        SignatureWindow(self, self._signature_changed)

    def open_assistant(self):
        """Ask the questions of the first start, with the present answers."""
        if not self._assistant_open():
            self._remember_assistant("open")  # asked again if the application is closed
            settings.Assistant(self, ASSISTANT_PAGES)

    def _assistant_open(self) -> bool:
        return any(isinstance(w, settings.Assistant) for w in self.winfo_children())

    def assistant_done(self):
        """Start the work once the assistant is closed."""
        self._remember_assistant("done")
        self._start()
        if self._search_due:
            self._search_due = False
            self.search_posts(asked=False)

    def _remember_assistant(self, state: str):
        self.cfg["assistant"] = state
        self._persist()

    def language_chosen(self):
        """Show everything in the language just chosen."""
        if any(isinstance(w, tk.Toplevel) and not isinstance(w, settings.Assistant)
               for w in self.winfo_children()):
            self.language.set(i18n.current())
            messagebox.showinfo(APP_NAME, tr("Fermez d'abord les autres fenêtres de JobMarmot."))
            return
        document, posts_shown = self.chosen().key, self.posts_shown()
        i18n.use(self.language.get())
        log = self.log.get("1.0", "end-1c")
        assistant = None
        for child in self.winfo_children():
            if isinstance(child, settings.Assistant):
                assistant = child
            else:
                child.destroy()
        self._build()
        self.log.configure(state="normal")
        self.log.insert("end", log)
        self.log.see("end")
        self.log.configure(state="disabled")
        self.refresh_documents(document)
        self.refresh_months()
        self.refresh_extension()
        if self._newer:
            self._announce(self._newer)
        if posts_shown:
            self.tabs.select(self.posts_panel)
        self._persist()
        if assistant:
            assistant.show()
            assistant.lift()

    def storage_changed(self):
        """Use the storage just chosen."""
        self.refresh_extension()
        # The applications already in the workbook go to the new storage.
        if self.path().exists() or not self._first_start:
            self.import_extension()

    def save_values(self, values: dict[str, str], done, failed):
        """Use other files, or write the name and AVS number in the workbook.

        Parameters
        ----------
        values : dict of str to str
            Any of ``xlsx``, ``outdir``, ``letters_dir``, ``name`` and ``avs``. A workbook
            that is new to the application keeps its own name and AVS number, unless
            they are given.
        done, failed : callable
            Called without argument at the end. After an error nothing is changed.
        """
        if self._busy:
            # A synchronisation may be writing the workbook.
            self.after(100, lambda: self.save_values(values, done, failed))
            return
        path = Path(values.get("xlsx") or self.xlsx.get())
        now = {"name": self.name.get(), "avs": self.avs.get()}

        def work():
            known = {"name": "", "avs": ""}
            if path.exists():
                known = workbook.load_workbook_data(path)[1]
            wanted = {key: values.get(key, known[key] or now[key]) for key in known}
            if wanted == known:
                return  # so that the files can be changed while Excel is open
            self._make_workbook(path)
            workbook.save_params(path, wanted["name"], wanted["avs"])
            self.say(tr("Nom et No AVS enregistrés dans l'Excel (feuille Paramètres)."))

        def finish(_result):
            for key, value in values.items():
                getattr(self, key).set(value)
            self.reload()
            done()
        self._run(tr("Réglages"), work, finish, failed)

    def _make_workbook(self, path: Path):
        """Create the workbook unless it exists."""
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            workbook.create_workbook(path)
            self.say(tr("Fichier créé: {path}").format(path=path))

    def reload(self):
        """Read the workbook again and refresh the table."""
        self._persist()
        if not self.path().exists():
            self.say(
                tr("Aucun fichier Excel à {path} — il sera créé au premier import.").format(
                    path=self.path()
                )
            )
            self.apps = []
            self.refresh_months()
            return
        try:
            self.apps, params = workbook.load_workbook_data(self.path())
        except Exception as exc:
            self.say(tr("Lecture de l'Excel impossible: {error}").format(error=exc))
            return
        self.name.set(params.get("name", ""))
        self.avs.set(params.get("avs", ""))
        self.refresh_months()

    def refresh_months(self):
        """Update the list of months, and what depends on the applications."""
        months = workbook.months_available(self.apps)
        self.month_box["values"] = months
        if months and self.month.get() not in months:
            self.month.set(months[0])
        self.refresh_table()
        self._refresh_posts()
        self.refresh_review()
        self._read_letters()

    def refresh_table(self):
        """Show the applications of the selected month; the choice is kept."""
        chosen = {a.row for a in self.selected()}
        self.tree.delete(*self.tree.get_children())
        self._row_apps = {}
        rows = workbook.apps_for_month(self.apps, self.month.get()) if self.month.get() else []
        for a in rows:
            iid = self.tree.insert("", "end", values=(
                a.date.strftime("%d.%m.%Y"), a.company, a.title,
                (tr(a.activity) + (f" {a.rate}%" if a.rate else "")).strip(),
                tr("retirée") if status_of(a) == "withdrawn" else tr(a.result),
                tr("oui") if a.description else "—"), tags=[status_of(a)])
            self._row_apps[iid] = a
        self.sorter.apply()
        self.tree.selection_set([i for i, a in self._row_apps.items() if a.row in chosen])
        if self.tree.selection():
            self.tree.see(self.tree.selection()[0])
        self._show_choice()
        self._show_count(len(rows))

    def _show_count(self, n: int):
        """Show how far the document of the month is; its next step is the blue button."""
        files = documents.existing(Path(self.outdir.get()), self.month.get())
        self.generate_btn.configure(style="TButton" if files else "Accent.TButton")
        self.folder_btn.configure(style="Accent.TButton" if files else "TButton")
        self.folder_btn.state(["!disabled" if files else "disabled"])
        if files:
            day = dt.date.fromtimestamp(max(f.stat().st_mtime for f in files))
            self.count_lbl.configure(text=tr("{n} postulation(s) · PDF généré le {date}").format(
                n=n, date=day.strftime("%d.%m.")))
            return
        size = {"orp": ROWS_PER_FORM, "list": n}.get(self.chosen().kind) or next(
            (f.rows for f in pdfforms.saved_forms() if f.title == self.chosen().name), 0) or n
        forms = (n + size - 1) // size if n else 0
        self.count_lbl.configure(
            text=(
                tr("{n} postulation(s) · {forms} PDF à générer").format(n=n, forms=forms)
                if n else ""
            )
        )

    def _merge(self, path: Path, new_apps, origin):
        if not new_apps:
            self.say(tr("Aucune postulation trouvée ({origin}).").format(origin=origin))
            return
        if not path.exists():
            workbook.create_workbook(path)
        added, updated = workbook.merge_into_workbook(path, new_apps)
        self.say(
            tr("{origin}: {n} lue(s), {added} ajoutée(s), {updated} complétée(s).").format(
                origin=origin, n=len(new_apps), added=added, updated=updated
            )
        )

    def _first_load(self):
        try:
            browsers.link_at_start()
        except OSError as exc:
            self.say(tr("Le navigateur n'a pas pu être relié: {error}").format(error=exc))
        self.reload()
        self.refresh_extension()
        self.load_data(self.open_assistant if self._first_start else self._start)

    def _start(self):
        """What is done at each opening, once the settings are known."""
        self._first_start = False
        if self.auto_sync.get() and browsers.is_registered():
            self.import_extension()
        self._daily_update_check()
        self.read_ai_answer()
        self.read_ai_texts()
        self.show_posts_bar()
        if self.has_data() and self.daily_search.get() \
                and self.box.last != dt.date.today().isoformat():
            self.search_posts(asked=False)

    def refresh_extension(self):
        """Show in the window whether the browser can reach the application."""
        backend = tr(config.BACKENDS[config.store_settings()["backend"]])
        self.ext_lbl.configure(
            text=(
                tr("Navigateur relié · {backend}").format(backend=backend)
                if browsers.is_registered()
                else tr("Le navigateur n'est pas encore relié")
            )
        )

    def _theme_chosen(self):
        """Show the theme at once, and keep it."""
        self._show_theme()
        self._persist()

    def _show_theme(self):
        self._dark = theme.means_dark(self.theme.get())
        theme.apply(self, self.theme.get(), self.palette.get())

    def _follow_system(self):
        """Change the theme when the desktop does, for example in the evening."""
        if theme.means_dark(self.theme.get()) != self._dark:
            self._show_theme()
        self._following = self.after(SYSTEM_EVERY, self._follow_system)

    def _notice_changes(self):
        """Read the storage again once the browser has changed it.

        The bridge leaves a signal after each change. Coming back to the window counts too: an
        older bridge leaves none, and a database may be changed from another computer.
        """
        signal, focused = config.last_signal(), bool(self.tk.call("focus"))
        if focused and not self._focused:
            self.read_ai_answer()
            self.read_ai_texts()
        if signal != self._signal or focused and not self._focused:
            self._look_due = True
        self._signal, self._focused = signal, focused
        if self._busy or self._looking or not self.has_data():
            return
        if self._look_due:
            self._look_due = False
            self._read_saved()
        # An open editor remembers the number of its row, which a synchronisation may change.
        elif self._sync_due and not any(w.winfo_exists() for w in self._editors.values()):
            self._sync_due = False
            self.import_extension(asked=False)

    def _read_saved(self):
        """Show the posts saved in the browser meanwhile, in a thread."""
        self._looking = True
        box, synced = self.box, self._synced

        def work():
            records, problem, news = None, "", None
            try:
                with open_store() as store:
                    records = store.list()
                news = self.keeper.news()
            except Exception as exc:  # noqa: BLE001 - shown; the next change tries again
                problem = str(exc) or type(exc).__name__
            self.post(lambda: finish(records, problem, news))

        def finish(records, problem, news):
            self._looking = False
            if news and self.keeper.ready and not self.loading:
                self._use_news(*news)
            if records is None:
                self.say(tr("Base de données inaccessible. {error}").format(error=problem))
                return
            if self._busy or self.box is not box or self._synced is not synced:
                self._look_due = True  # something newer was read, or soon will be
                return
            saved = userdata.saved_posts(records)
            if saved != self.box.saved:
                self.box.saved = saved
                self._in_place(self._refresh_posts)
            if self.auto_sync.get() and browsers.is_registered() \
                    and self._applications(records) != synced:
                self._sync_due = True
        threading.Thread(target=work, daemon=True).start()

    @staticmethod
    def _applications(records: list[dict[str, str]]) -> dict[str, str]:
        """The time of the last change of each application; posts only saved are left out."""
        waiting = userdata.saved_posts(records)
        return {r["uid"]: r["updated_at"] for r in records if r["uid"] not in waiting}

    def _in_place(self, show):
        """Call *show*, which fills the lists again, without moving the text being read."""
        panel = self.posts_panel
        before, top = panel.chosen(), panel.text.index("@0,0")
        show()

        def restore():
            after = panel.chosen()
            if before and after and before.post.key == after.post.key:
                panel.text.yview(top)
        restore()
        # Tk announces the line chosen again a moment later, and the panel then writes the text anew.
        self.after(1, restore)

    def import_extension(self, asked: bool = True):
        """Bring the workbook and the extension's records to the same state.

        Parameters
        ----------
        asked : bool, default True
            False when a change in the browser is the reason. No window then interrupts the user
            if Excel holds the file; the next change or return to the window tries again.
        """
        path = self.path()

        def work():
            try:
                with open_store() as store:
                    report = sync.sync_store(path, store)
                    records = store.list()
            except StoreError as exc:
                self.say(tr("Base de données inaccessible. {error}").format(error=exc))
                return
            except PermissionError:
                if asked:
                    raise
                self.say(tr("Le fichier Excel est ouvert ailleurs: fermez-le puis recommencez."))
                return
            for line in report.messages:
                self.say(line)
            self.say(tr("Extension: {summary}.").format(summary=report.summary()))
            self.post(lambda: use(records))

        def use(records):
            self.box.saved = userdata.saved_posts(records)
            self._synced = self._applications(records)
        self._run(tr("Synchronisation avec l'extension"), work,
                  lambda _: self._in_place(self.reload))

    def _letters_folder(self) -> Path | None:
        d = Path(self.letters_dir.get())
        return d if d.is_dir() else None

    def _report_letters(self, path: Path, folder: Path):
        """Complete the workbook from the letters and print the report."""
        for line in workbook.apply_letters(path, folder):
            self.say(line)

    def import_csv(self):
        """Import a CSV of the extension or of another tracker."""
        f = filedialog.askopenfilename(title=tr("Export CSV (extension ou autre outil de suivi)"),
                                       filetypes=[("CSV", "*.csv"), (tr("Tous"), "*.*")])
        if not f:
            return

        path, folder = self.path(), self._letters_folder()

        def work():
            if importers.is_records_file(Path(f)):
                # Written by the extension: full records, with every date.
                from .storage.csvfile import CSVStore
                report = sync.sync_store(path, CSVStore(Path(f)), push=False)
                for line in report.messages:
                    self.say(line)
                self.say(tr("CSV de l'extension: {summary}.").format(summary=report.summary()))
                return
            apps = importers.read_tracker_csv(Path(f))
            if folder is not None:
                # Letter dates replace the "saved on" dates of Job Tracker
                # before the rows are written, since merging never overwrites.
                n = workbook.prefer_letter_dates(apps, folder)
                if n:
                    self.say(
                        tr("{n} postulation(s) datée(s) d'après leur lettre de motivation.").format(
                            n=n
                        )
                    )
            self._merge(path, apps, "CSV")
            if folder is not None and path.exists():
                self._report_letters(path, folder)
        self._run(tr("Import CSV"), work, lambda _: self._changed())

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
            self.say(
                tr("Dossier des lettres introuvable: {folder}").format(
                    folder=self.letters_dir.get()
                )
            )
            return
        self._run(tr("Lettres de motivation"), lambda: self._report_letters(path, folder),
                  lambda _: self._changed())

    def fetch_descriptions(self):
        """Fetch the missing descriptions from LinkedIn."""
        if not self.path().exists():
            return
        todo = [a for a in self.apps if a.source != EXAMPLE_SOURCE
                and not a.description and linkedin_job_id(a.url)]
        if not todo:
            self.say(tr("Toutes les postulations LinkedIn ont déjà une description."))
            return
        path = self.path()

        def work():
            done = []
            for i, a in enumerate(todo, 1):
                ok = linkedin.enrich_from_linkedin(a)
                self.say(
                    f"[{i}/{len(todo)}] {a.company or '?'} — {a.title or a.url}: "
                    + (
                        "ok"
                        if a.description
                        else tr("pas de description (offre fermée ou connexion requise)")
                    )
                )
                if ok:
                    done.append(a)
            if done:
                workbook.update_rows(path, done, ("description", "company", "title", "address",
                                                 "activity", "rate"))
            self.say(tr("{n} description(s) enregistrée(s).").format(n=len(done)))
        self._run(tr("Descriptions LinkedIn"), work, lambda _: self.reload())

    def complete_records(self):
        """Complete what is saved from the employers' own sites, see :mod:`jobmarmot.completion`."""
        path = self.path()
        lookup = self.jobroom_options()["lookup"]

        def work():
            try:
                with open_store() as store:
                    # First, so that the rows of the workbook are in the storage as well.
                    sync.sync_store(path, store)
                    changed, waiting = completion.complete(store, self.say, lookup)
                    if changed:
                        sync.sync_store(path, store)
            except StoreError as exc:
                self.say(tr("Base de données inaccessible. {error}").format(error=exc))
                return
            self.say(tr("{n} postulation(s) ou annonce(s) complétée(s).").format(n=changed))
            if waiting:
                self.say(tr("{n} ne sont connues que par LinkedIn, Indeed ou un autre site d'emploi, "
                            "que JobMarmot ne lit pas. Ouvrez l'annonce, puis cliquez sur le bouton "
                            "JobMarmot du navigateur:").format(n=len(waiting)))
                for r in waiting[:30]:
                    self.say(f"  {r['company'] or '?'} — {r['title']}: {r['url']}")
        self._run(tr("Compléter depuis les sites des employeurs"), work, lambda _: self.reload())

    # ----------------------------------------------------------- new posts
    def matches(self) -> list[posts.Match]:
        """The posts that fit and wait for a decision, the best first.

        What an AI has said counts more than the comparison with the profile, which counts
        more than the words searched.
        """
        found = self.box.matches(self.search, self.apps, i18n.current(), suits=self._suits)
        return sorted(found, key=self._rank, reverse=True) if self.profile else found

    def _rank(self, found: posts.Match) -> int:
        note = self.notes.get(found.post.key)
        return note.score if note else self.profile.fit(found.post).score

    def _suits(self, post: posts.Post) -> bool:
        """Whether to show a post that holds none of the words searched."""
        note = self.notes.get(post.key)
        if note:
            return note.score >= profiles.GOOD
        return bool(self.profile and self.search.by_profile
                    and self.profile.fit(post).score >= profiles.GOOD)

    def settled_posts(self) -> int:
        """See :meth:`jobmarmot.posts.PostBox.settled`."""
        return self.box.settled(self.search, self.apps, i18n.current(), suits=self._suits)

    def chosen_posts(self, which: str) -> list[posts.Match]:
        """The posts kept, in preparation or dismissed; see :meth:`jobmarmot.posts.PostBox.chosen`."""
        return self.box.chosen(which, self.search, self.apps, i18n.current())

    def posts_shown(self) -> bool:
        """Whether the tab with the posts found is open."""
        return self.tabs.select() == str(self.posts_panel)

    def open_posts(self):
        """Show the posts found; the first time, ask what to look for."""
        self.tabs.select(self.posts_panel)
        if self.has_data() and not self.search.words:
            self.open_settings(SearchPage)

    def _tab_changed(self):
        if self.posts_shown():
            self.read_ai_answer()
        else:
            self.posts_panel.leave()
        self._refresh_posts()

    def _refresh_posts(self):
        self.posts_panel.refresh()
        self.show_posts_bar()

    def show_posts_bar(self):
        """Tell how many posts wait: on the tab, and those never seen at the top."""
        found = self.matches()
        self.tabs.tab(self.posts_panel, text=tr("Annonces trouvées")
                      + (f" ({len(found)})" if found else ""))
        n = 0 if self.posts_shown() else len(self.box.unseen(found))
        if n:
            self.posts_lbl.configure(text=tr("{n} nouvelle(s) annonce(s) pour vous.").format(n=n))
            self.posts_bar.pack(fill="x", padx=10, pady=(6, 0), before=self.tabs)
        else:
            self.posts_bar.pack_forget()

    # ------------------------------------------------------------- profile
    def profile_changed(self, profile: profiles.Profile | None):
        """Use another profile, or none. What an AI said of the old one is dropped."""
        if profile:
            profile.updated = profile.updated or dt.date.today().isoformat()
        self.profile, self.notes = profile, {}
        self.keeper.keep_profile(profile)
        self.keeper.keep_notes({})
        self._refresh_posts()

    def show_by_profile(self, wanted: bool):
        """Show posts without any of the words searched too, or not."""
        self._use_search(dataclasses.replace(self.search, by_profile=wanted))
        self._refresh_posts()

    def _use_search(self, search: posts.Search):
        self.search = search
        self.keeper.keep_settings({"search": dataclasses.asdict(search)})

    def remember(self, **values):
        """Keep settings that go with the data, see :data:`jobmarmot.userdata.SHARED`."""
        self.cfg.update(values)
        self.keeper.keep_settings(values)

    def choose_chatbot(self, bot: chatbots.Chatbot):
        """Open this chat from now on, and keep its address if it is a new one."""
        if bot not in chatbots.known(self.cfg):
            self._keep_chatbots([*chatbots.known(self.cfg), bot])
        self.remember(chatbot=bot.url)

    def forget_chatbot(self, bot: chatbots.Chatbot):
        """Remove a chat that the user has added."""
        self._keep_chatbots([b for b in chatbots.known(self.cfg) if b != bot])

    def _keep_chatbots(self, bots: list[chatbots.Chatbot]):
        self.remember(chatbots=[b.url for b in bots if b not in chatbots.CHATBOTS])

    def ai_desktop(self) -> bool:
        """Whether the chosen AI is an application on this computer."""
        return chatbots.chosen(self.cfg).desktop

    def open_chat(self, text: str, folder: Path | None = None, files: Sequence[str] = (),
                  letter: bool = False, answer: str = "") -> str:
        """Open the chosen chat with a text: by a link, or left there for the extension.

        Parameters
        ----------
        text, folder, files, letter
            See :func:`jobmarmot.chatbots.leave`.
        answer : str, optional
            Name of the file in which an AI with access to the folder writes its answer.

        Returns
        -------
        str
            What the user has to do now.

        Raises
        ------
        OSError
            If the text cannot be left for the extension.
        """
        bot = chatbots.chosen(self.cfg)
        if bot.takes_folder and answer:
            text += " " + tr("Écrivez votre réponse dans le fichier {name} de ce dossier. N'y changez "
                             "aucun autre fichier.").format(name=answer)
        self.clipboard_clear()  # for a browser without the extension, or a project
        self.clipboard_append(text)
        if not bot.desktop:
            chatbots.leave(bot, text, folder, files, letter)
            webbrowser.open(bot.url)
            return tr("Sur la page de {name}, connectez-vous si nécessaire, puis cliquez sur le "
                      "bouton JobMarmot du navigateur. Sans l'extension, collez le texte, qui est "
                      "déjà copié. Ajoutez ensuite les fichiers.").format(name=bot.name)
        opened = chatbots.open_app(chatbots.app_link(bot, text, folder))
        if folder and not (opened and bot.takes_folder):
            self.open_path(folder)
        if not opened:
            return tr("Claude Desktop ne s'est pas ouvert. Est-il installé ? Les fichiers sont "
                      "prêts dans le dossier {folder}, et le texte à envoyer est copié.").format(
                          folder=folder)
        if bot.takes_folder:
            return tr("Dans Claude Desktop, acceptez le dossier et ajoutez vos propres documents si "
                      "nécessaire. Relisez le texte et envoyez-le. JobMarmot lit la réponse quand vous "
                      "revenez dans sa fenêtre.")
        return tr("Dans le projet, collez le texte, qui est déjà copié, et glissez-y les fichiers du "
                  "dossier qui vient de s'ouvrir. Rapportez ensuite la réponse ici.")

    def open_path(self, path: Path):
        """Open a file or a folder with the program of the system."""
        open_path(path)

    def posts_for_ai(self) -> list[posts.Match]:
        """The posts an AI has not judged yet, the most promising first."""
        def related(post):
            return self.profile.fit(post).score >= profiles.RELATED
        found = self.box.matches(self.search, self.apps, i18n.current(), suits=related)
        found = [*self.chosen_posts("preparing"), *self.chosen_posts("kept"), *sorted(
            found, key=lambda m: self.profile.fit(m.post).score, reverse=True)]
        return [m for m in found if m.post.key not in self.notes][:profiles.MOST]

    def export_for_ai(self) -> int:
        """Write the files for an AI, and return the number of posts in them."""
        found = self.posts_for_ai()
        # What was only saved from a post is no application yet.
        sent = [a for a in self.apps if a.date and a.source != EXAMPLE_SOURCE]
        profiles.export(self.profile, found, sent, i18n.current(), len(self.box.posts),
                        profiles.ai_folder(self.ai_desktop()))
        return len(found)

    def use_ai_answer(self, text: str) -> int:
        """Keep what an AI has answered, and return the number of posts it judged.

        Raises
        ------
        ValueError
            If the answer cannot be used; the message is for the user.
        """
        notes = profiles.read_notes(text)
        known = notes.keys() & {*self.box.posts, *self.box.kept, *self.box.saved}
        if not known:
            raise ValueError(tr("La réponse ne juge aucune annonce connue."))
        self.notes |= notes
        self.keeper.keep_notes(self.notes)
        self._refresh_posts()
        return len(known)

    def read_ai_answer(self):
        """Read the answer that an AI working on this computer has left, if there is one."""
        answer = profiles.new_answer(self._answer_read)
        if not answer or not self.profile:
            return
        text, self._answer_read = answer
        self._persist()
        try:
            self.say(tr("L'IA a jugé {n} annonce(s).").format(n=self.use_ai_answer(text)))
        except ValueError as exc:
            self.say(tr("Réponse de l'IA non lue. {error}").format(error=exc))

    # -------------------------------------------------------------- search
    def search_changed(self, search: posts.Search):
        """Use other criteria, and search with them unless only the filters changed."""
        before = self.search
        self._use_search(search)
        removed = ({s["url"] for s in before.sites} - {s["url"] for s in search.sites}
                   | set(before.on) - set(search.on))
        if removed:
            self.box.forget(removed)
            self.keeper.keep_posts(self.box)
        self._refresh_posts()
        if search.words and (search.words != before.words or moresites.chosen(search) - moresites.chosen(before)):
            if self._assistant_open():
                self._search_due = True  # its next page may change the sites
            else:
                self.search_posts()

    def search_posts(self, asked: bool = True):
        """Read the sites in the background; the window can be used meanwhile.

        Parameters
        ----------
        asked : bool, default True
            Whether the user has asked for it. The tab with the posts is then opened, or the
            criteria if there are none yet. Otherwise the search runs unnoticed.
        """
        if self.searching or not (self.has_data() or asked and self.data_ready()):
            return
        if not self.search.words:
            if asked:
                self.open_settings(SearchPage)
            return
        self.searching = True
        if asked:
            self.tabs.select(self.posts_panel)
        self._refresh_posts()
        self.say("— " + tr("Recherche d'annonces") + "…")
        search, known = self.search, dict(self.box.posts)

        def work():
            found, problem = None, ""
            try:
                found = sources.read_all(known, search, self.say)
            except Exception as exc:  # noqa: BLE001 - shown; the search can be tried again
                problem = tr("Erreur: {error}").format(error=exc)
            self.post(lambda: finish(found, problem))

        def finish(found, problem):
            self.searching = False
            if problem:
                self.say(problem)
            if found is not None:
                self.box.replace(found)
                self.keeper.keep_posts(self.box)
                if self.profile and profiles.ai_folder(self.ai_desktop()).is_dir():
                    self.export_for_ai()  # an AI on this computer may look at them by itself
                self.say(tr("{n} annonce(s) à voir dans l'onglet « Annonces trouvées ».").format(
                    n=len(self.matches())))
                settled = self.settled_posts()
                if settled:
                    self.say(tr("{n} annonce(s) correspondent, mais vous y avez déjà postulé, ou "
                                "vous les avez gardées ou écartées.").format(n=settled))
            self._refresh_posts()
            if found is not None and (
                    self.search.words, self.search.sites, moresites.chosen(self.search)) != (
                    search.words, search.sites, moresites.chosen(search)):
                self.search_posts(asked=False)  # changed meanwhile
        threading.Thread(target=work, daemon=True).start()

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

    def choose_canton(self, code: str):
        """Keep the canton, and select the document used there."""
        self.canton.set(code)
        if code:
            self.refresh_documents(documents.for_canton(code, i18n.current()).key)
        self._document_changed()

    def _document_changed(self):
        self._persist()
        self.refresh_table()

    def _fill_forms_menu(self):
        """Offer what can be done now, each time the menu opens."""
        menu, chosen = self.forms_menu, self.chosen()
        menu.delete(0, "end")
        menu.add_command(label=tr("Ajouter un formulaire PDF…"), command=self.add_form)
        if chosen.kind == "custom":
            menu.add_command(
                label=tr("Modifier « {name} »…").format(name=chosen.name), command=self.edit_form
            )
            menu.add_command(
                label=tr("Supprimer « {name} »").format(name=chosen.name), command=self.delete_form
            )
        menu.add_separator()
        menu.add_command(label=tr("Ajouter le PDF reçu de l'ORP…"), command=self.add_received)
        for lang in form.OFFICIAL_LANGUAGES[1:]:
            menu.add_command(label=tr("Ajouter le 716.007 officiel en {language}…").format(
                language=tr(texts.LANGUAGES[lang])),
                             command=lambda x=lang: self.add_official(x))

    def _map_form(self, source: Path, own=None):
        def saved(new):
            self.say(
                tr("Formulaire enregistré: {title} ({n} champs).").format(
                    title=new.title, n=len(new.entries)
                )
            )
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
        f = filedialog.askopenfilename(
            title=tr("Formulaire PDF à remplir"), filetypes=[("PDF", "*.pdf")]
        )
        if f:
            self._map_form(Path(f))

    def add_received(self):
        """Keep the PDFs an ORP sent, each for the month printed on it."""
        files = filedialog.askopenfilenames(
            title=tr("PDF reçus de l'ORP, un par mois"), filetypes=[("PDF", "*.pdf")]
        )
        months = []
        for f in files:
            try:
                months.append(orppdf.add(Path(f)))
            except (ValueError, OSError) as exc:
                messagebox.showwarning(APP_NAME, f"{Path(f).name}\n\n{exc}")
        if months:
            for month in months:
                self.say(tr("PDF de l'ORP ajouté pour {month}. Il sera rempli tel quel, avec son "
                            "code-barres.").format(month=month))
            self.refresh_documents("orp:fr")
            self._document_changed()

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
        if own and messagebox.askyesno(
            APP_NAME,
            tr(
                "Supprimer « {title} » de JobMarmot ?\nVotre fichier d'origine n'est pas touché."
            ).format(title=own.title),
        ):
            pdfforms.delete(own)
            self.refresh_documents("orp:fr")
            self._document_changed()

    def add_official(self, lang: str) -> bool:
        """Add the official form of another language; returns whether it is there."""
        name = tr("716.007 en {language}").format(language=tr(texts.LANGUAGES[lang]))
        if not messagebox.askokcancel(APP_NAME, (
                tr("Le formulaire {name} n'est pas fourni avec JobMarmot. Il "
                   "suffit de l'ajouter une fois.\n\nLa page de "
                   "l'assurance-chômage va s'ouvrir. Enregistrez-y le formulaire "
                   "716.007, puis choisissez ici le fichier enregistré.").format(name=name))):
            return False
        webbrowser.open(form.OFFICIAL_PAGES[lang])
        f = filedialog.askopenfilename(
            title=tr("Formulaire {name}").format(name=name), filetypes=[("PDF", "*.pdf")]
        )
        if not f:
            return False
        try:
            form.add_official(lang, Path(f))
        except (ValueError, OSError) as exc:
            messagebox.showwarning(APP_NAME, str(exc))
            return False
        self.say(tr("Formulaire {name} ajouté.").format(name=name))
        return True

    def _avs_changed(self, *_args):
        """Tick or untick the AVS number with the settings, until the user has chosen."""
        if "with_avs" not in self.cfg:
            self.with_avs.set(bool(self.avs.get().strip()))

    def _choose_avs(self):
        self.cfg["with_avs"] = self.with_avs.get()
        self._persist()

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
            messagebox.showinfo(
                APP_NAME, tr("Aucun mois disponible: importez d'abord des postulations.")
            )
            return
        folder = [self.path().parent]
        if document.kind == "orp" and form.official_form(document.name, folder) is None \
                and not self.add_official(document.name):
            return
        if self.sign.get() and not signature.signature_path().exists():
            messagebox.showinfo(APP_NAME, tr("Enregistrez d'abord votre signature."))
            SignatureWindow(self, self._signature_changed)
            return
        params = {"name": self.name.get().strip(), "avs": self.avs.get().strip()}
        # Not asked for a number that the user has chosen to leave out.
        unwanted = not self.cfg.get("with_avs", True)
        missing = [w for w, key in ((tr("le nom"), "name"), (tr("le No AVS"), "avs"))
                   if not params[key] and (key == "name" or document.kind == "orp" and not unwanted)]
        if unwanted:
            params["avs"] = ""
        if missing:
            answer = messagebox.askyesnocancel(
                APP_NAME, tr("Il manque {what}. Compléter maintenant ?\n\n« Non » génère le "
                             "document sans cela.").format(what=tr(" et ").join(missing)))
            if answer:
                self.open_settings(settings.PersonPage)
            if answer is not False:
                return
        blank = [a for a in workbook.apps_for_month(self.apps, m) if not a.activity]
        if blank:
            self.say(tr("Attention: {n} ligne(s) sans « Activité » (plein temps / temps "
                        "partiel).").format(n=len(blank)))
        # Only for those who receive such PDFs: the others have nothing to add.
        if document.key == "orp:fr" and orppdf.any_kept() and not orppdf.path_for(m).exists():
            self.say(tr("Attention: pas de PDF de l'ORP pour {month}. Le formulaire vierge, sans "
                        "code-barres, est utilisé.").format(month=m))
        self._persist()

        apps, out, annex, signed = self.apps, Path(self.outdir.get()), self.annex.get(), self.sign.get()
        if annex and self.annex_texts.get():
            for window in self._text_windows():
                window.keep()
            apps = [dataclasses.replace(a, documents=tuple(
                d for d in self.dossier.of(self.references(a)) if d.kind != "cv"))
                for a in workbook.apps_for_month(apps, m)]
        editable = self.editable.get()  # read here: Tk is not to be used in the other thread

        def work():
            return documents.generate(document, apps, params, m, out, annex, signed, folder,
                                      editable)

        def done(files):
            for f in files:
                self.say(tr("PDF créé: {path}").format(path=f))
            self.refresh_table()
            if files:
                open_path(files[0])
        self._run(f"{document.label}, {m}", work, done)

    def jobroom_options(self) -> dict:
        """What the user wants written in the Job-Room, see :data:`jobmarmot.jobroom.DEFAULTS`."""
        return jobroom.options(self.cfg.get("jobroom"))

    def open_review(self):
        """Show what the applications lack for the Job-Room."""
        if self._review and self._review.winfo_exists():
            self._review.lift()
            self._review.focus_set()
        else:
            self._review = ReviewWindow(self)

    def refresh_review(self):
        """Show the current applications in the window of :meth:`open_review`, if it is open."""
        if self._review and self._review.winfo_exists():
            self._review.refresh()

    def prepare_jobroom(self):
        """Hand the selected month to the extension, for the site of the ORP."""
        if not self.month.get():
            messagebox.showinfo(
                APP_NAME, tr("Aucun mois disponible: importez d'abord des postulations.")
            )
            return
        apps, month = self.apps, self.month.get()
        chosen = self.jobroom_options()
        lacking = sum(bool(jobroom.gaps(a, chosen)[0]) for a in workbook.apps_for_month(apps, month))

        def done(n):
            self.say(
                tr(
                    "{n} postulation(s) de {month} prêtes pour Job-Room. Dans le "
                    "navigateur, ouvrez job-room.ch, « Recherches d'emploi », le "
                    "mois, puis « Saisir », et cliquez sur le bouton JobMarmot."
                ).format(n=n, month=month)
            )
            if lacking:
                self.say(tr("Attention: il manque des données obligatoires à {n} d'entre elles "
                            "(« Vérifier pour Job-Room… »).").format(n=lacking))
            if not browsers.is_registered():
                self.say(tr("Attention: le navigateur n'est pas encore relié "
                         "(« Réglages », « Navigateur et extension… »)."))
        self._run(tr("Préparer Job-Room"), lambda: jobroom.prepare(apps, month), done)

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
                self.say(tr("JobMarmot {version} est disponible: cliquez sur « Mettre à "
                            "jour… ».").format(version=release.version))
                self.post(lambda: self._announce(release))
        threading.Thread(target=work, daemon=True).start()

    def _announce(self, release: update.Release):
        """Show the line with the button that installs a newer version."""
        self._newer = release
        self.update_lbl.configure(
            text=tr("{app} {version} est disponible.").format(app=APP_NAME, version=release.version)
        )
        self.update_btn.configure(text=tr("Mettre à jour…"))
        self.update_bar.pack(fill="x", padx=10, pady=(6, 0), before=self.tabs)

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
                self.say(
                    tr("JobMarmot est à jour (version {version}).").format(version=__version__)
                )
                messagebox.showinfo(
                    APP_NAME,
                    tr("JobMarmot est à jour (version {version}).").format(version=__version__),
                )
            elif not (update.installed() and update.installer_name(found)):
                if messagebox.askyesno(
                    APP_NAME,
                    tr(
                        "La version {version} est disponible (vous avez la "
                        "{mine}).\n\nOuvrir la page de téléchargement ?"
                    ).format(version=found.version, mine=__version__),
                ):
                    webbrowser.open(found.page)
            elif messagebox.askyesno(
                APP_NAME,
                tr(
                    "La version {version} est disponible (vous avez la "
                    "{mine}).\n\nFermez le navigateur, puis répondez Oui: "
                    "JobMarmot télécharge l'installateur, le vérifie et se ferme."
                ).format(version=found.version, mine=__version__),
            ):
                self._install(found)
        self._run(tr("Recherche d'une nouvelle version"), work, done)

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
                messagebox.showwarning(
                    APP_NAME, tr("L'installateur n'a pas pu démarrer: {error}").format(error=exc)
                )
                return
            self.destroy()
        # Not at once: the step that ends the search is still running.
        self.after(
            200,
            lambda: self._run(
                tr("Téléchargement de la version {version}").format(version=release.version),
                work,
                done,
            ),
        )


def main() -> int:
    """Open the window; returns when it is closed."""
    App().mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
