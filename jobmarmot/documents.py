"""
The documents a month can be turned into, behind one function.

A :class:`Document` is one entry of the list shown in the window: the official
form 716.007 in one language, the plain list of :mod:`jobmarmot.report` in one
language, or a form of the user's own (:mod:`jobmarmot.pdfforms`).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from . import cantons, form, pdfforms, report, signature, texts
from .models import Application
from .workbook import apps_for_month


@dataclass(frozen=True)
class Document:
    """One kind of document.

    Attributes
    ----------
    kind : str
        ``"orp"``, ``"list"`` or ``"custom"``.
    name : str
        Language for the first two, title of the form for the third.
    """

    kind: str
    name: str

    @property
    def key(self) -> str:
        """Text kept in the settings, e.g. ``"orp:fr"``."""
        return f"{self.kind}:{self.name}"

    @property
    def label(self) -> str:
        """Text shown in the window."""
        if self.kind == "orp":
            return f"Formulaire ORP 716.007 – {texts.LANGUAGES[self.name]}"
        if self.kind == "list":
            return f"Liste simple, tous pays – {texts.LANGUAGES[self.name]}"
        return f"Mon formulaire: {self.name}"


def available() -> list[Document]:
    """Every document, the user's own forms last."""
    return [*(Document("orp", x) for x in form.OFFICIAL_LANGUAGES),
            *(Document("list", x) for x in texts.LANGUAGES),
            *(Document("custom", f.title) for f in pdfforms.saved_forms())]


def for_canton(code: str) -> Document:
    """The document proposed for a canton, or for people abroad.

    Examples
    --------
    >>> for_canton("ZH").key, for_canton("Hors de Suisse").key
    ('orp:de', 'list:en')
    """
    lang = cantons.language(code)
    return Document("orp", lang) if lang else Document("list", "en")


def generate(document: Document, apps: list[Application], params: dict, month: str,
             out_dir: Path, with_annex: bool = True, signed: bool = False,
             extra_dirs: list[Path] = ()) -> list[Path]:
    """Write one month as the chosen document.

    Parameters
    ----------
    document : Document
        From :func:`available`.
    apps, params, month, out_dir, with_annex, signed
        See :func:`jobmarmot.form.generate_month_pdf`.
    extra_dirs : list of pathlib.Path, optional
        Folders where a newer French form is looked for first.

    Returns
    -------
    list of pathlib.Path
        The files created. A month with more applications than the form has
        rows gives several.

    Raises
    ------
    ValueError
        If the month has no application.
    FileNotFoundError
        If the form or the signature is missing.
    """
    if signed and not signature.signature_path().exists():
        raise FileNotFoundError("Aucune signature enregistrée.")
    if document.kind == "list":
        return report.generate(apps, params, month, out_dir, document.name, with_annex, signed)
    if document.kind == "orp":
        found = form.official_form(document.name, extra_dirs)
        if found is None:
            raise FileNotFoundError(f"{document.label}: ajoutez d'abord le fichier officiel.")
        return form.generate_month_pdf(apps, params, month, out_dir, found[0], with_annex,
                                       document.name, found[1], signed)
    own = next((f for f in pdfforms.saved_forms() if f.title == document.name), None)
    if own is None:
        raise FileNotFoundError(f"{document.label}: formulaire introuvable.")
    return _custom(own, apps, params, month, out_dir, with_annex, signed)


def _custom(own: pdfforms.CustomForm, apps, params, month, out_dir, with_annex, signed):
    """Fill a form of the user's own; see :func:`generate`."""
    rows = apps_for_month(apps, month)
    if not rows:
        raise ValueError(f"Aucune postulation pour {month}.")
    # A form without a table is filled once, whatever the number of rows.
    size = own.rows or len(rows)
    chunks = [rows[i:i + size] for i in range(0, len(rows), size)]
    places = pdfforms.signature_boxes(own) if signed else []
    out_dir.mkdir(parents=True, exist_ok=True)
    files = []
    for n, chunk in enumerate(chunks, start=1):
        writer = pdfforms.fill(own.path, pdfforms.values(own, chunk, params, month, with_annex),
                               own.on)
        if places:
            pdfforms.hide(writer, {n for n, e in own.entries.items() if e == "signature"})
        for page, box in places:
            signature.stamp(writer.pages[page], box)
        if with_annex:
            form.add_annex(writer, chunk, month, params, own.lang)
        suffix = f"_{n}" if len(chunks) > 1 else ""
        out = out_dir / f"{Path(own.file).stem}_{month}{suffix}.pdf"
        with open(out, "wb") as f:
            writer.write(f)
        files.append(out)
    return files
