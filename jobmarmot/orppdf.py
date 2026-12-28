"""
The form 716.007 f that an ORP sends for a month, filled as it is.

Some ORP send a PDF for each month, with the name, the AVS number and the month already printed,
and a barcode. The barcode has another number each month, so it names the document and not the
person, and can neither be reused nor guessed. The PDF itself is therefore kept, one per
month, and the applications are drawn on it. All that the ORP printed stays as it was.

These PDFs have no fields. The places are those of the Word file of the ORP, and :func:`month_of`
refuses a PDF whose headings are elsewhere.
"""

from __future__ import annotations

import re
import shutil
from io import BytesIO
from pathlib import Path

from . import cells, pdfforms, texts
from .i18n import tr

#: Width and height of a page, in points.
PAGE: tuple[float, float] = (842.04, 595.32)

#: Page, left and base line from the top of some headings, to recognise the layout.
HEADINGS: dict[str, list[tuple[int, float, float]]] = {
    "Nom": [(0, 48.6, 102.3)], "Motif": [(0, 680.7, 206.2), (1, 680.7, 113.4)]}

#: Page, number of rows, top of the first one and height of a row.
TABLES: tuple[tuple[int, int, float, float], ...] = ((0, 8, 211.1, 34.01), (1, 6, 118.3, 34.02))

#: Column → left and right edge. The names are those of the fields of the official form.
COLUMNS: dict[str, tuple[float, float]] = {
    "jour-mois ": (47.2, 98.1),  # four cells, 12.7 points apart
    "Entreprise adresse_": (101.1, 297.3), "Description du poste_": (297.3, 437.6),
    "Assignation ORP_": (437.6, 460.8), "à plein temps_": (460.8, 483.9),
    "à temps partiel_": (483.9, 507.2), "par lettre_": (507.2, 530.6),
    "visite personnelle_": (530.6, 553.9), "par téléphone_": (553.9, 577.2),
    "en suspens_": (584.1, 607.7), "entretien_": (607.7, 630.9),
    "engagement_": (630.9, 654.2), "négatif_": (654.2, 677.5), "Motif_": (677.5, 817.0)}

#: Texts below the table → page and left, top, right, bottom: just above the printed line.
BELOW: dict[str, tuple[int, tuple[float, float, float, float]]] = {
    "Date": (1, (140.8, 334.5, 422.3, 348.0)), "Justificatifs": (1, (140.8, 361.0, 422.3, 374.5))}

#: Page and free space above the line of the signature, as left, top, right, bottom.
SIGNATURE_PLACE: tuple[int, tuple[float, float, float, float]] = (1, (652, 330, 808, 373))


def path_for(month: str) -> Path:
    """Where the PDF of a month, ``"YYYY-MM"``, is kept, whether it exists or not."""
    return pdfforms.forms_dir() / "orp" / f"{month}.pdf"


def any_kept() -> bool:
    """Whether the PDF of at least one month was added."""
    return any(path_for("x").parent.glob("*.pdf"))


def month_of(source: Path) -> str:
    """The month printed on a PDF of the ORP, as ``"YYYY-MM"``.

    Parameters
    ----------
    source : pathlib.Path
        The PDF received from the ORP.

    Raises
    ------
    ValueError
        If the file is not a readable PDF, has another layout, or names no month.
    """
    from pypdf import PdfReader
    from pypdf.errors import PyPdfError
    other = tr("Ce fichier n'a pas la mise en page du PDF de l'ORP (716.007 f, sans champs).")
    try:
        pages = list(PdfReader(str(source)).pages)
        found = [_starts(page) for page in pages]
        printed = pages[0].extract_text() if pages else ""
    except (PyPdfError, OSError) as exc:
        raise ValueError(tr("PDF illisible: {error}").format(error=exc)) from exc
    if len(pages) != 2 or any(
            page.get("/Rotate") or abs(float(page.mediabox.width) - PAGE[0]) > 1
            or abs(float(page.mediabox.height) - PAGE[1]) > 1 for page in pages):
        raise ValueError(other)
    for heading, places in HEADINGS.items():
        for number, x, y in places:
            # 2 points: less than would put a text into the next box.
            if not any(word.startswith(heading[:1]) and abs(left - x) < 2 and abs(top - y) < 2
                       for left, top, word in found[number]):
                raise ValueError(other)
    names = "|".join(texts.MONTHS["fr"])
    match = re.search(rf"\b({names})\s+(20\d\d)\b", printed, re.I)
    if match is None:
        raise ValueError(tr("Aucun mois n'est imprimé sur ce PDF."))
    return f"{match[2]}-{texts.MONTHS['fr'].index(match[1].lower()) + 1:02}"


def _starts(page) -> list[tuple[float, float, str]]:
    """Left, base line from the top, and text of each piece of text of a page.

    The operators are read directly: the pieces given by ``extract_text`` are joined, and
    their place is not the same in all versions of pypdf.
    """
    from pypdf.generic import ContentStream
    out, place = [], (0.0, 0.0)
    for operands, operator in ContentStream(page.get_contents(), page.pdf).operations:
        if operator == b"Tm":
            place = float(operands[4]), PAGE[1] - float(operands[5])
        elif operator in (b"TJ", b"Tj"):
            parts = operands[0] if operator == b"TJ" else operands
            out.append((*place, "".join(p for p in parts if isinstance(p, str))))
    return out


def add(source: Path) -> str:
    """Keep the PDF of the ORP for its month, and return this month.

    An earlier PDF for the same month is replaced. The copy stays in the settings folder of this
    computer, see :func:`path_for`.

    Raises
    ------
    ValueError
        As :func:`month_of`.
    """
    month = month_of(source)
    path = path_for(month)
    path.parent.mkdir(parents=True, exist_ok=True)
    if source.resolve() != path.resolve():
        shutil.copyfile(source, path)
    return month


def fill(path: Path, values: dict[str, str]):
    """Draw the applications on a PDF of the ORP.

    Parameters
    ----------
    path : pathlib.Path
        The PDF, from :func:`path_for`.
    values : dict of str to str
        From :func:`jobmarmot.form.form_values`. The name, the AVS number and the month are left
        out, since the ORP has printed them.

    Returns
    -------
    pypdf.PdfWriter
    """
    from pypdf import PdfReader, PdfWriter
    from reportlab.pdfgen.canvas import Canvas

    buffer = BytesIO()
    canvas = Canvas(buffer, pagesize=PAGE)
    first = 1
    for number, rows, top, height in TABLES:
        for row in range(rows):
            y = PAGE[1] - top - row * height
            for column, (left, right) in COLUMNS.items():
                value, box = values.get(f"{column}{first + row}", ""), (left, y - height, right, y)
                if value == "/Ja":
                    cells.cross(canvas, box)
                elif value and value != "/Off":
                    if column == "jour-mois ":
                        cells.digits(canvas, box, value, 4, 12)
                    else:
                        cells.text(canvas, box, value, 9, wrap=True)
        first += rows
        for name, (page, (left, upper, right, lower)) in BELOW.items():
            if page == number and values.get(name):
                box = (left, PAGE[1] - lower, right, PAGE[1] - upper)
                cells.text(canvas, box, values[name], 10)
        canvas.showPage()
    canvas.save()

    writer = PdfWriter(clone_from=str(path))
    for page, drawn in zip(writer.pages, PdfReader(buffer).pages):
        page.merge_page(drawn)
    return writer
