"""
The documents a month can be turned into, behind one function.

A :class:`Document` is one entry of the list shown in the window: the official
form 716.007 in one language, the plain list of :mod:`jobmarmot.report` in one
language, or a form of the user's own (:mod:`jobmarmot.pdfforms`).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from . import cantons, form, orppdf, pdfforms, report, signature, texts
from .i18n import tr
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
            return tr("Formulaire ORP 716.007 – {language}").format(
                language=tr(texts.LANGUAGES[self.name]))
        if self.kind == "list":
            return tr("Liste simple, tous pays – {language}").format(
                language=tr(texts.LANGUAGES[self.name]))
        return tr("Mon formulaire: {name}").format(name=self.name)


def available() -> list[Document]:
    """Every document, the user's own forms last."""
    return [*(Document("orp", x) for x in form.OFFICIAL_LANGUAGES),
            *(Document("list", x) for x in texts.LANGUAGES),
            *(Document("custom", f.title) for f in pdfforms.saved_forms())]


def for_canton(code: str, preferred: str = "en") -> Document:
    """The document proposed for a canton, or for people abroad.

    Parameters
    ----------
    code : str
        Code of the canton, or :data:`jobmarmot.cantons.ABROAD`.
    preferred : str, default "en"
        Language of the user, taken where there is a choice.

    Examples
    --------
    >>> for_canton("ZH").key, for_canton("Hors de Suisse").key
    ('orp:de', 'list:en')
    """
    lang = cantons.language(code, preferred)
    return Document("orp", lang) if lang else Document("list", preferred)


def existing(out_dir: Path, month: str) -> list[Path]:
    """The documents of a month that were already generated, of any kind.

    Parameters
    ----------
    out_dir : pathlib.Path
        Folder that receives them.
    month : str
        Month as ``"YYYY-MM"``; without one there is no document.
    """
    if not month or not out_dir.is_dir():
        return []
    # A month with many applications gives several files, "..._2026-12_2.pdf".
    return sorted(p for p in out_dir.iterdir()
                  if re.search(rf"_{re.escape(month)}(?:_\d+)?\.pdf$", p.name))


def generate(document: Document, apps: list[Application], params: dict, month: str,
             out_dir: Path, with_annex: bool = True, signed: bool = False,
             extra_dirs: list[Path] = (), editable: bool = False) -> list[Path]:
    """Write one month as the chosen document.

    Parameters
    ----------
    document : Document
        From :func:`available`.
    apps, params, month, out_dir, with_annex, signed
        See :func:`jobmarmot.form.generate_month_pdf`.
    extra_dirs : list of pathlib.Path, optional
        Folders where a newer French form is looked for first.
    editable : bool, default False
        Whether the fields of a form can still be changed in a PDF reader. Otherwise the values are
        printed on the page and the fields removed.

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
        raise FileNotFoundError(tr("Aucune signature enregistrée."))
    if document.kind == "list":
        return report.generate(apps, params, month, out_dir, document.name, with_annex, signed)
    if document.kind == "orp":
        found = form.official_form(document.name, extra_dirs)
        if found is None:
            raise FileNotFoundError(tr("{label}: ajoutez d'abord le fichier officiel.").format(
                label=document.label))
        # orppdf knows the layout of the French form only.
        received = orppdf.path_for(month) if document.name == "fr" else None
        if received is not None and not received.exists():
            received = None
        return form.generate_month_pdf(apps, params, month, out_dir, found[0], with_annex,
                                       document.name, found[1], signed, received, editable)
    own = next((f for f in pdfforms.saved_forms() if f.title == document.name), None)
    if own is None:
        raise FileNotFoundError(tr("{label}: formulaire introuvable.").format(label=document.label))
    return _custom(own, apps, params, month, out_dir, with_annex, signed, editable)


def _custom(own: pdfforms.CustomForm, apps, params, month, out_dir, with_annex, signed, editable):
    """Fill a form of the user's own; see :func:`generate`."""
    rows = apps_for_month(apps, month)
    if not rows:
        raise ValueError(tr("Aucune postulation pour {month}.").format(month=month))
    # A form without a table is filled once, whatever the number of rows.
    size = own.rows or len(rows)
    chunks = [rows[i:i + size] for i in range(0, len(rows), size)]
    places = pdfforms.signature_boxes(own) if signed else []
    out_dir.mkdir(parents=True, exist_ok=True)
    files = []
    for n, chunk in enumerate(chunks, start=1):
        writer = pdfforms.fill(own.path, pdfforms.values(own, chunk, params, month, with_annex),
                               own.on, editable)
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
