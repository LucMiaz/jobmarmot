"""
The ORP form 716.007 f and its annex, as PDF.

"Preuves des recherches personnelles effectuées en vue de trouver un emploi"
has 14 rows (:data:`~jobmarmot.models.ROWS_PER_FORM`); a month with more
applications gives several forms. The annex holds the full job descriptions.
The empty French form is shipped in ``jobmarmot/data``.

The German and Italian forms, 716.007 d and i, have the same layout but other
field names. The user adds the official file once with :func:`add_official`,
which finds each field by its place on the page.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import re
import shutil
from pathlib import Path

from . import pdfforms, signature, texts
from .i18n import tr
from .models import ROWS_PER_FORM, Application
from .workbook import apps_for_month

TEMPLATE_NAME = "preuves-des-recherches-personnelles-effectuees-en-vue-de-trouver-emploi_716.007f.pdf"

#: Languages of the form 716.007.
OFFICIAL_LANGUAGES: tuple[str, ...] = ("fr", "de", "it")

#: Page of the unemployment insurance that offers the form, per language.
OFFICIAL_PAGES: dict[str, str] = {
    "fr": "https://www.arbeit.swiss/secoalv/fr/home/service/formulare.html",
    "de": "https://www.arbeit.swiss/secoalv/de/home/service/formulare.html",
    "it": "https://www.arbeit.swiss/secoalv/it/home/service/formulare.html",
}

#: Page (0-indexed) and free space after "Signature de l'assuré(e):" down to
#: the line, as left, top, right, bottom in points of the page as seen.
SIGNATURE_PLACE: tuple[int, tuple[float, float, float, float]] = (1, (655, 338, 811, 378))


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


def official_form(lang: str, extra_dirs: list[Path] = ()) -> tuple[Path, dict] | None:
    """The form 716.007 in one language, with the names of its fields.

    Parameters
    ----------
    lang : str
        One of :data:`OFFICIAL_LANGUAGES`.
    extra_dirs : list of pathlib.Path, optional
        See :func:`find_template`; used for the French form only.

    Returns
    -------
    tuple of (pathlib.Path, dict) or None
        The empty form, and its names: French name → ``[name, ticked state]``.
        The dict is empty for the French form. None when the user has not
        added the form of this language yet.
    """
    if lang == "fr":
        template = find_template(extra_dirs)
        return (template, {}) if template else None
    path = pdfforms.forms_dir() / f"716.007-{lang}.pdf"
    try:
        # Not ".json": these are not among the forms of pdfforms.saved_forms.
        names = json.loads(path.with_suffix(".names").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return (path, names) if path.exists() else None


def add_official(lang: str, source: Path) -> None:
    """Keep the official German or Italian form chosen by the user.

    Raises
    ------
    ValueError
        If the file does not have the layout of the form 716.007. It can still
        be added as a form of the user's own, see :mod:`jobmarmot.pdfforms`.
    """
    def middle(f):
        return (f.page, f.kind, (f.box[0] + f.box[2]) / 2, (f.box[1] + f.box[3]) / 2)

    known, others = pdfforms.read_fields(find_template()), pdfforms.read_fields(source)
    names = {}
    for f in known:
        page, kind, x, y = middle(f)
        near = [o for o in others if middle(o)[:2] == (page, kind)
                and abs(middle(o)[2] - x) < 8 and abs(middle(o)[3] - y) < 8]
        if len(near) != 1:
            raise ValueError(tr("Ce fichier n'a pas la mise en page du formulaire 716.007. "
                             "Ajoutez-le avec « Ajouter un formulaire PDF… »."))
        names[f.name] = [near[0].name, near[0].on]
    path = pdfforms.forms_dir() / f"716.007-{lang}.pdf"
    path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, path)
    path.with_suffix(".names").write_text(json.dumps(names, ensure_ascii=False), encoding="utf-8")


def _clip(s: str, n: int) -> str:
    s = re.sub(r"[ \t]+", " ", s or "").strip()
    return s if len(s) <= n else s[:n - 1].rstrip() + "…"


def form_values(rows: list[Application], params: dict, month: str,
                annex_note: str = "", lang: str = "fr") -> dict[str, str]:
    """Field values for one form (max. 14 rows), by French field name."""
    v = {
        "Nom et prénoms": params.get("name", ""),
        "No AVS": re.sub(r"\D", "", params.get("avs", ""))[:13],
        "Mois et année": texts.month_name(month, lang),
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


def fill_form(template: Path, values: dict[str, str], names: dict | None = None):
    """Return a PdfWriter holding the filled form.

    Parameters
    ----------
    template : pathlib.Path
        The empty form.
    values : dict of str to str
        From :func:`form_values`.
    names : dict, optional
        Names of the fields in another language, from :func:`official_form`.
    """
    from pypdf import PdfWriter
    from pypdf.generic import BooleanObject, NameObject, NumberObject

    # Cells of one digit: French name, translated if needed, → number of cells.
    combs = {"No AVS": 13, **{n: 4 for n in values if n.startswith("jour-mois")}}
    if names:
        combs = {names[n][0]: size for n, size in combs.items()}
        values = {names[n][0]: names[n][1] if v == "/Ja" else v
                  for n, v in values.items() if n in names}
    w = PdfWriter(clone_from=str(template))
    # The day/month and AVS boxes are drawn as separate cells: turn those
    # fields into "comb" fields so each digit lands in its own cell.
    for page in w.pages:
        for annot in page.get("/Annots", []) or []:
            a = annot.get_object()
            t = a.get("/T")
            if t in combs:
                a[NameObject("/MaxLen")] = NumberObject(combs[t])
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


def register_fonts() -> tuple[str, str]:
    """Fonts of the generated pages: names of the regular and the bold one.

    Arial or DejaVu is embedded when present, since the built-in Helvetica
    lacks many letters. Helvetica is the fallback.
    """
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFError, TTFont
    for reg, bld in ((r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf"),
                     ("/System/Library/Fonts/Supplemental/Arial.ttf",
                      "/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
                     ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                      "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")):
        if os.path.exists(reg) and os.path.exists(bld):
            try:
                pdfmetrics.registerFont(TTFont("Body", reg))
                pdfmetrics.registerFont(TTFont("BodyB", bld))
                return "Body", "BodyB"
            except (TTFError, OSError):
                continue  # a damaged font file: try the next one
    return "Helvetica", "Helvetica-Bold"


def build_annex(rows: list[Application], month: str, params: dict, lang: str = "fr") -> bytes:
    """PDF annex with the full description of every listed job."""
    from io import BytesIO
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (HRFlowable, KeepTogether, Paragraph,
                                    SimpleDocTemplate, Spacer)

    font, bold = register_fonts()
    ss = getSampleStyleSheet()
    body = ParagraphStyle("b", parent=ss["Normal"], fontName=font, fontSize=9.5, leading=12.5, alignment=TA_LEFT)
    small = ParagraphStyle("s", parent=body, fontSize=8.5, leading=11, textColor="#444444")
    h1 = ParagraphStyle("h1", parent=body, fontName=bold, fontSize=14, leading=18, spaceAfter=4)
    h2 = ParagraphStyle("h2", parent=body, fontName=bold, fontSize=11, leading=14, spaceBefore=6)

    def esc(s):
        return html.escape(s or "").replace("\n", "<br/>")

    def say(key):
        return texts.word(key, lang).replace("\n", " ")

    who = "   ".join(x for x in (params.get("name", ""), params.get("avs", "")) if x)
    story = [Paragraph(f"{say('annex')}, {texts.month_name(month, lang)}", h1),
             Paragraph(esc(who), small),
             Spacer(1, 4 * mm)]
    for i, a in enumerate(rows, start=1):
        meta = [f"{say('applied_on')}: {a.date.strftime('%d.%m.%Y')}"]
        if a.address:
            meta.append(f"{say('place')}: {a.address}")
        if a.activity:
            activity = say(texts.ACTIVITY_KEYS[a.activity]).replace(" (%)", "") \
                if a.activity in texts.ACTIVITY_KEYS else a.activity
            meta.append(f"{say('workload')}: {activity}" + (f" ({a.rate} %)" if a.rate else ""))
        result = a.result or "en suspens"
        meta.append(f"{say('result')}: "
                    + (say(texts.RESULT_KEYS[result]) if result in texts.RESULT_KEYS else result))
        head = [Paragraph(esc(f"{i}. {a.title} — {a.company}"), h2),
                Paragraph(esc("   ·   ".join(meta)), small)]
        if a.url:
            head.append(Paragraph(f'<link href="{html.escape(a.url)}">{esc(a.url)}</link>', small))
        story.append(KeepTogether(head + [Spacer(1, 2 * mm)]))
        desc = a.description or say("no_text")
        for para in re.split(r"\n\s*\n", desc):
            story.append(Paragraph(esc(para.strip()), body))
            story.append(Spacer(1, 1.5 * mm))
        story.append(HRFlowable(width="100%", color="#BBBBBB", spaceBefore=3 * mm, spaceAfter=2 * mm))

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=16 * mm, bottomMargin=16 * mm,
                            title=f"{say('annex')} {month}")

    def footer(canvas, d):
        canvas.setFont(font, 8)
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"{say('annex')} {month} — {say('page')} {d.page}")

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()


def add_annex(writer, rows: list[Application], month: str, params: dict, lang: str) -> None:
    """Append the pages of :func:`build_annex` to a pypdf writer."""
    from io import BytesIO
    from pypdf import PdfReader
    for page in PdfReader(BytesIO(build_annex(rows, month, params, lang))).pages:
        writer.add_page(page)


def generate_month_pdf(apps: list[Application], params: dict, month: str,
                       out_dir: Path, template: Path, with_annex: bool = True,
                       lang: str = "fr", names: dict | None = None,
                       signed: bool = False) -> list[Path]:
    """Write the filled form(s) 716.007 for a month; returns the files created.

    Parameters
    ----------
    apps : list of Application
        All applications; those of *month* are taken.
    params : dict
        Keys ``name`` and ``avs``.
    month : str
        ``"YYYY-MM"``.
    out_dir : pathlib.Path
        Folder of the PDF files, created if missing.
    template : pathlib.Path
        The empty form.
    with_annex : bool, default True
        Whether to append the job descriptions.
    lang : str, default "fr"
        Language of the form.
    names : dict, optional
        Names of its fields, from :func:`official_form`.
    signed : bool, default False
        Whether to place the stored signature on the form.

    Raises
    ------
    ValueError
        If the month has no application.
    """
    rows = apps_for_month(apps, month)
    if not rows:
        raise ValueError(tr("Aucune postulation pour {month}.").format(month=month))
    out_dir.mkdir(parents=True, exist_ok=True)
    chunks = [rows[i:i + ROWS_PER_FORM] for i in range(0, len(rows), ROWS_PER_FORM)]
    files = []
    for n, chunk in enumerate(chunks, start=1):
        note = texts.word("annex_note", lang) if with_annex else ""
        writer = fill_form(template, form_values(chunk, params, month, note, lang), names)
        if signed:
            page, place = SIGNATURE_PLACE
            signature.stamp(writer.pages[page], place)
        if with_annex:
            add_annex(writer, chunk, month, params, lang)
        suffix = f"_{n}" if len(chunks) > 1 else ""
        out = out_dir / f"ORP_preuves_{month}{suffix}.pdf"
        with open(out, "wb") as f:
            writer.write(f)
        files.append(out)
    return files
