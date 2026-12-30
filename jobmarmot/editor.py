"""Window in which one application is typed or corrected, without opening Excel."""

from __future__ import annotations

import dataclasses
import datetime as dt
import tkinter as tk
import webbrowser
from tkinter import messagebox, ttk

from . import addresses, headings, palettes, theme
from .i18n import current, mark, tr
from .models import (ACTIVITIES, APP_DATES, APP_NAME, KEY_TO_HEADER, MAX_LENGTH, MODES, YESNO,
                     Application, change_status, parse_date, status_of, without_icons)

#: Statuses offered, with the words of the form 716.007. A post that is only
#: saved has no date and is not listed in the main window.
STATUS_LABELS: dict[str, str] = {
    "applied": mark("En suspens"), "interview": mark("Entretien"), "hired": mark("Engagement"),
    "rejected": mark("Négatif"), "withdrawn": mark("Retirée"),
}

#: Lines of entries: attributes of :class:`~jobmarmot.models.Application`, two on a line.
JOB_FIELDS = (("title",), ("company",), ("street", "house_number"), ("postcode", "town"),
              ("po_box", "country"), ("contact", "phone"), ("ref", "url"), ("post_url",), ("activity", "rate"), ("mode", "assigned"))
FOLLOW_UP_FIELDS = (("date", "interview_date"), ("rejected_date", "hired_date"))

#: Entries with a list of values; the others are free text.
CHOICES = {"activity": ["", *ACTIVITIES], "mode": MODES, "assigned": YESNO}


def as_text(value) -> str:
    """A value as the window shows it; dates as ``dd.mm.yyyy``."""
    return value.strftime("%d.%m.%Y") if isinstance(value, dt.date) else str(value or "")


class EditWindow(tk.Toplevel):
    """Every value of one application, with a button to save them.

    Parameters
    ----------
    parent : tkinter.Misc
        The main window.
    app : Application
        The application to show. It is not changed.
    save : callable
        Called with the changed attributes (dict), then with a function to call
        once they are written, and with another one to call if that fails. The window
        stays open until then, so that nothing typed is lost.
    new : bool, default False
        Whether the application is not in the workbook yet.
    """

    def __init__(self, parent, app: Application, save, new: bool = False):
        super().__init__(parent)
        self.app, self._save, self._new = app, save, new
        self.title(tr("Nouvelle postulation") if new else f"{app.company} — {app.title}"[:90])
        height = min(theme.px(self, 760), self.winfo_screenheight() - theme.px(self, 90))
        self.geometry(f"{theme.px(self, 860)}x{height}")
        self.minsize(theme.px(self, 720), min(theme.px(self, 620), height))
        self.transient(parent)
        #: Names of the countries in the language of the window; the workbook keeps the code.
        self._countries = {addresses.country_name(code, current()): code for code in addresses.names()}
        self.vars: dict[str, tk.StringVar] = {}
        self.texts: dict[str, tk.Text] = {}
        self.status = tk.StringVar(
            value=tr(STATUS_LABELS.get(status_of(app), STATUS_LABELS["applied"])))
        self._build()
        self._initial, self._first_status = self.values(), self.status.get()
        self.contour = theme.Contour(self)
        self._watch()
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda _e: self.close())
        self.bind("<Control-s>", lambda _e: self.save())

    # ------------------------------------------------------------------ UI
    def _build(self):
        # The buttons are placed first, so that the texts never push them out.
        foot = ttk.Frame(self)
        foot.pack(side="bottom", fill="x", padx=10, pady=8)
        self.save_btn = ttk.Button(foot, text=tr("Enregistrer"), style="Accent.TButton",
                                   command=self.save)
        self.save_btn.pack(side="right", padx=6)
        ttk.Button(foot, text=tr("Annuler"), command=self.close).pack(side="right", padx=6)
        self.message = ttk.Label(foot, foreground=theme.colour(self, "error"),
                                 wraplength=theme.px(self, 560), justify="left")
        self.message.pack(side="left", padx=6)

        follow = theme.section(self, tr("Suivi"), "profile")
        follow.pack(fill="x", padx=10, pady=(10, 4))
        ttk.Label(follow, text=tr("Statut")).grid(row=0, column=0, sticky="w", padx=6, pady=3)
        box = ttk.Combobox(follow, textvariable=self.status, state="readonly", width=16,
                           values=[tr(label) for label in STATUS_LABELS.values()])
        box.grid(row=0, column=1, sticky="w", padx=6, pady=3)
        box.bind("<<ComboboxSelected>>", lambda _e: self.status_chosen())
        self._entry(follow, "reason", 0, 2)
        self._lines(follow, FOLLOW_UP_FIELDS, 1)

        job = theme.section(self, tr("Poste"), "tasks")
        job.pack(fill="x", padx=10, pady=4)
        self._lines(job, JOB_FIELDS, 0)
        ttk.Button(job, text=tr("Ouvrir"), command=self.open_link).grid(
            row=[("url" in line) for line in JOB_FIELDS].index(True), column=4, padx=(0, 6))

        self._text("notes", 3, expand=False)
        self._text("description", 8, expand=True)
        theme.tag_sections(self.texts["description"])
        self._colouring = None
        self._colour_description()
        self.texts["description"].bind("<<Modified>>", lambda _e: self._description_typed())

    def _lines(self, frame, lines, first: int):
        for r, keys in enumerate(lines, start=first):
            for i, key in enumerate(keys):
                self._entry(frame, key, r, 2 * i, span=3 if len(keys) == 1 else 1)
        frame.columnconfigure(1, weight=1)
        frame.columnconfigure(3, weight=1)

    def _entry(self, frame, key: str, row: int, column: int, span: int = 1):
        text = as_text(getattr(self.app, key))
        if key == "country":
            text = addresses.country_name(text, current())
        var = self.vars[key] = tk.StringVar(value=tr(text) if key in CHOICES else text)
        ttk.Label(frame, text=tr("Postulée le") if key == "date" else tr(KEY_TO_HEADER[key])).grid(
            row=row, column=column, sticky="w", padx=6, pady=3)
        if key in CHOICES:
            widget = ttk.Combobox(frame, textvariable=var, state="readonly", width=16,
                                  values=[tr(value) for value in CHOICES[key]])
        elif key == "country":
            # Not read-only: typing a name or a code is faster than a list of 250.
            first = [addresses.country_name(code, current()) for code in ("CH", "LI", "DE", "FR", "IT", "AT")]
            widget = ttk.Combobox(frame, textvariable=var, width=28,
                                  values=[*first, *sorted(self._countries.keys() - set(first))])
        else:
            widget = ttk.Entry(frame, textvariable=var, width=12 if key in APP_DATES else 30)
        short = key in CHOICES or key in APP_DATES
        widget.grid(row=row, column=column + 1, columnspan=span, padx=6, pady=3,
                    sticky="w" if short else "ew")

    def _text(self, key: str, height: int, expand: bool):
        frame = theme.section(self, tr(KEY_TO_HEADER[key]),
                              "offer" if key == "notes" else "company")
        frame.pack(fill="both" if expand else "x", expand=expand, padx=10, pady=4)
        text = self.texts[key] = tk.Text(frame, height=height, wrap="word", undo=True,
                                         font="SunValleyBodyFont", relief="flat", padx=6,
                                         pady=4)
        bar = ttk.Scrollbar(frame, orient="vertical", command=text.yview)
        text.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        text.pack(side="left", fill="both", expand=True)
        text.insert("1.0", without_icons(getattr(self.app, key)))
        text.edit_reset()  # Ctrl+Z must not empty the text that was there

    # ------------------------------------------------------------- content
    def changed(self) -> bool:
        """Whether something was typed or chosen that is not saved."""
        return self.values() != self._initial or self.status.get() != self._first_status

    def _watch(self):
        """Show around the window whether something is not saved."""
        self.contour.show(not self.changed())
        self._watching = self.after(200, self._watch)

    def destroy(self):
        """Close the window without asking."""
        theme.cancel(self, self._watching, self._colouring)
        super().destroy()

    def _colour_description(self):
        """Colour the headings of the description, without changing the text."""
        self._colouring = None
        text = self.texts["description"]
        for kind in ("", *palettes.SECTIONS):
            text.tag_remove(f"head-{kind}", "1.0", "end")
            text.tag_remove(f"body-{kind}", "1.0", "end")
        lines = headings.sections(text.get("1.0", "end-1c"))
        for (number, form, kind, _line), following in zip(lines, [*lines[1:], None]):
            # The empty lines that follow belong to the section, unless a new one begins.
            last = following[0] if following and following[1] != "head" else number + 1
            tag = "head" if form == "head" else "body"
            if tag == "head" or kind:
                text.tag_add(f"{tag}-{kind}", f"{number + 1}.0", f"{last + 1}.0"
                             if tag == "body" else f"{number + 2}.0")
        text.edit_modified(False)

    def _description_typed(self):
        """Colour again a moment after the last change."""
        if self.texts["description"].edit_modified():
            if self._colouring:
                self.after_cancel(self._colouring)
            self._colouring = self.after(300, self._colour_description)

    def values(self) -> dict[str, str]:
        """What the window shows now, by attribute."""
        shown = {key: var.get().strip() for key, var in self.vars.items()}
        shown.update({key: t.get("1.0", "end").strip() for key, t in self.texts.items()})
        return shown

    def _status(self) -> str:
        return next(k for k, label in STATUS_LABELS.items() if tr(label) == self.status.get())

    def status_chosen(self):
        """Fill in what the new status implies, where the user sees it."""
        shown = self.values()
        now = dataclasses.replace(self.app, reason=shown["reason"], **{
            key: parse_date(shown[key]) for key in ("rejected_date", "hired_date")})
        for key, value in change_status(now, self._status()).items():
            if key in self.vars:
                self.vars[key].set(as_text(value))

    def changes(self) -> dict[str, object]:
        """The attributes the user changed, with their new values.

        Raises
        ------
        ValueError
            If a value is not usable; the message is for the user.
        """
        out: dict[str, object] = {}
        for key, text in self.values().items():
            if text == self._initial[key]:
                continue
            value: object = text
            if key in APP_DATES:
                value = parse_date(text)
                if text and value is None:
                    raise ValueError(
                        tr("« {text} » n'est pas une date (jj.mm.aaaa).").format(text=text)
                    )
                if key == "date" and value is None:
                    raise ValueError(tr("La date de la postulation est nécessaire au formulaire."))
            elif key in CHOICES:
                # The workbook keeps the French word, whatever is shown.
                value = next((v for v in CHOICES[key] if tr(v) == text), text)
            elif key == "rate":
                value = text.rstrip(" %")
            elif key == "country" and text:
                value = self._countries.get(text) or addresses.country_code(text)
                if not value:
                    raise ValueError(tr("« {text} » n'est pas un pays connu.").format(text=text))
            elif key in ("url", "post_url") and text and not text.startswith(("http://", "https://")):
                value = "https://" + text
            elif len(text) > MAX_LENGTH.get(key, len(text)):
                raise ValueError(
                    tr("{field}: {n} caractères, au plus {most} sont possibles dans Excel.").format(
                        field=tr(KEY_TO_HEADER[key]), n=len(text), most=MAX_LENGTH[key]
                    )
                )
            out[key] = value
        if out.keys() & set(addresses.PARTS):
            # The forms print the address in one line.
            parts = {key: str(out.get(key, getattr(self.app, key))) for key in addresses.PARTS}
            out["address"] = addresses.compose(parts, self.app.address)
        if not self.vars["company"].get().strip() and not self.vars["title"].get().strip():
            raise ValueError(tr("Indiquez au moins l'entreprise ou le poste."))
        if self.status.get() != self._first_status:
            new = change_status(self.app, self._status())
            out.update({key: new[key] for key in ("result", "at_status") if key in new})
        return out

    # ------------------------------------------------------------- actions
    def open_link(self):
        """Open the address shown, even before it is saved."""
        url = (self.vars["post_url"].get() or self.vars["url"].get()).strip()
        if url:
            webbrowser.open(url if url.startswith(("http://", "https://")) else "https://" + url)

    def save(self):
        """Have the changes written; the window closes once they are."""
        if self.save_btn.instate(["disabled"]):
            return  # Ctrl+S while the previous request is still running
        try:
            changes = self.changes()
        except ValueError as exc:
            self.message.configure(text=str(exc))
            return
        if not changes and not self._new:  # a new one may be right as it was proposed
            self.destroy()
            return
        self.message.configure(text="")
        self.save_btn.state(["disabled"])
        self._save(changes, self.destroy, self._failed)

    def _failed(self):
        if self.winfo_exists():
            self.save_btn.state(["!disabled"])
            self.message.configure(
                text=tr("Rien n'a été enregistré. Vos modifications sont encore ici."))

    def close(self) -> bool:
        """Close the window, asking first if something was changed.

        Returns
        -------
        bool
            Whether the window is closed.
        """
        if self.changed():
            answer = messagebox.askyesnocancel(APP_NAME, tr("Enregistrer les modifications ?"),
                                               parent=self)
            if answer:
                self.save()
            if answer is not False:
                return False
        self.destroy()
        return True
