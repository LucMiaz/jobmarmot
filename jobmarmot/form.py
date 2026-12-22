"""
The ORP form 716.007 f and its annex, as PDF.

"Preuves des recherches personnelles effectuées en vue de trouver un emploi"
has 14 rows (:data:`~jobmarmot.models.ROWS_PER_FORM`); a month with more
applications gives several forms. The annex holds the full job descriptions.
The empty form is shipped in ``jobmarmot/data``.
"""

from __future__ import annotations

import datetime as dt
import html
import os
import re
from pathlib import Path

from .models import ROWS_PER_FORM, Application
from .workbook import apps_for_month

TEMPLATE_NAME = "preuves-des-recherches-personnelles-effectuees-en-vue-de-trouver-emploi_716.007f.pdf"

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
        "septembre", "octobre", "novembre", "décembre"]


def find_template(extra_dirs: list[Path] = ()) -> Path | None:
    """The empty form: a copy in *extra_dirs* if any, else the shipped one.

    Looking in the user's folder first lets a newer edition of the form be
    used without waiting for a new release.

    Parameters
    ----------
    extra_dirs : list of pathlib.Path, optional
        Folders searched before the package data.

    Returns
    -------
    pathlib.Path or None
        None only if the package data are missing.
    """
    for d in [*extra_dirs, Path(__file__).resolve().parent / "data"]:
        p = Path(d) / TEMPLATE_NAME
        if p.exists():
            return p
    return None


def _clip(s: str, n: int) -> str:
    s = re.sub(r"[ \t]+", " ", s or "").strip()
    return s if len(s) <= n else s[:n - 1].rstrip() + "…"


def form_values(rows: list[Application], params: dict, month: str,
                annex_note: str = "") -> dict[str, str]:
    """Field values for one form (max. 14 rows)."""
    y, m = map(int, month.split("-"))
    v = {
        "Nom et prénoms": params.get("name", ""),
        "No AVS": re.sub(r"\D", "", params.get("avs", ""))[:13],
        "Mois et année": f"{MOIS[m - 1]} {y}",
        "Date": dt.date.today().strftime("%d.%m.%Y"),
        "Justificatifs": annex_note,
    }
    for i, a in enumerate(rows, start=1):
        v[f"jour-mois {i}"] = a.date.strftime("%d%m")
        addr = ", ".join(x for x in (a.company, a.address) if x)
        contact = ", ".join(x for x in (a.contact, a.phone) if x)
        v[f"Entreprise adresse_{i}"] = _clip(addr + ("\n" + contact if contact else ""), 180)
        v[f"Description du poste_{i}"] = _clip(a.title, 120)
        v[f"Motif_{i}"] = _clip(a.reason, 120)
        checks = {
            f"Assignation ORP_{i}": a.assigned.lower() == "oui",
            f"à plein temps_{i}": a.activity == "plein temps",
            f"à temps partiel_{i}": a.activity == "temps partiel",
            f"par lettre_{i}": a.mode in ("électronique", "lettre", ""),
            f"visite personnelle_{i}": a.mode == "visite",
            f"par téléphone_{i}": a.mode == "téléphone",
            f"en suspens_{i}": (a.result or "en suspens") == "en suspens",
            f"entretien_{i}": a.result == "entretien",
            f"engagement_{i}": a.result == "engagement",
            f"négatif_{i}": a.result == "négatif",
        }
        for name, on in checks.items():
            v[name] = "/Ja" if on else "/Off"
        if a.activity == "temps partiel" and a.rate and a.rate not in a.title:
            # The form has no field for the %, so it goes with the title.
            v[f"Description du poste_{i}"] = _clip(f"{a.title} ({a.rate} %)", 120)
    return v


def fill_form(template: Path, values: dict[str, str]):
    """Return a PdfWriter holding the filled form."""
    from pypdf import PdfWriter
    from pypdf.generic import BooleanObject, NameObject, NumberObject

    w = PdfWriter(clone_from=str(template))
    # The day/month and AVS boxes are drawn as separate cells: turn those
    # fields into "comb" fields so each digit lands in its own cell.
    for page in w.pages:
        for annot in page.get("/Annots", []) or []:
            a = annot.get_object()
            t = a.get("/T")
            if t == "No AVS" or (isinstance(t, str) and t.startswith("jour-mois")):
                a[NameObject("/MaxLen")] = NumberObject(13 if t == "No AVS" else 4)
                a[NameObject("/Ff")] = NumberObject((int(a.get("/Ff", 0)) | (1 << 24)) & ~(1 << 12))
    for page in w.pages:
        page_vals = {}
        for annot in page.get("/Annots", []) or []:
            a = annot.get_object()
            name = a.get("/T")
            if name is None and a.get("/Parent") is not None:
                name = a["/Parent"].get_object().get("/T")
            if name in values:
                page_vals[name] = values[name]
        if page_vals:
            w.update_page_form_field_values(page, page_vals, auto_regenerate=False)
    # Let PDF viewers redraw the text with proper wrapping and rotation.
    w._root_object["/AcroForm"][NameObject("/NeedAppearances")] = BooleanObject(True)
    return w


def build_annex(rows: list[Application], month: str, params: dict) -> bytes:
    """PDF annex with the full description of every listed job."""
    from io import BytesIO
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import (HRFlowable, KeepTogether, Paragraph,
                                    SimpleDocTemplate, Spacer)

    font, bold = "Helvetica", "Helvetica-Bold"
    for reg, bld in ((r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf"),
                     ("/System/Library/Fonts/Supplemental/Arial.ttf",
                      "/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
                     ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                      "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")):
        if os.path.exists(reg) and os.path.exists(bld):
            try:
                pdfmetrics.registerFont(TTFont("Body", reg))
                pdfmetrics.registerFont(TTFont("BodyB", bld))
                font, bold = "Body", "BodyB"
                break
            except Exception:
                pass

    ss = getSampleStyleSheet()
    body = ParagraphStyle("b", parent=ss["Normal"], fontName=font, fontSize=9.5, leading=12.5, alignment=TA_LEFT)
    small = ParagraphStyle("s", parent=body, fontSize=8.5, leading=11, textColor="#444444")
    h1 = ParagraphStyle("h1", parent=body, fontName=bold, fontSize=14, leading=18, spaceAfter=4)
    h2 = ParagraphStyle("h2", parent=body, fontName=bold, fontSize=11, leading=14, spaceBefore=6)

    def esc(s):
        return html.escape(s or "").replace("\n", "<br/>")

    y, m = map(int, month.split("-"))
    story = [Paragraph(f"Annexe — descriptions des postes, {MOIS[m - 1]} {y}", h1),
             Paragraph(esc(f"{params.get('name', '')}   No AVS {params.get('avs', '')}"), small),
             Spacer(1, 4 * mm)]
    for i, a in enumerate(rows, start=1):
        meta = [f"Date de postulation: {a.date.strftime('%d.%m.%Y')}"]
        if a.address:
            meta.append(f"Lieu: {a.address}")
        if a.activity:
            meta.append(f"Activité: {a.activity}" + (f" ({a.rate} %)" if a.rate else ""))
        meta.append(f"Résultat: {a.result or 'en suspens'}")
        head = [Paragraph(esc(f"{i}. {a.title} — {a.company}"), h2),
                Paragraph(esc("   ·   ".join(meta)), small)]
        if a.url:
            head.append(Paragraph(f'<link href="{html.escape(a.url)}">{esc(a.url)}</link>', small))
        story.append(KeepTogether(head + [Spacer(1, 2 * mm)]))
        desc = a.description or "(description non enregistrée)"
        for para in re.split(r"\n\s*\n", desc):
            story.append(Paragraph(esc(para.strip()), body))
            story.append(Spacer(1, 1.5 * mm))
        story.append(HRFlowable(width="100%", color="#BBBBBB", spaceBefore=3 * mm, spaceAfter=2 * mm))

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=16 * mm, bottomMargin=16 * mm,
                            title=f"Annexe ORP {month}")

    def footer(canvas, d):
        canvas.setFont(font, 8)
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Annexe ORP {month} — page {d.page}")

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()


def generate_month_pdf(apps: list[Application], params: dict, month: str,
                       out_dir: Path, template: Path, with_annex: bool = True) -> list[Path]:
    """Write the filled form(s) for a month; returns the files created."""
    from io import BytesIO
    from pypdf import PdfReader

    rows = apps_for_month(apps, month)
    if not rows:
        raise ValueError(f"Aucune postulation pour {month}.")
    out_dir.mkdir(parents=True, exist_ok=True)
    chunks = [rows[i:i + ROWS_PER_FORM] for i in range(0, len(rows), ROWS_PER_FORM)]
    files = []
    for n, chunk in enumerate(chunks, start=1):
        note = "Annexe: descriptions des postes" if with_annex else ""
        writer = fill_form(template, form_values(chunk, params, month, note))
        if with_annex:
            annex = PdfReader(BytesIO(build_annex(chunk, month, params)))
            for p in annex.pages:
                writer.add_page(p)
        suffix = f"_{n}" if len(chunks) > 1 else ""
        out = out_dir / f"ORP_preuves_{month}{suffix}.pdf"
        with open(out, "wb") as f:
            writer.write(f)
        files.append(out)
    return files
