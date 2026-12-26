"""
A list of the month's applications as PDF, for any country.

The page follows the layout of the Swiss form 716.007 (a landscape table with
columns to tick), without its official parts: no form number, no legal text
and no column for assignments by a Swiss placement office. It is not an
official form, which the reader can see from its plain title.
"""

from __future__ import annotations

import datetime as dt
import html
from io import BytesIO
from pathlib import Path

from . import signature, texts
from .fonts import register_for_pdf
from .form import add_annex
from .i18n import tr
from .models import Application
from .workbook import apps_for_month

#: Width of each column in points; together the width between the margins of
#: an A4 page in landscape (842 - 2 × 34).
WIDTHS: tuple[int, ...] = (54, 204, 158, 24, 34, 24, 24, 24, 24, 24, 24, 24, 132)

#: Space kept for the signature, in points.
SIGNATURE_SIZE: tuple[int, int] = (170, 40)


def _upright(text: str, font: str, size: float, height: float):
    """A heading turned by 90°, for a narrow column."""
    from reportlab.pdfbase.pdfmetrics import stringWidth
    from reportlab.platypus import Flowable

    class Upright(Flowable):
        """Text read from bottom to top, in at most two lines."""

        def wrap(self, _width, _height):
            """Take the space of the heading row."""
            return size * 2.3, height

        def draw(self):
            """Write the text, broken at a space if it is too long."""
            lines = [text]
            if stringWidth(text, font, size) > height - 4 and " " in text:
                cut = text.rfind(" ", 0, len(text) * 2 // 3)
                lines = [text[:cut], text[cut + 1:]]
            self.canv.rotate(90)
            self.canv.setFont(font, size)
            for i, line in enumerate(lines):
                self.canv.drawString(2, -size - i * size * 1.15 - (4 if len(lines) == 1 else 0),
                                     line)

    return Upright()


def build(rows: list[Application], params: dict, month: str, lang: str = "fr",
          signed: bool = False, with_annex: bool = False) -> bytes:
    """The list as PDF.

    Parameters
    ----------
    rows : list of Application
        Applications of the month, in the order printed.
    params : dict
        Keys ``name`` and ``avs``; an empty number leaves its line out.
    month : str
        ``"YYYY-MM"``.
    lang : str, default "fr"
        Key of :data:`jobmarmot.texts.LANGUAGES`.
    signed : bool, default False
        Whether to print the stored signature.
    with_annex : bool, default False
        Whether the annex is mentioned below the table.
    """
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import (Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer,
                                    Table, TableStyle)

    font, _bold, heading = register_for_pdf()
    cell = ParagraphStyle("cell", fontName=font, fontSize=8.5, leading=10.5)
    head = ParagraphStyle("head", parent=cell, fontSize=8, leading=9.5)
    title = ParagraphStyle("title", parent=cell, fontName=heading, fontSize=15, leading=19)

    def say(key):
        return texts.word(key, lang)

    def text(value, style=cell):
        return Paragraph(html.escape(value or "").replace("\n", "<br/>"), style)

    def up(key):
        return _upright(say(key), font, 8, 62)

    def tick(on):
        return "X" if on else ""

    titles = [
        [text(say("date"), head), text(say("company"), head), text(say("job"), head),
         text(say("workload"), head), "", text(say("mode"), head), "", "",
         text(say("result"), head), "", "", "", ""],
        ["", "", "", up("full_time"), up("part_time"), up("written"), up("visit"),
         up("telephone"), up("pending"), up("interview"), up("hired"), up("rejected"),
         text(say("reason"), head)]]
    body = []
    for a in rows:
        contact = ", ".join(x for x in (a.contact, a.phone) if x)
        where = ", ".join(x for x in (a.company, a.address) if x)
        result = a.result or "en suspens"
        part = a.activity == "temps partiel"
        body.append([
            a.date.strftime("%d.%m.%Y"), text(where + (f"\n{contact}" if contact else "")),
            text(a.title), tick(a.activity == "plein temps"),
            (a.rate or "X") if part else "",
            tick((a.mode or "électronique") in ("électronique", "lettre")),
            tick(a.mode == "visite"), tick(a.mode == "téléphone"),
            tick(result == "en suspens"), tick(result == "entretien"),
            tick(result == "engagement"), tick(result == "négatif"), text(a.reason)])
    table = Table([*titles, *body], colWidths=WIDTHS, repeatRows=2,
                  rowHeights=[16, 66] + [None] * len(body))
    table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.6, colors.black),
        ("SPAN", (3, 0), (4, 0)), ("SPAN", (5, 0), (7, 0)), ("SPAN", (8, 0), (12, 0)),
        *[("SPAN", (c, 0), (c, 1)) for c in range(3)],
        ("BACKGROUND", (0, 0), (-1, 1), colors.HexColor("#F0F0F0")),
        ("VALIGN", (0, 0), (-1, 1), "TOP"), ("VALIGN", (0, 2), (-1, -1), "MIDDLE"),
        ("FONT", (0, 2), (-1, -1), font, 8.5), ("ALIGN", (3, 2), (11, -1), "CENTER"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (3, 1), (11, 1), 1), ("RIGHTPADDING", (3, 1), (11, 1), 0),
        ("TOPPADDING", (0, 0), (-1, 1), 2), ("BOTTOMPADDING", (0, 0), (-1, 1), 2),
        ("TOPPADDING", (0, 2), (-1, -1), 5), ("BOTTOMPADDING", (0, 2), (-1, -1), 6),
    ]))

    identity = [[text(say("name"), head), params.get("name", "")],
                [text(say("month"), head), texts.month_name(month, lang)]]
    if params.get("avs"):
        identity.insert(1, [text(say("person_id"), head), params["avs"]])
    who = Table(identity, colWidths=(110, 300), hAlign="LEFT")
    who.setStyle(TableStyle([("FONT", (1, 0), (1, -1), font, 10),
                             ("LEFTPADDING", (0, 0), (0, -1), 0),
                             ("TOPPADDING", (0, 0), (-1, -1), 1),
                             ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                             ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))

    picture = ""
    if signed:
        from PIL import Image as Picture
        with Picture.open(signature.signature_path()) as img:
            ratio = img.width / img.height
        width = min(SIGNATURE_SIZE[0], SIGNATURE_SIZE[1] * ratio)
        picture = Image(str(signature.signature_path()), width, width / ratio, mask="auto",
                        hAlign="LEFT")
    foot = Table([[f"{say('date')}:", dt.date.today().strftime("%d.%m.%Y") if signed else "",
                   f"{say('signature')}:", picture]],
                 colWidths=(60, 200, 80, 220), rowHeights=[46], hAlign="LEFT")
    foot.setStyle(TableStyle([("FONT", (0, 0), (-1, -1), font, 10),
                              ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
                              ("LEFTPADDING", (0, 0), (0, -1), 0),
                              ("LINEBELOW", (1, 0), (1, 0), 0.6, colors.black),
                              ("LINEBELOW", (3, 0), (3, 0), 0.6, colors.black)]))

    buf = BytesIO()
    page = landscape(A4)
    doc = SimpleDocTemplate(buf, pagesize=page, leftMargin=34, rightMargin=34, topMargin=32,
                            bottomMargin=34, title=f"{say('report')} {month}",
                            author=params.get("name", ""))

    def footer(canvas, d):
        canvas.setFont(font, 8)
        canvas.drawRightString(page[0] - 34, 18, f"{say('page')} {d.page}")

    end = [Spacer(1, 10), foot]
    if with_annex:
        end += [Spacer(1, 6), text(say("annex_note"))]
    doc.build([Paragraph(html.escape(say("report")), title), Spacer(1, 4), who, Spacer(1, 8),
               table, KeepTogether(end)], onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()


def generate(apps: list[Application], params: dict, month: str, out_dir: Path,
             lang: str = "fr", with_annex: bool = True, signed: bool = False) -> list[Path]:
    """Write the list of a month; returns the file created, in a list.

    The arguments are those of :func:`jobmarmot.form.generate_month_pdf`.

    Raises
    ------
    ValueError
        If the month has no application.
    """
    from pypdf import PdfReader, PdfWriter
    rows = apps_for_month(apps, month)
    if not rows:
        raise ValueError(tr("Aucune postulation pour {month}.").format(month=month))
    writer = PdfWriter(clone_from=PdfReader(
        BytesIO(build(rows, params, month, lang, signed, with_annex))))
    if with_annex:
        add_annex(writer, rows, month, params, lang)
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"Postulations_{month}.pdf"
    with open(out, "wb") as f:
        writer.write(f)
    return [out]
