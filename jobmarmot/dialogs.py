"""Secondary windows: the fields of a PDF form, and the signature."""

from __future__ import annotations

import datetime as dt
import tempfile
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import i18n, pdfforms, signature, texts, theme
from .i18n import tr
from .models import APP_NAME, Application

#: Applications shown in the preview when the workbook has none yet.
SAMPLES: list[Application] = [
    Application(date=dt.date(2026, 12, 4), company="Exemple SA", address="Rue du Marché 1, 1700 Fribourg",
                contact="Mme Dupont", phone="026 000 00 00", title="Graphiste", activity="temps partiel",
                rate="80", mode="électronique", result="en suspens", ref="A-117",
                url="https://example.org/1"),
    Application(date=dt.date(2026, 12, 9), company="Muster AG", address="Beispielweg 3, 7000 Chur",
                contact="Frau Beispiel", phone="081 000 00 00", title="Buchhändler/in",
                activity="plein temps", mode="téléphone", result="négatif", reason="Poste repourvu",
                assigned="oui", url="https://example.org/2"),
]


def _preview(writer) -> Path:
    """Write a preview into the temporary folder of the system."""
    path = Path(tempfile.mkdtemp(prefix="jobmarmot-")) / "apercu.pdf"
    with open(path, "wb") as f:
        writer.write(f)
    return path


class MappingWindow(tk.Toplevel):
    """Which entry goes into which field of a form, with the user's agreement.

    Parameters
    ----------
    parent : tkinter.Misc
        The main window.
    source : pathlib.Path
        The empty PDF.
    open_path : callable
        Opens a file with the system's viewer.
    on_saved : callable
        Called with the :class:`~jobmarmot.pdfforms.CustomForm` once confirmed.
    form : CustomForm, optional
        A form kept before, to change it.
    samples : list of Application, optional
        Applications for the preview; invented ones when empty.
    person : dict, optional
        Keys ``name`` and ``avs``, for the preview.

    Raises
    ------
    ValueError
        If the PDF has no fields; no window is left open then.
    """

    def __init__(self, parent, source: Path, open_path, on_saved, form=None, samples=(), person=None):
        # Read first: an unusable file must not leave an empty window.
        self.groups = pdfforms.read_groups(source)
        super().__init__(parent)
        self.source, self.open_path, self.on_saved = source, open_path, on_saved
        self.samples = list(samples) or SAMPLES
        self.person = person or {"name": "Exemple Marie", "avs": "756.0000.0000.00"}
        self.title(tr("Champs du formulaire PDF"))
        self.geometry(f"{theme.px(self, 1020)}x{theme.px(self, 640)}")
        self.minsize(theme.px(self, 780), theme.px(self, 420))
        self.transient(parent)
        self.form_title = tk.StringVar(value=form.title if form else source.stem)
        self.lang = tk.StringVar(value=tr(texts.LANGUAGES[form.lang if form else i18n.current()]))
        self.date_format = tk.StringVar(
            value=pdfforms.DATE_FORMATS[form.date_format if form else "%d.%m.%Y"])
        if form:
            entries = pdfforms.entries_of(form, self.groups)
            self.suggestions = [pdfforms.Suggestion(e, True) for e in entries]
        else:
            self.suggestions = [pdfforms.suggest(g) for g in self.groups]
        self._build()

    def _build(self):
        pad = {"padx": 6, "pady": 4}
        head = ttk.Frame(self)
        head.pack(fill="x", padx=10, pady=(10, 2))
        ttk.Label(head, text=tr("Nom du formulaire")).pack(side="left", **pad)
        ttk.Entry(head, textvariable=self.form_title, width=34).pack(side="left", **pad)
        ttk.Label(head, text=tr("Langue")).pack(side="left", **pad)
        ttk.Combobox(
            head,
            textvariable=self.lang,
            state="readonly",
            width=10,
            values=[tr(name) for name in texts.LANGUAGES.values()],
        ).pack(side="left", **pad)
        ttk.Label(head, text=tr("Dates")).pack(side="left", **pad)
        ttk.Combobox(head, textvariable=self.date_format, state="readonly", width=11,
                     values=list(pdfforms.DATE_FORMATS.values())).pack(side="left", **pad)
        ttk.Label(
            self,
            wraplength=theme.px(self, 940),
            justify="left",
            text=(
                tr(
                    "Voici ce que JobMarmot propose d'écrire dans chaque champ. Corrigez les"
                    " lignes, surtout celles marquées « à vérifier », puis regardez l'aperçu. Les"
                    " colonnes du tableau ne sont à régler qu'une fois."
                )
            ),
        ).pack(anchor="w", padx=16, pady=(0, 6))

        # The buttons are placed first, so that the list never pushes them out.
        foot = ttk.Frame(self)
        foot.pack(side="bottom", fill="x", padx=10, pady=8)
        ttk.Button(foot, text=tr("Montrer les numéros dans le PDF"),
                   command=self.show_numbers).pack(side="left", **pad)
        ttk.Button(foot, text=tr("Aperçu"), command=self.preview).pack(side="left", **pad)
        ttk.Button(foot, text=tr("Confirmer et enregistrer"), style="Accent.TButton",
                   command=self.confirm).pack(side="right", **pad)
        ttk.Button(foot, text=tr("Annuler"), command=self.destroy).pack(side="right", **pad)

        area = ttk.Frame(self)
        area.pack(fill="both", expand=True, padx=10)
        canvas = tk.Canvas(area, highlightthickness=0)
        bar = ttk.Scrollbar(area, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        table = ttk.Frame(canvas)
        inner = canvas.create_window((0, 0), window=table, anchor="nw")
        table.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(inner, width=e.width))
        for event, step in (("<Button-4>", -2), ("<Button-5>", 2)):  # wheel on Linux
            self.bind(event, lambda _e, s=step: canvas.yview_scroll(s, "units"))
        self.bind("<MouseWheel>", lambda e: canvas.yview_scroll(-1 if e.delta > 0 else 1, "units"))

        for c, text in enumerate(
            ("No", tr("Champ du PDF"), tr("Texte à côté"), tr("Ce qui y sera écrit"), "")
        ):
            ttk.Label(table, text=text, font="SunValleyBodyStrongFont").grid(
                row=0, column=c, sticky="w", padx=6, pady=(2, 6))
        table.columnconfigure(1, weight=3)
        table.columnconfigure(2, weight=3)
        self.boxes, self.marks, self.unchecked = [], [], set()
        for i, (group, proposal) in enumerate(zip(self.groups, self.suggestions)):
            rows = (
                "  " + tr("(tableau, {n} lignes)").format(n=len(group.fields)) if group.rows else ""
            )
            ttk.Label(table, text=str(i + 1)).grid(row=i + 1, column=0, sticky="w", padx=6)
            ttk.Label(table, text=group.label[:44] + rows).grid(row=i + 1, column=1, sticky="w", padx=6)
            ttk.Label(table, text=group.fields[0].near[:46]).grid(row=i + 1, column=2, sticky="w", padx=6)
            offered = pdfforms.choices(group)
            box = ttk.Combobox(table, state="readonly", width=40, values=list(offered.values()))
            box.set(offered.get(proposal.entry, offered[""]))
            box.grid(row=i + 1, column=3, padx=6, pady=2)
            # The wheel would otherwise change the entry the pointer is over.
            for event in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
                box.bind(event, lambda _e: "break")
            mark = ttk.Label(table, width=12)
            mark.grid(row=i + 1, column=4, sticky="w", padx=6)
            box.bind("<<ComboboxSelected>>", lambda _e, n=i: self._checked(n))
            self.boxes.append(box)
            self.marks.append(mark)
            if not proposal.sure and group.kind != "radio":
                self.unchecked.add(i)
                mark.configure(text=tr("à vérifier"), foreground=theme.colour(self, "warning"))
            else:
                mark.configure(text=tr("reconnu"))

    def _checked(self, n: int):
        """The user chose an entry: the line needs no more attention."""
        self.unchecked.discard(n)
        self.marks[n].configure(text=tr("choisi"), foreground="")

    def entries(self) -> list[str]:
        """The entry of each group, as shown now."""
        out = []
        for group, box in zip(self.groups, self.boxes):
            back = {label: entry for entry, label in pdfforms.choices(group).items()}
            out.append(back[box.get()])
        return out

    def _language_and_dates(self) -> tuple[str, str]:
        lang = next(k for k, v in texts.LANGUAGES.items() if tr(v) == self.lang.get())
        dates = next(k for k, v in pdfforms.DATE_FORMATS.items() if v == self.date_format.get())
        return lang, dates

    def show_numbers(self):
        """Open the form with the number of its line in each field."""
        # A number cannot be written into a check box; its column shows where it is.
        filled = {f.name: str(i + 1) for i, group in enumerate(self.groups)
                  for f in group.fields if f.kind in ("text", "choice")}
        self.open_path(_preview(pdfforms.fill(self.source, filled, {})))

    def preview(self):
        """Open the form filled with a few applications."""
        try:
            form = pdfforms.build(self.source.name, "", self.groups, self.entries(), *self._language_and_dates())
        except ValueError as exc:
            messagebox.showinfo(APP_NAME, str(exc), parent=self)
            return
        samples = self.samples[:form.rows or len(self.samples)]
        filled = pdfforms.values(form, samples, self.person, samples[0].date.strftime("%Y-%m"), True)
        self.open_path(_preview(pdfforms.fill(self.source, filled, form.on)))

    def confirm(self):
        """Keep the form, after a question if lines were not looked at."""
        if self.unchecked:
            numbers = ", ".join(str(n + 1) for n in sorted(self.unchecked))
            if not messagebox.askyesno(
                APP_NAME,
                tr(
                    "Ces lignes sont encore à vérifier: {numbers}.\n\nLes "
                    "propositions sont-elles correctes ?"
                ).format(numbers=numbers),
                parent=self,
            ):
                return
        try:
            form = pdfforms.confirm(self.source, self.form_title.get(), self.groups,
                                    self.entries(), *self._language_and_dates())
        except (ValueError, OSError) as exc:
            messagebox.showwarning(APP_NAME, str(exc), parent=self)
            return
        self.destroy()
        self.on_saved(form)


class SignatureWindow(tk.Toplevel):
    """Draw the signature, or take it from a picture.

    Parameters
    ----------
    parent : tkinter.Misc
        The main window.
    on_change : callable
        Called after the signature was stored or deleted.
    """

    #: Size of the drawing area, in pixels at 96 dots per inch.
    WIDTH, HEIGHT = 620, 200

    def __init__(self, parent, on_change):
        super().__init__(parent)
        self.on_change = on_change
        self.width, self.height = theme.px(self, self.WIDTH), theme.px(self, self.HEIGHT)
        self.title(tr("Signature"))
        self.resizable(False, False)
        self.transient(parent)
        self.strokes: list[list[tuple[float, float]]] = []
        self._picture = None
        ttk.Label(
            self,
            wraplength=self.width,
            justify="left",
            text=(
                tr(
                    "Signez dans le cadre avec la souris, le doigt ou un stylet, ou choisissez la"
                    " photo d'une signature sur papier blanc. L'image reste sur cet ordinateur."
                )
            ),
        ).pack(padx=12, pady=(12, 6), anchor="w")
        self.canvas = tk.Canvas(self, width=self.width, height=self.height, background="white",
                                highlightthickness=1, highlightbackground="#888888", cursor="pencil")
        self.canvas.pack(padx=12)
        self.canvas.bind("<ButtonPress-1>", self._start)
        self.canvas.bind("<B1-Motion>", self._move)
        row = ttk.Frame(self)
        row.pack(fill="x", padx=8, pady=10)
        for text, command in ((tr("Effacer"), self.clear), (tr("Choisir une image…"), self.pick)):
            ttk.Button(row, text=text, command=command).pack(side="left", padx=4)
        ttk.Button(row, text=tr("Fermer"), command=self.destroy).pack(side="right", padx=4)
        ttk.Button(row, text=tr("Enregistrer le dessin"), style="Accent.TButton",
                   command=self.save).pack(side="right", padx=4)
        self.delete_btn = ttk.Button(row, text=tr("Supprimer la signature"), command=self.delete)
        self.delete_btn.pack(side="right", padx=4)
        self._show_stored()

    def _show_stored(self):
        """Show the stored signature, reduced to the frame."""
        self.canvas.delete("all")
        self.strokes = []
        exists = signature.signature_path().exists()
        self.delete_btn.state(["!disabled" if exists else "disabled"])
        if exists:
            picture = tk.PhotoImage(master=self, file=str(signature.signature_path()))
            step = max(1, -(-picture.width() // (self.width - 20)),
                       -(-picture.height() // (self.height - 20)))
            self._picture = picture.subsample(step)  # kept, or Tk shows nothing
            self.canvas.create_image(self.width / 2, self.height / 2, image=self._picture)

    def _start(self, event):
        if not self.strokes:
            self.canvas.delete("all")  # the stored one, about to be replaced
        self.strokes.append([(event.x, event.y)])

    def _move(self, event):
        if self.strokes:
            x, y = self.strokes[-1][-1]
            self.canvas.create_line(x, y, event.x, event.y, width=3, fill="#141e5a", capstyle="round")
            self.strokes[-1].append((event.x, event.y))

    def clear(self):
        """Empty the frame; the stored signature is not touched."""
        self.canvas.delete("all")
        self.strokes = []

    def _store(self, make):
        try:
            make()
        except (ValueError, OSError) as exc:
            messagebox.showinfo(APP_NAME, str(exc), parent=self)
            return
        self._show_stored()
        self.on_change()

    def save(self):
        """Store what was drawn."""
        self._store(lambda: signature.from_strokes(self.strokes))

    def pick(self):
        """Store a signature from a picture."""
        f = filedialog.askopenfilename(
            parent=self,
            title=tr("Photo ou scan de la signature"),
            filetypes=[
                ("Images", "*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff"),
                (tr("Tous"), "*.*"),
            ],
        )
        if f:
            self._store(lambda: signature.from_picture(Path(f)))

    def delete(self):
        """Remove the stored signature."""
        signature.signature_path().unlink(missing_ok=True)
        self._show_stored()
        self.on_change()
