"""Window in which a cover letter is written for one post, and the page with its defaults."""

from __future__ import annotations

import dataclasses
import datetime as dt
import re
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import completion, dossier, i18n, letterfields, letterfiles, lettertemplates, registers, theme
from .addresses import split
from .i18n import mark, tr
from .letterfields import PARTS, SENDER
from .letterfiles import FORMATS, PDF_WAYS
from .models import APP_NAME, Application, application_to_record, parse_date
from .settings import Page

#: Letters whose choices are remembered. Older ones start with the defaults again.
MOST_FORMS = 60

#: Parts with a value of their own in the window. The others come from the settings.
_ENTRIES = ("contact", "role", "company", "street", "po_box", "town", "country", "ref", "title",
            "rate", "url")


def _hint() -> str:
    """What is missing on this computer to make a PDF, or ""."""
    if any(letterfiles.programs(way) for way in PDF_WAYS):
        return ""
    return tr("Pour le PDF, il faut Microsoft Word (sous Windows), LibreOffice ou LaTeX. Aucun n'a "
              "été trouvé sur cet ordinateur.")


class LetterWindow(tk.Toplevel):
    """Write the letter for a post: start from an earlier text, choose the parts, make the files.

    The text is stored with the application while it is written (:mod:`jobmarmot.dossier`), and the
    choices in the setting ``letter_forms``.

    Parameters
    ----------
    app : jobmarmot.gui.App
        The main window, which holds the texts and the settings.
    job : Application
        The application, or the post as one.
    names : set of str
        From :func:`jobmarmot.dossier.references`.
    key : str
        The one under which a new text is stored.
    language : str
        Language of the letter that is proposed.
    """

    def __init__(self, app, job: Application, names: set[str], key: str, language: str):
        super().__init__(app)
        self.app, self.job, self.names, self.key = app, job, names | {key}, key
        self.options = letterfiles.options(app.cfg.get("letters"))
        self.title(f"{tr('Lettre')}: {job.company} — {job.title}"[:110])
        self.geometry(f"{min(theme.px(self, 1100), self.winfo_screenwidth() - 20)}x"
                      f"{min(theme.px(self, 760), self.winfo_screenheight() - theme.px(self, 90))}")
        self.minsize(theme.px(self, 940), theme.px(self, 560))
        self.transient(app)
        forms = app.cfg.get("letter_forms") or {}
        self._former = next((forms[name] for name in (key, *sorted(self.names)) if name in forms), {})
        language = self._former.get("language", language)
        self.letter = letterfields.from_application(self._completed(job), language)
        self.vars = {name: tk.StringVar(value=getattr(self.letter, name)) for name in _ENTRIES}
        self.ticks = {name: tk.BooleanVar(value=name in self._former.get("parts", self.options["parts"]))
                      for name in PARTS}
        self.day = tk.StringVar(value=dt.date.today().strftime("%d.%m.%Y"))
        self.subject, self.salutation = tk.StringVar(), tk.StringVar()
        self.language = tk.StringVar(value=i18n.LANGUAGES[language])
        self.formats = {name: tk.BooleanVar(value=name in self._former.get(
            "formats", self.options["formats"])) for name in FORMATS}
        self.pdf = tk.StringVar(value=tr(PDF_WAYS[self._former.get("pdf", self.options["pdf"])]))
        self.template = {kind: tk.StringVar(value=lettertemplates.chosen(
            kind, self._former.get(kind, self.options[kind])).label) for kind in lettertemplates.SUFFIX}
        self.name = tk.StringVar()
        self._proposed: dict[str, str] = {}  # what was proposed, to see what the user has changed
        self._leftovers: list[str] = []  # words of the post for which a copied text was written
        self._text: dossier.StoredText | None = None
        self._working = False
        self._build()
        for name, value in self._former.get("values", {}).items():
            if name in self.vars:
                self.vars[name].set(value)
        self._propose()
        for name in ("subject", "salutation", "name"):
            if self._former.get(name):
                getattr(self, name).set(self._former[name])
        for var in (*self.vars.values(), *self.ticks.values(), self.language, self.day):
            var.trace_add("write", lambda *_a: self._propose())
        self._load()
        self._asked = self._choices()
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda _e: self.close())
        self.bind("<Control-s>", lambda _e: self.keep())

    def _completed(self, job: Application) -> Application:
        """The post with the reference and the address that the saved data hold."""
        record = {"uid": job.key(), **application_to_record(job)}
        found = completion.from_saved(record, [
            {"uid": a.key(), **application_to_record(a)} for a in self.app.apps])
        changes = dict(split(found["location"])) if found.get("location") else {}
        if found.get("ref"):
            changes["ref"] = found["ref"]
        return dataclasses.replace(job, **changes)

    # ------------------------------------------------------------------ UI
    def _build(self):
        pad = {"padx": 4, "pady": 3}
        top = ttk.Frame(self)
        top.pack(fill="x", padx=8, pady=(8, 2))
        ttk.Button(top, text=tr("Reprendre une lettre précédente…"), style="Accent.TButton",
                   command=self.choose_former).pack(side="left", **pad)
        ttk.Label(top, text=tr("Langue de la lettre")).pack(side="left", padx=(20, 4))
        ttk.Combobox(top, textvariable=self.language, state="readonly", width=11, values=[
            i18n.LANGUAGES[code] for code in letterfields.LANGUAGES]).pack(side="left", **pad)
        ttk.Button(top, text=tr("Réglages des lettres…"), command=lambda: self.app.open_settings(
            LetterOptionsPage)).pack(side="right", **pad)

        foot = ttk.Frame(self)
        foot.pack(side="bottom", fill="x", padx=8, pady=(2, 8))
        ttk.Button(foot, text=tr("Fermer"), command=self.close).pack(side="right", **pad)
        self.create_btn = ttk.Button(foot, text=tr("Créer les fichiers"), style="Accent.TButton",
                                     command=self.create)
        self.create_btn.pack(side="right", **pad)
        ttk.Label(foot, text=tr("Nom des fichiers")).pack(side="left", **pad)
        ttk.Entry(foot, textvariable=self.name).pack(side="left", fill="x", expand=True, **pad)
        ttk.Button(foot, text=tr("Ouvrir le dossier"), command=self.open_folder).pack(
            side="left", **pad)
        self.message = ttk.Label(self, justify="left", wraplength=theme.px(self, 1050))
        self.message.pack(side="bottom", anchor="w", padx=12)
        line = ttk.Frame(self)
        line.pack(side="bottom", fill="x", padx=8)
        self.template_boxes = {}
        for kind in ("word", "latex"):
            ttk.Checkbutton(line, text=FORMATS[kind], variable=self.formats[kind]).pack(
                side="left", **pad)
            box = ttk.Combobox(line, textvariable=self.template[kind], state="readonly", width=20)
            box.pack(side="left", **pad)
            self.template_boxes[kind] = box
        ttk.Checkbutton(line, text=FORMATS["pdf"], variable=self.formats["pdf"]).pack(
            side="left", **pad)
        ttk.Combobox(line, textvariable=self.pdf, state="readonly", width=17,
                     values=[tr(way) for way in PDF_WAYS.values()]).pack(side="left", **pad)
        self.templates_changed()

        middle = ttk.Frame(self)
        middle.pack(fill="both", expand=True, padx=8, pady=2)
        left = ttk.Frame(middle)
        left.pack(side="left", fill="y")
        left.columnconfigure(1, weight=1)
        ttk.Label(left, text=tr("Insérer dans la lettre"), font="SunValleyBodyStrongFont").grid(
            row=0, column=0, columnspan=2, sticky="w", **pad)
        # Small screens need every line, so these are closer together than elsewhere.
        for row, name in enumerate(_ENTRIES, start=1):
            ttk.Checkbutton(left, text=tr(PARTS[name]), variable=self.ticks[name]).grid(
                row=row, column=0, sticky="w", padx=4, pady=1)
            ttk.Entry(left, textvariable=self.vars[name], width=30).grid(
                row=row, column=1, sticky="ew", padx=4, pady=1)
        row = len(_ENTRIES) + 1
        ttk.Checkbutton(left, text=tr(PARTS["place_date"]), variable=self.ticks["place_date"]).grid(
            row=row, column=0, sticky="w", padx=4, pady=1)
        ttk.Entry(left, textvariable=self.day, width=12).grid(row=row, column=1, sticky="w", padx=4,
                                                              pady=1)
        own = ttk.Frame(left)
        own.grid(row=row + 1, column=0, columnspan=2, sticky="w")
        for name in ("sender_address", "sender_email", "sender_phone"):
            ttk.Checkbutton(own, text=tr(PARTS[name]), variable=self.ticks[name]).pack(
                side="left", padx=4, pady=1)
        self.address_btn = ttk.Button(left, text=tr("Chercher l'adresse dans Zefix"),
                                      command=self.look_up)
        self.address_btn.grid(row=row + 2, column=0, columnspan=2, sticky="w", padx=4, pady=4)

        right = ttk.Frame(middle)
        right.pack(side="left", fill="both", expand=True, padx=(10, 0))
        right.columnconfigure(1, weight=1)
        right.rowconfigure(2, weight=1)
        for row, (label, var) in enumerate(((tr("Objet"), self.subject),
                                            (tr("Formule d'appel"), self.salutation))):
            ttk.Label(right, text=label).grid(row=row, column=0, sticky="w", padx=4, pady=1)
            ttk.Entry(right, textvariable=var).grid(row=row, column=1, sticky="ew", padx=4, pady=1)
        frame = ttk.Frame(right)
        frame.grid(row=2, column=0, columnspan=2, sticky="nsew", padx=4, pady=(6, 2))
        self.text = tk.Text(frame, wrap="word", undo=True, relief="flat", height=8, padx=8, pady=6,
                            spacing1=theme.px(self, 2), font="SunValleyBodyFont")
        bar = ttk.Scrollbar(frame, orient="vertical", command=self.text.yview)
        self.text.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.text.pack(side="left", fill="both", expand=True)
        theme.tag_sections(self.text)
        self.text.bind("<<Modified>>", lambda _e: self._typed())
        self.count = ttk.Label(right, font="SunValleyCaptionFont", style="Muted.TLabel",
                               justify="left", wraplength=theme.px(self, 530))
        self.count.grid(row=3, column=0, columnspan=2, sticky="w", padx=4)

    def _tell(self, text: str, bad: bool = False):
        self.message.configure(text=text, foreground=theme.colour(self, "error" if bad else "text"))

    def templates_changed(self):
        """Offer the present templates; one may have been added or deleted in the settings."""
        for kind, box in self.template_boxes.items():
            labels = [t.label for t in lettertemplates.available(kind)]
            box.configure(values=labels)
            if self.template[kind].get() not in labels:
                self.template[kind].set(labels[0])

    def options_changed(self):
        """Use what was saved on the page of the settings. Ticks already changed here stay."""
        former, self.options = self.options, letterfiles.options(self.app.cfg.get("letters"))
        for name, var in self.ticks.items():
            if var.get() == (name in former["parts"]):
                var.set(name in self.options["parts"])
        for name, var in self.formats.items():
            if var.get() == (name in former["formats"]):
                var.set(name in self.options["formats"])
        if self.pdf.get() == tr(PDF_WAYS[former["pdf"]]):
            self.pdf.set(tr(PDF_WAYS[self.options["pdf"]]))
        for kind, var in self.template.items():
            if var.get() in (former[kind], tr(lettertemplates.BUILTIN) if not former[kind] else None):
                var.set(lettertemplates.chosen(kind, self.options[kind]).label)
        self.templates_changed()

    # ------------------------------------------------------------- content
    def _code(self) -> str:
        return next(c for c, name in i18n.LANGUAGES.items() if name == self.language.get())

    def _day(self) -> dt.date:
        return parse_date(self.day.get().strip()) or dt.date.today()

    def _inserted(self, name: str) -> str:
        return self.vars[name].get().strip() if self.ticks[name].get() else ""

    def _propose(self):
        """Propose the subject, salutation and name again, unless the user has changed them."""
        code = self._code()
        title = self._inserted("title")
        new = {"subject": letterfields.subject(title, self._inserted("rate"), code),
               "salutation": letterfields.salutation(self._inserted("contact"), code),
               "name": letterfiles.file_name(self.vars["company"].get(), self.vars["ref"].get()
                                             or self.vars["title"].get(), self._day())}
        for name, text in new.items():
            var = getattr(self, name)
            if var.get() == self._proposed.get(name, ""):
                var.set(text)
        self._proposed = new

    def _load(self):
        """Show the text stored for this post, or the one of its file if that was changed since."""
        found = [d for d in self.app.dossier.of(self.names) if d.kind == "letter"]
        # The one written here comes before others that were added to the same post.
        self._text = next((d for d in found if d.source and d.source == self._former.get("source")),
                          found[0] if found else None)
        text = self._text.text if self._text else ""
        made = self._folder() / self._former["source"] if self._former.get("source") else None
        try:
            if made and self._text and made.is_file() and \
                    made.stat().st_mtime > self._former.get("made", 0) + 2:
                text = self._without_signature(dossier.read_file(made))
                self._tell(tr("Le texte vient de {name}, que vous avez changé depuis.").format(
                    name=made.name))
        except (OSError, ValueError):
            pass  # the stored text is as good
        self._show(text)

    def _without_signature(self, text: str) -> str:
        """Without a closing that JobMarmot knows, the name and the date are read as text."""
        parts = text.split("\n\n")
        me = self.options["sender"]["name"]
        while parts and (parts[-1].strip() == me or len(parts[-1]) < 60
                         and dossier.parse_long_date(parts[-1])):
            parts.pop()
        return "\n\n".join(parts)

    def _show(self, text: str):
        greeting, body = dossier.split_salutation(text)
        if greeting and self._text:
            self.salutation.set(greeting)
        self.text.delete("1.0", "end")
        self.text.insert("1.0", body)
        self.text.edit_reset()
        self.text.edit_modified(True)  # counts and colours it
        self._shown = self._whole()

    def _body(self) -> str:
        return self.text.get("1.0", "end").strip()

    def _whole(self) -> str:
        """The text as it is stored, with its salutation."""
        body = self._body()
        return f"{self.salutation.get().strip()}\n\n{body}".strip() if body else ""

    def _typed(self):
        """Count the words, and colour what belongs to the post of the former letter."""
        if not self.text.edit_modified():
            return
        self.text.tag_remove("found", "1.0", "end")
        body = self.text.get("1.0", "end-1c")
        left = False
        for word in self._leftovers:
            for m in re.finditer(rf"(?<!\w){re.escape(word)}(?!\w)", body, re.I):
                left = True
                self.text.tag_add("found", f"1.0+{m.start()}c", f"1.0+{m.end()}c")
        n = len(re.findall(r"\w+(?:['’.-]\w+)*", body))
        text = tr("{n} mots. Une page en contient environ 450.").format(n=n)
        if left:
            text += " " + tr("En couleur: des mots de l'ancienne annonce, à remplacer.")
        self.count.configure(text=text)
        self.text.edit_modified(False)

    # ------------------------------------------------------- a former letter
    def choose_former(self):
        """Choose an earlier letter whose text is taken over."""
        FormerLetters(self)

    def use_former(self, text: str, job: Application | None = None):
        """Take over the text of another letter.

        Parameters
        ----------
        text : str
            The text, with its salutation, which is not taken over.
        job : Application, optional
            The post it was written for. Its name, title and so on are then coloured.
        """
        if self._body() and not messagebox.askyesno(APP_NAME, tr(
                "Remplacer le texte actuel par celui de l'ancienne lettre ?"), parent=self):
            return
        self._leftovers = leftovers(job, self.vars) if job else []
        self.text.delete("1.0", "end")
        self.text.insert("1.0", dossier.split_salutation(text)[1])
        self.text.edit_modified(True)
        self._typed()
        self._tell(tr("Texte repris. Adaptez-le à la nouvelle annonce."))

    # ------------------------------------------------------------- address
    def look_up(self):
        """Ask the register of companies for the address, as the user has just wanted."""
        place = split(self.vars["town"].get())
        record = {"company": self.vars["company"].get().strip(), "town": place["town"],
                  "postcode": place["postcode"], "street": "", "po_box": "", "country": place["country"]}
        if not record["company"] or not record["town"]:
            self._tell(tr("Indiquez d'abord l'entreprise et la localité."), bad=True)
            return
        self.address_btn.state(["disabled"])
        problems: list[str] = []

        def work():
            line = ""
            try:
                line = registers.Registers("zefix", problems.append).address(record)[0]
            except Exception as exc:  # noqa: BLE001 - shown; the address can be typed
                problems.append(str(exc) or type(exc).__name__)
            self.app.post(lambda: finish(line))

        def finish(line):
            if not self.winfo_exists():
                return
            self.address_btn.state(["!disabled"])
            if not line:
                self._tell(" ".join(problems) or tr("Zefix n'a pas d'adresse sûre pour cet employeur."),
                           bad=True)
                return
            there = split(line)
            self.vars["street"].set(f"{there['street']} {there['house_number']}".strip())
            self.vars["town"].set(f"{there['postcode']} {there['town']}".strip())
            self._tell(tr("Adresse trouvée dans Zefix. Vérifiez-la, car c'est celle du siège."))
        threading.Thread(target=work, daemon=True).start()

    # ------------------------------------------------------------- saving
    def _template(self, kind: str) -> lettertemplates.Template:
        label = self.template[kind].get()
        return next((t for t in lettertemplates.available(kind) if t.label == label),
                    lettertemplates.chosen(kind, ""))

    def _way(self) -> str:
        return next(key for key, label in PDF_WAYS.items() if tr(label) == self.pdf.get())

    def _choices(self) -> dict:
        """What is remembered about this letter, besides its text."""
        out = {"language": self._code(), "parts": [n for n, v in self.ticks.items() if v.get()],
               "formats": [n for n, v in self.formats.items() if v.get()], "pdf": self._way(),
               **{kind: self._template(kind).name for kind in lettertemplates.SUFFIX},
               # Only what differs from the post, which may still be completed.
               "values": {n: v.get() for n, v in self.vars.items() if v.get() != getattr(self.letter, n)}}
        for name in ("subject", "salutation"):
            if (text := getattr(self, name).get()) != self._proposed[name]:
                out[name] = text
        for name in ("source", "made"):
            if name in self._former:
                out[name] = self._former[name]
        return out

    def _remember(self):
        choices = self._choices()
        if choices == self._asked:
            return
        self._asked = choices
        forms = dict(self.app.cfg.get("letter_forms") or {})
        for name in self.names:
            forms.pop(name, None)
        forms[self.key] = choices  # the latest one is the last
        self.app.remember(letter_forms=dict(list(forms.items())[-MOST_FORMS:]))

    def keep(self):
        """Store the text and the choices, if they were changed."""
        self._remember()
        text = self._whole()
        if text == self._shown:
            return
        old, self._shown = self._text, text
        if old and not text:
            self.app.dossier.remove(old)
            self._text = None
        elif old:
            self._text = dataclasses.replace(old, text=text[:dossier.LONGEST], origin="user",
                                             saved=dt.date.today().isoformat())
            self.app.dossier.put(self._text, self.names)
        else:
            self._text = dossier.new_document(self.key, "letter", text)
            self.app.dossier.put(self._text, self.names)
        self.app.texts_changed(self)

    def refresh(self):
        """Show the text again if it was changed in another window."""
        found = {d.uid: d for d in self.app.dossier.of(self.names)}
        now = found.get(self._text.uid) if self._text else None
        if self._text and (not now or now.text != self._text.text) or not self._text and not self._body():
            self._load()

    def close(self):
        """Keep what was written, and close the window."""
        self.keep()
        self.destroy()

    # ------------------------------------------------------------- files
    def _folder(self) -> Path:
        return Path(self.app.letters_dir.get())

    def open_folder(self):
        """Open the folder that receives the letters."""
        self._folder().mkdir(parents=True, exist_ok=True)
        self.app.open_path(self._folder())

    def create(self):
        """Write the chosen files, in a thread since Word and LaTeX take some seconds."""
        if self._working:
            return
        formats = [name for name, var in self.formats.items() if var.get()]
        try:
            if not formats:
                raise ValueError(tr("Choisissez au moins un format."))
            if not self._body():
                raise ValueError(tr("Écrivez d'abord le texte, ou reprenez celui d'une autre lettre."))
            if not self.options["sender"]["name"]:
                raise ValueError(tr("Indiquez d'abord votre nom et votre adresse sous « Réglages des "
                                    "lettres… »."))
            if self.ticks["place_date"].get() and not parse_date(self.day.get().strip()):
                raise ValueError(tr("« {text} » n'est pas une date (jj.mm.aaaa).").format(
                    text=self.day.get()))
            name, way = letterfiles.check_name(self.name.get()), self._way()
            if "pdf" in formats and not letterfiles.programs(way, again=True):
                raise ValueError(_hint() or tr(
                    "Aucun programme pour faire un PDF {way} n'a été trouvé. Choisissez l'autre "
                    "possibilité.").format(way=self.pdf.get()))
        except ValueError as exc:
            self._tell(str(exc), bad=True)
            return
        letter = letterfields.Letter(
            language=self._code(), subject=self.subject.get(), salutation=self.salutation.get(),
            body=self._body(), day=self._day(), **{n: v.get() for n, v in self.vars.items()})
        values = letterfields.values(letter, self.options["sender"],
                                     [n for n, v in self.ticks.items() if v.get()])
        order = letterfiles.Order(self._folder(), name, formats, way, self._template("word"),
                                  self._template("latex"), values)
        # A file that the user has changed in Word must not be lost.
        there = [p.name for p in order.targets().values() if p.exists() and not (
            p.stem == Path(self._former.get("source", "")).stem
            and p.stat().st_mtime <= self._former.get("made", 0) + 2)]
        if there and not messagebox.askyesno(APP_NAME, tr(
                "Ces fichiers existent déjà et seront remplacés:\n{names}\n\nContinuer ?").format(
                    names="\n".join(there)), icon="warning", parent=self):
            return
        self.keep()
        self._working = True
        self.create_btn.state(["disabled"])
        self._tell(tr("Création des fichiers…"))

        def work():
            files, problem = {}, ""
            try:
                files = letterfiles.create(order)
            except Exception as exc:  # noqa: BLE001 - whatever it is, the user must see it
                problem = str(exc) or type(exc).__name__
            self.app.post(lambda: self._created(files, problem, values))
        threading.Thread(target=work, daemon=True).start()

    def _created(self, files: dict[str, Path], problem: str, values: dict[str, str]):
        """Show the files, and store the text as the one of the file."""
        self._working = False
        if files:
            # Word comes first, then LaTeX: a PDF is the hardest to read again.
            main = next(files[name] for name in FORMATS if name in files)
            new = dossier.new_document(self.key, "letter", f"{values['salutation']}\n\n{values['body']}",
                                       main.name, "file")
            if self._text:
                self.app.dossier.documents.pop(self._text.uid, None)
            self.app.dossier.documents[new.uid] = new
            self._former = {**self._former, "source": main.name,
                            "made": max(p.stat().st_mtime for p in files.values())}
            names = ", ".join(p.name for p in files.values())
            self.app.say(tr("Lettre créée: {names}").format(names=names))
            self._text = new
        if not self.winfo_exists():
            if files:
                self.app.texts_changed()
            elif problem:
                self.app.say(problem)
            return
        self.create_btn.state(["!disabled"])
        if not files:
            self._tell(problem, bad=True)
            return
        self._shown = self._whole()
        self._remember()
        self.app.texts_changed(self)
        self._tell(tr("Lettre créée: {names}").format(names=names) + ". " + tr(
            "Relisez-la avant de l'envoyer."))
        self.app.open_path(files.get("pdf", main))


def leftovers(job: Application, now: dict[str, tk.StringVar]) -> list[str]:
    """Words of a former post that must not stay in the letter for a new one.

    Parameters
    ----------
    job : Application
        The former post.
    now : dict of str to tkinter.StringVar
        The values of the new one, whose words are left alone.
    """
    title = re.sub(r"\s*\(?\d[\d\s–-]*\s*%.*$", "", job.title).strip()
    family = letterfields.salutation(job.contact, "fr").rstrip(",").partition(" ")[2] \
        if job.contact else ""
    words = [job.company, title, job.ref, job.town, family if family != "Monsieur" else "",
             # "OFEV" stands for the whole name of an office.
             *re.findall(r"\b[A-ZÉ]{3,}\b", f"{job.company} {job.title}")]
    present = " ".join(var.get() for var in now.values()).casefold()
    return [w for w in dict.fromkeys(w.strip() for w in words)
            if len(w) > 2 and w.casefold() not in present]


class FormerLetters(tk.Toplevel):
    """The earlier letters, with their text, to take one over.

    Parameters
    ----------
    window : LetterWindow
        The letter that receives the text.
    """

    def __init__(self, window: LetterWindow):
        super().__init__(window)
        self.window, self.app = window, window.app
        self.title(tr("Reprendre une lettre précédente"))
        self.geometry(f"{theme.px(self, 820)}x{min(theme.px(self, 600), self.winfo_screenheight() - 90)}")
        self.minsize(theme.px(self, 620), theme.px(self, 420))
        self.transient(window)
        foot = ttk.Frame(self)
        foot.pack(side="bottom", fill="x", padx=8, pady=8)
        self.use_btn = ttk.Button(foot, text=tr("Reprendre ce texte"), style="Accent.TButton",
                                  command=self.use)
        self.use_btn.pack(side="right", padx=4)
        ttk.Button(foot, text=tr("Annuler"), command=self.destroy).pack(side="right", padx=4)
        ttk.Button(foot, text=tr("Choisir un fichier…"), command=self.choose_file).pack(
            side="left", padx=4)
        self.message = ttk.Label(self, foreground=theme.colour(self, "error"), justify="left",
                                 wraplength=theme.px(self, 780))
        self.message.pack(side="bottom", anchor="w", padx=12)
        upper = ttk.Frame(self)
        upper.pack(fill="x", padx=10, pady=(10, 4))
        self.tree = ttk.Treeview(upper, columns=("date", "company", "title"), show="headings",
                                 height=8, selectmode="browse")
        for name, label, width in (("date", tr("Date"), 100), ("company", tr("Entreprise"), 250),
                                   ("title", tr("Poste"), 400)):
            self.tree.heading(name, text=label)
            self.tree.column(name, width=theme.px(self, width), stretch=name != "date")
        bar = ttk.Scrollbar(upper, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="x", expand=True)
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._show())
        self.tree.bind("<Double-1>", lambda e: self.tree.identify_row(e.y) and self.use())
        self.text = tk.Text(self, wrap="word", relief="flat", height=8, padx=8, pady=6,
                            font="SunValleyBodyFont", state="disabled")
        self.text.pack(fill="both", expand=True, padx=10, pady=4)
        self.bind("<Escape>", lambda _e: self.destroy())
        self.rows: dict[str, tuple[dossier.StoredText, Application | None]] = {}
        for document, job in self._letters():
            day = job.date if job and job.date else dt.date.fromisoformat(document.saved) \
                if document.saved else None
            row = self.tree.insert("", "end", values=(
                day.strftime("%d.%m.%Y") if day else "", job.company if job else document.source,
                job.title if job else ""))
            self.rows[row] = document, job
        if self.rows:
            self.tree.selection_set(next(iter(self.rows)))
        else:
            self.message.configure(text=tr(
                "Aucune lettre n'est encore gardée. Choisissez un fichier Word, PDF ou LaTeX."))
        self._show()

    def _letters(self) -> list[tuple[dossier.StoredText, Application | None]]:
        """The letters of the other posts with the post of each, the latest first."""
        jobs = self.app.letter_jobs()
        found = [(d, jobs.get(d.application_uid)) for d in self.app.dossier.documents.values()
                 if d.kind == "letter" and d.text and d.application_uid not in self.window.names]
        return sorted(found, key=lambda pair: (
            pair[1].date.isoformat() if pair[1] and pair[1].date else pair[0].saved), reverse=True)

    def _show(self):
        rows = self.tree.selection()
        self.use_btn.state(["!disabled" if rows else "disabled"])
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        if rows:
            self.text.insert("1.0", self.rows[rows[0]][0].text)
        self.text.configure(state="disabled")

    def use(self):
        """Take over the text that is shown."""
        rows = self.tree.selection()
        if rows:
            document, job = self.rows[rows[0]]
            self.destroy()
            self.window.use_former(document.text, job)

    def choose_file(self):
        """Take over the text of a file."""
        name = filedialog.askopenfilename(
            parent=self, title=tr("Reprendre une lettre précédente"),
            initialdir=self.app.letters_dir.get(),
            filetypes=[(tr("Lettres"), " ".join(f"*{s}" for s in dossier.SUFFIXES)),
                       (tr("Tous"), "*.*")])
        if not name:
            return
        try:
            text = dossier.read_file(Path(name))
        except ValueError as exc:
            self.message.configure(text=str(exc))
            return
        self.destroy()
        self.window.use_former(text)


class LetterOptionsPage(Page):
    """The sender, what is inserted, the files and the templates."""

    TITLE = mark("Lettres de motivation")
    HELP = mark("JobMarmot remplit les adresses, la référence et l'objet de vos lettres. Choisissez ici "
                "ce qui est proposé. Vous pouvez le changer pour chaque lettre.")

    def build(self):
        chosen = letterfiles.options(self.app.cfg.get("letters"))
        self.body.columnconfigure(0, weight=1)
        box = self._section(tr("Expéditeur"), 0)
        self.sender = {key: tk.StringVar(value=chosen["sender"][key]) for key in SENDER}
        if not self.sender["name"].get():
            self.sender["name"].set(self.app.name.get())
        for n, (key, label) in enumerate(SENDER.items()):
            ttk.Label(box, text=tr(label)).grid(row=n // 2, column=n % 2 * 2, sticky="w", padx=8, pady=3)
            ttk.Entry(box, textvariable=self.sender[key], width=26).grid(
                row=n // 2, column=n % 2 * 2 + 1, sticky="ew", padx=8, pady=3)
        box.columnconfigure((1, 3), weight=1)

        box = self._section(tr("Insérer dans la lettre"), 2)
        self.ticks = {key: tk.BooleanVar(value=key in chosen["parts"]) for key in PARTS}
        for n, (key, label) in enumerate(PARTS.items()):
            ttk.Checkbutton(box, text=tr(label), variable=self.ticks[key]).grid(
                row=n // 3, column=n % 3, sticky="w", padx=8, pady=1)

        box = self._section(tr("Fichiers et modèles"), 4)
        self.formats = {key: tk.BooleanVar(value=key in chosen["formats"]) for key in FORMATS}
        self.pdf = tk.StringVar(value=tr(PDF_WAYS[chosen["pdf"]]))
        self.template = {kind: tk.StringVar(value=lettertemplates.chosen(kind, chosen[kind]).label)
                         for kind in lettertemplates.SUFFIX}
        self.boxes = {}
        for row, kind in enumerate(lettertemplates.SUFFIX):
            ttk.Checkbutton(box, text=FORMATS[kind], variable=self.formats[kind]).grid(
                row=row, column=0, sticky="w", padx=8, pady=3)
            self.boxes[kind] = ttk.Combobox(box, textvariable=self.template[kind], state="readonly",
                                            width=26)
            self.boxes[kind].grid(row=row, column=1, sticky="w", padx=8, pady=3)
            for column, (label, command) in enumerate((
                    (tr("Ajouter…"), self.add), (tr("Modifier…"), self.change),
                    (tr("Supprimer"), self.delete)), start=2):
                ttk.Button(box, text=label, command=lambda c=command, k=kind: c(k)).grid(
                    row=row, column=column, padx=3, pady=3)
        ttk.Checkbutton(box, text=FORMATS["pdf"], variable=self.formats["pdf"]).grid(
            row=2, column=0, sticky="w", padx=8, pady=3)
        ttk.Combobox(box, textvariable=self.pdf, state="readonly", width=26,
                     values=[tr(way) for way in PDF_WAYS.values()]).grid(
                         row=2, column=1, sticky="w", padx=8, pady=3)
        ttk.Button(box, text=tr("Champs des modèles…"), command=lambda: FieldList(self)).grid(
            row=2, column=2, columnspan=3, sticky="w", padx=3, pady=3)
        self.message = ttk.Label(self.body, justify="left", wraplength=theme.px(self, 700),
                                 text=_hint())
        self.message.grid(row=6, column=0, sticky="w", padx=8, pady=4)
        self._fill()

    def _section(self, title: str, row: int) -> ttk.Frame:
        ttk.Label(self.body, text=title, font="SunValleyBodyStrongFont").grid(
            row=row, column=0, sticky="w", padx=8, pady=(8, 2))
        frame = ttk.Frame(self.body)
        frame.grid(row=row + 1, column=0, sticky="ew")
        return frame

    def _fill(self, kind: str = "", label: str = ""):
        """Show the templates there are, and choose one."""
        for name, box in self.boxes.items():
            labels = [t.label for t in lettertemplates.available(name)]
            box.configure(values=labels)
            if name == kind and label in labels:
                self.template[name].set(label)
            elif self.template[name].get() not in labels:
                self.template[name].set(labels[0])
        self.app.letter_templates_changed()

    def _template(self, kind: str) -> lettertemplates.Template:
        label = self.template[kind].get()
        return next((t for t in lettertemplates.available(kind) if t.label == label),
                    lettertemplates.chosen(kind, ""))

    def _tell(self, text: str, bad: bool = False):
        self.message.configure(text=text, foreground=theme.colour(self, "error" if bad else "text"))

    def add(self, kind: str):
        """Copy a template of the user."""
        name = filedialog.askopenfilename(
            parent=self, title=tr("Ajouter un modèle"), initialdir=self.app.letters_dir.get(),
            filetypes=[(FORMATS[kind], "*.docx *.dotx" if kind == "word" else "*.tex")])
        if not name:
            return
        try:
            added = lettertemplates.add(Path(name))
        except (ValueError, OSError) as exc:
            self._tell(str(exc), bad=True)
            return
        self._fill(added.template.kind, added.template.label)
        text = tr("Modèle ajouté: {name}.").format(name=added.template.label)
        if added.unknown:
            text += " " + tr("Ces champs sont inconnus et resteront tels quels: {names}.").format(
                names=", ".join(f"{{{{{n}}}}}" for n in added.unknown))
        self._tell(text, bad=bool(added.unknown))

    def change(self, kind: str):
        """Open a template in its program; the one of JobMarmot is copied first."""
        template = self._template(kind)
        try:
            if not template.name:
                template = lettertemplates.duplicate(template)
                self._fill(kind, template.label)
            self.app.open_path(template.path)
        except OSError as exc:
            self._tell(str(exc), bad=True)
            return
        self._tell(tr("Changez ce que vous voulez dans « {name} », mais gardez les champs entre "
                      "doubles accolades, puis enregistrez le fichier.").format(name=template.label))

    def delete(self, kind: str):
        """Delete a template of the user."""
        template = self._template(kind)
        if not template.name:
            self._tell(tr("Le modèle de JobMarmot ne peut pas être supprimé."))
            return
        if not messagebox.askyesno(APP_NAME, tr("Supprimer le modèle « {name} » ?").format(
                name=template.label), parent=self):
            return
        try:
            lettertemplates.remove(template)
        except OSError as exc:
            self._tell(str(exc), bad=True)
        self._fill()

    def save(self, done, failed):
        formats = [key for key, var in self.formats.items() if var.get()]
        if not formats:
            failed(tr("Choisissez au moins un format."))
            return
        self.app.remember(letters=letterfiles.options({
            "sender": {key: var.get().strip() for key, var in self.sender.items()},
            "parts": [key for key, var in self.ticks.items() if var.get()], "formats": formats,
            "pdf": next(key for key, label in PDF_WAYS.items() if tr(label) == self.pdf.get()),
            **{kind: self._template(kind).name for kind in lettertemplates.SUFFIX}}))
        self.app.letter_options_changed()
        done()


class FieldList(tk.Toplevel):
    """The fields that a template may hold; a double-click copies one.

    Parameters
    ----------
    parent : tkinter.Misc
        The page of the settings.
    """

    def __init__(self, parent):
        super().__init__(parent)
        self.title(tr("Champs des modèles"))
        self.geometry(f"{theme.px(self, 620)}x{min(theme.px(self, 620), self.winfo_screenheight() - 90)}")
        self.transient(parent.winfo_toplevel())
        ttk.Label(self, justify="left", wraplength=theme.px(self, 580), text=tr(
            "Écrivez ces champs dans votre fichier Word ou LaTeX, à l'endroit voulu. Une ligne dont "
            "les champs sont vides est supprimée de la lettre. Un double clic copie un champ.")).pack(
                anchor="w", padx=12, pady=(12, 4))
        self.message = ttk.Label(self, font="SunValleyCaptionFont")
        self.message.pack(side="bottom", anchor="w", padx=12, pady=(0, 8))
        frame = ttk.Frame(self)
        frame.pack(fill="both", expand=True, padx=12, pady=6)
        self.tree = ttk.Treeview(frame, columns=("field", "text"), show="headings",
                                 selectmode="browse")
        for name, label, width in (("field", tr("Champ"), 180), ("text", tr("Contenu"), 380)):
            self.tree.heading(name, text=label)
            self.tree.column(name, width=theme.px(self, width), stretch=name == "text")
        bar = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        for name, text in letterfields.FIELDS.items():
            self.tree.insert("", "end", values=(f"{{{{{name}}}}}", tr(text)))
        self.tree.bind("<Double-1>", lambda _e: self.copy())
        self.tree.bind("<Return>", lambda _e: self.copy())
        self.bind("<Escape>", lambda _e: self.destroy())

    def copy(self):
        """Copy the chosen field."""
        rows = self.tree.selection()
        if rows:
            name = self.tree.item(rows[0], "values")[0]
            self.clipboard_clear()
            self.clipboard_append(name)
            self.message.configure(text=tr("{name} est copié.").format(name=name))
