"""
Fillable PDF forms other than the one shipped with the application.

A form is added in three steps: :func:`read_groups` lists its fields,
:func:`suggest` proposes an entry for each, and the user corrects and confirms
the result in the window. The confirmed form is kept in the folder ``forms``
of the user's configuration, as a copy of the PDF and a JSON file.

Fields and entries
------------------
Forms of this kind hold a table with one application per row. Its fields are
grouped by column, so that a table of 14 rows and 10 columns asks for 10
decisions instead of 140. A column is a set of fields that

- have the same kind and the same left and right edges,
- have names that differ only by digits, and
- stand in rows shared with at least one other column.

An *entry* names what goes into a field. ``row:company`` is the employer of
the application of that row; ``3:company`` is the employer of the third
application of the page, whatever the field's place; ``month_year`` and the
other keys of :data:`GLOBALS` do not depend on a row.

The suggestions come from words in the field's name, in its tooltip and in the
text printed near it, in French, German, Italian, English and Spanish. They are
only a starting point: :attr:`Suggestion.sure` is set when the name or tooltip
says it, not when only the text nearby does.

Positions are given as the reader sees the page, in points from its top left
corner, since many forms are portrait pages shown turned by 90°.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import shutil
import unicodedata
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import cells, texts
from .config import config_dir
from .i18n import tr
from .models import Application

#: Entries that hold the same value on the whole form, with their label.
GLOBALS: dict[str, str] = {
    "name": "Nom et prénoms",
    "person_id": "No AVS / numéro personnel",
    "month_year": "Mois et année (décembre 2026)",
    "month": "Mois (12)",
    "year": "Année (2026)",
    "today": "Date du jour",
    "count": "Nombre de postulations",
    "annex": "Mention de l'annexe",
    "signature": "Signature (image)",
}

#: Entries taken from one application, for text fields.
ROW_TEXT: dict[str, str] = {
    "number": "Numéro d'ordre",
    "date": "Date de postulation",
    "day": "Jour de postulation (04)",
    "app_month": "Mois de postulation (12)",
    "company": "Entreprise",
    "address": "Adresse / lieu",
    "company_address": "Entreprise, adresse",
    "company_all": "Entreprise, adresse, contact, téléphone",
    "contact": "Personne de contact",
    "phone": "Téléphone",
    "contact_phone": "Contact, téléphone",
    "title": "Poste",
    "title_rate": "Poste et taux",
    "activity": "Activité (plein temps, temps partiel)",
    "rate": "Taux (%)",
    "mode": "Mode de candidature",
    "result": "Résultat",
    "reason": "Motif",
    "result_reason": "Résultat et motif",
    "ref": "Référence de l'annonce",
    "url": "Lien",
    "notes": "Notes",
}

#: Entries taken from one application, for check boxes: label and test.
ROW_CHECK: dict[str, tuple[str, str, tuple[str, ...]]] = {
    "is_full_time": ("☑ Plein temps", "activity", ("plein temps",)),
    "is_part_time": ("☑ Temps partiel", "activity", ("temps partiel",)),
    "is_written": ("☑ Par lettre / en ligne", "mode", ("électronique", "lettre", "")),
    "is_online": ("☑ En ligne", "mode", ("électronique", "")),
    "is_letter": ("☑ Par lettre", "mode", ("lettre",)),
    "is_visit": ("☑ Visite personnelle", "mode", ("visite",)),
    "is_phone": ("☑ Par téléphone", "mode", ("téléphone",)),
    "is_assigned": ("☑ Assignée par l'ORP", "assigned", ("oui",)),
    "is_not_assigned": ("☑ Non assignée", "assigned", ("non", "")),
    "is_pending": ("☑ En suspens", "result", ("en suspens", "")),
    "is_interview": ("☑ Entretien", "result", ("entretien",)),
    "is_hired": ("☑ Engagement", "result", ("engagement",)),
    "is_rejected": ("☑ Négatif", "result", ("négatif",)),
}

#: Ways of writing a date, with the example shown in the window.
DATE_FORMATS: dict[str, str] = {
    "%d.%m.%Y": "31.12.2026", "%d/%m/%Y": "31/12/2026", "%m/%d/%Y": "12/31/2026",
    "%Y-%m-%d": "2026-12-31", "%d-%m-%Y": "31-12-2026", "%d%m": "3112",
}

#: Words that point to an entry, most specific first. They are looked for in
#: lower-case text without accents.
_WORDS_CHECK: list[tuple[str, str]] = [
    (r"plein.?temps|vollzeit|full.?time|tempo pieno|jornada completa", "is_full_time"),
    (r"partiel|teilzeit|part.?time|parziale|tiempo parcial", "is_part_time"),
    (r"non.?assign|not.?assign", "is_not_assigned"),
    (r"assign|zuweisung|zugewiesen", "is_assigned"),
    (r"suspens|offen|pending|sospeso|pendiente|waiting", "is_pending"),
    (r"entretien|vorstellung|gesprach|interview|colloquio|entrevista", "is_interview"),
    (r"engag|anstellung|hired|employed|assunzion|contratad", "is_hired"),
    (r"negati|absage|reject|refus|rifiut|rechaz", "is_rejected"),
    (r"visite|personnelle|personlich|persona\b|in.?person|visit", "is_visit"),
    (r"tele(ph|f)|\btel\b|phone", "is_phone"),
    (r"lettre|brieflich|schriftlich|letter\b|lettera|carta|\bpost\b|par ecrit|written",
     "is_written"),
    (r"electron|elektron|online|en ligne|e.?mail|internet|\bweb\b", "is_online"),
]
_WORDS_ROW: list[tuple[str, str]] = [
    (r"motif|\bgrund\b|absagegrund|reason|motivo", "reason"),
    (r"(entreprise|firma|company|employer|ditta|empresa).*(adress|anschrift|indirizzo|direcci)"
     r".*(contact|kontakt|person|tel)", "company_all"),
    (r"(entreprise|firma|company|employer|ditta|empresa).*(adress|anschrift|indirizzo|direcci)",
     "company_address"),
    (r"(contact|kontakt|ansprech).*(tel|phone)", "contact_phone"),
    (r"contact|kontakt|ansprech|contatto", "contact"),
    (r"tele(ph|f)|\btel\b|phone", "phone"),
    (r"adress|anschrift|indirizzo|direcci|\bort\b|\blieu\b|location|\bcity\b|ville|luogo",
     "address"),
    (r"entreprise|firma|company|employ[ee]|arbeitgeber|ditta|azienda|datore|empresa|societe",
     "company"),
    (r"reference|\bref\b|referenz|job.?id", "ref"),
    (r"poste|stelle|position|funktion|function|posto|puesto|beruf|occupation|job|emploi|metier",
     "title"),
    (r"resultat|ergebnis|result|outcome|esito|risultato|status|statut|reponse|antwort", "result"),
    (r"\btaux\b|pensum|percent|prozent|\brate\b|%", "rate"),
    (r"activite|activity|beschaftigung|hours|stunden", "activity"),
    (r"\bmode\b|method|moyen|\bcanal\b|channel|bewerbungsart|how (did|you)|type of contact|"
     r"offre de service", "mode"),
    (r"\burl\b|\blink\b|\blien\b|website|webseite", "url"),
    (r"jour.{0,3}mois|tag.{0,3}monat|day.{0,3}month", "date"),
    (r"\bdate\b|datum|\bdata\b|fecha", "date"),
    (r"\bjour\b|\btag\b|\bday\b|giorno", "day"),
    (r"remarque|bemerkung|\bnotes?\b|remark|comment|osservazion", "notes"),
    (r"^\s*(no|nr|n|num|numero|number)\W*$", "number"),
]
_WORDS_GLOBAL: list[tuple[str, str]] = [
    (r"signature|unterschrift|\bfirma\b.*(assicurat|person)|signed", "signature"),
    (r"\bavs\b|\bahv\b|\bavs\b|social.?(security|insurance)|\bssn\b|\bnino\b|insur.*number|"
     r"personal.?(number|id)|versicherten|personnummer|claimant.?id", "person_id"),
    (r"(mois|monat|mese|month).*(annee|jahr|anno|year)", "month_year"),
    (r"\bmois\b|\bmonat\b|\bmese\b|\bmonth\b|\bmes\b|period", "month_year"),
    (r"annee|\bjahr\b|\banno\b|\byear\b", "year"),
    (r"justificatif|beilage|allegat|annex|attachment|enclosure", "annex"),
    (r"(nombre|anzahl|number|total).*(postul|bewerb|application|recherch|candidat)", "count"),
    (r"\bnom\b|\bname\b|\bprenom|vorname|cognome|nombre\b|surname|applicant|claimant", "name"),
    (r"\bdate\b|datum|\bdata\b|fecha", "today"),
]


# ── Reading a form ────────────────────────────────────────────────────

@dataclass
class Field:
    """One fillable field of a PDF.

    Attributes
    ----------
    name : str
        Full name, with those of its parents, e.g. ``"page1.table.row2"``.
    kind : str
        ``"text"``, ``"check"``, ``"choice"``, ``"signature"`` or ``"radio"``.
    page : int
        Page, 0-indexed.
    box : tuple of float
        Left, top, right and bottom as the reader sees the page, in points.
    tooltip : str
        Description meant for screen readers, often the best label.
    on : str
        Name of the ticked state of a check box, e.g. ``"/Yes"``.
    near : str
        Text printed to the left of the field or above it.
    """

    name: str
    kind: str
    page: int
    box: tuple[float, float, float, float]
    tooltip: str = ""
    on: str = ""
    near: str = ""


@dataclass
class Group:
    """Fields that get the same entry: a column of the table, or one field.

    ``rows`` holds the row of each field, 0-indexed over the whole form. It is
    empty for a field outside of the table.
    """

    fields: list[Field]
    rows: list[int] = field(default_factory=list)

    @property
    def kind(self) -> str:
        """Kind of the fields."""
        return self.fields[0].kind

    @property
    def label(self) -> str:
        """Name shown to the user."""
        first = self.fields[0]
        name = first.tooltip or first.name.rsplit(".", 1)[-1]
        return re.sub(r"[\s_.\-]*\d+\s*$", "", name).strip() or name if self.rows else name


@dataclass
class Suggestion:
    """Proposed entry; "" when nothing fits. ``sure`` tells how it was found."""

    entry: str = ""
    sure: bool = False


def _qualified(annot) -> str:
    """Full name of a field: those of its parents and its own, with dots."""
    parts, node = [], annot
    while node is not None:
        if node.get("/T") is not None:
            parts.append(str(node["/T"]))
        node = node["/Parent"].get_object() if node.get("/Parent") is not None else None
    return ".".join(reversed(parts))


def _inherited(annot, key: str):
    """Value of an attribute that a field may take from its parent."""
    node = annot
    while node is not None:
        if node.get(key) is not None:
            return node[key]
        node = node["/Parent"].get_object() if node.get("/Parent") is not None else None
    return None


def _as_seen(page, x0: float, y0: float, x1: float, y1: float) -> tuple[float, ...]:
    """Convert a rectangle of the file to left, top, right, bottom as seen."""
    media = page.mediabox
    w, h = float(media.width), float(media.height)
    x0, x1 = sorted((x0 - float(media.left), x1 - float(media.left)))
    y0, y1 = sorted((y0 - float(media.bottom), y1 - float(media.bottom)))
    return {
        0: (x0, h - y1, x1, h - y0),
        90: (y0, x0, y1, x1),
        180: (w - x1, y0, w - x0, y1),
        270: (h - y1, w - x1, h - y0, w - x0),
    }[(page.get("/Rotate") or 0) % 360]


def _words(page) -> list[tuple[float, float, str]]:
    """Pieces of printed text with the position (left, base line) of each."""
    found = []

    def visit(text, _cm, tm, _font, _size):
        # Lines and boxes drawn with characters say nothing about a field.
        if text and re.search(r"[^\W_]", text):
            left, top, _, _ = _as_seen(page, tm[4], tm[5], tm[4], tm[5])
            found.append((left, top, " ".join(text.split())))

    try:
        page.extract_text(visitor_text=visit)
    except Exception:  # noqa: BLE001 - a damaged font must not prevent adding the form
        return []
    return found


def _near(box, words) -> str:
    """The text left of a field, else the closest one above it."""
    left, top, right, bottom = box
    beside = [w for w in words if w[0] < left + 2 and top - 4 <= w[1] <= bottom + 6]
    if beside:
        text = max(beside)
        if left - text[0] < 260:
            return text[2]
    above = [w for w in words if left - 12 <= w[0] <= right and w[1] <= top + 2]
    if above:
        lowest = max(w[1] for w in above)
        if top - lowest < 120:
            # A heading may take several lines.
            lines = sorted((w for w in above if lowest - w[1] < 40), key=lambda w: (w[1], w[0]))
            return " ".join(w[2] for w in lines)
    return ""


def read_fields(path: Path) -> list[Field]:
    """List the fields of a form in reading order.

    Parameters
    ----------
    path : pathlib.Path
        A PDF file.

    Raises
    ------
    ValueError
        If the file is not a readable PDF, is protected, or has no fields.
    """
    from pypdf import PdfReader
    from pypdf.errors import PyPdfError
    try:
        reader = PdfReader(str(path))
        if reader.is_encrypted and not reader.decrypt(""):
            raise ValueError(tr("Ce PDF est protégé par un mot de passe."))
        pages = list(reader.pages)
    except (PyPdfError, OSError) as exc:
        raise ValueError(tr("PDF illisible: {error}").format(error=exc)) from exc
    fields = []
    for number, page in enumerate(pages):
        words = None
        for ref in page.get("/Annots") or []:
            annot = ref.get_object()
            if annot.get("/Subtype") != "/Widget" or not _qualified(annot):
                continue
            ftype, flags = _inherited(annot, "/FT"), int(_inherited(annot, "/Ff") or 0)
            kind = {"/Tx": "text", "/Ch": "choice", "/Sig": "signature"}.get(ftype)
            on = ""
            if ftype == "/Btn":
                if flags & 1 << 16:  # a push button holds no value
                    continue
                kind = "radio" if flags & 1 << 15 else "check"
                states = (annot.get("/AP") or {}).get("/N") or {}
                on = next((s for s in states if s != "/Off"), "/Yes")
            if kind is None:
                continue
            box = _as_seen(page, *(float(v) for v in annot["/Rect"]))
            if words is None:
                words = _words(page)
            fields.append(Field(_qualified(annot), kind, number, box,
                                str(_inherited(annot, "/TU") or ""), on, _near(box, words)))
    if not fields:
        raise ValueError(tr("Ce PDF n'a pas de champs à remplir. Utilisez la liste simple."))
    return sorted(fields, key=lambda f: (f.page, round(f.box[1] / 6), f.box[0]))


def _columns(fields: list[Field]) -> list[list[Field]]:
    """Sets of at least three fields that could be a column of the table."""
    sets: dict[tuple, list[Field]] = defaultdict(list)
    for f in fields:
        pattern = re.sub(r"\d+", "#", f.name)
        # 4 points: forms are drawn by hand and their columns are not exact.
        for key in sets:
            if key[:2] == (f.kind, pattern) and abs(key[2] - f.box[0]) < 4 \
                    and abs(key[3] - f.box[2]) < 4:
                sets[key].append(f)
                break
        else:
            sets[(f.kind, pattern, f.box[0], f.box[2])].append(f)
    return [s for s in sets.values() if len(s) >= 3]


def read_groups(path: Path) -> list[Group]:
    """The fields of a form, grouped by column of its table.

    Raises
    ------
    ValueError
        As :func:`read_fields`.
    """
    fields = read_fields(path)
    columns = _columns(fields)
    middle = {f.name: (f.page, (f.box[1] + f.box[3]) / 2) for f in fields}
    # A row is a height at which at least two columns have a field.
    heights: list[list] = []  # [page, height, columns seen there]
    for i, col in enumerate(columns):
        for f in col:
            page, y = middle[f.name]
            for row in heights:
                if row[0] == page and abs(row[1] - y) < 6:
                    row[2].add(i)
                    break
            else:
                heights.append([page, y, {i}])
    table = sorted((r for r in heights if len(r[2]) >= 2), key=lambda r: (r[0], r[1]))

    def row_of(f: Field) -> int | None:
        page, y = middle[f.name]
        return next((n for n, r in enumerate(table) if r[0] == page and abs(r[1] - y) < 6), None)

    groups, used = [], set()
    for col in columns:
        inside = [(row_of(f), f) for f in col]
        inside = [(n, f) for n, f in inside if n is not None]
        if len(inside) >= 3:
            inside.sort(key=lambda p: p[0])
            groups.append(Group([f for _, f in inside], [n for n, _ in inside]))
            used.update(f.name for _, f in inside)
    groups = _join_pages(groups)
    # Fields of the table left alone, such as one with a mistake in its name,
    # still belong to the column they stand in.
    for f in fields:
        if f.name in used:
            continue
        n = row_of(f)
        home = next((g for g in groups if n is not None and n not in g.rows and g.kind == f.kind
                     and abs(g.fields[0].box[0] - f.box[0]) < 4), None)
        if home:
            home.fields.append(f)
            home.rows.append(n)
        else:
            groups.append(Group([f]))
    # In lines of about 10 points, so that a slightly raised field keeps its place.
    return sorted(groups, key=lambda g: (g.fields[0].page, round(g.fields[0].box[1] / 10),
                                         g.fields[0].box[0]))


def _join_pages(groups: list[Group]) -> list[Group]:
    """Join the parts of one column that stand on different pages."""
    joined: list[Group] = []
    for g in groups:
        pattern = re.sub(r"\d+", "#", g.fields[0].name)
        for other in joined:
            if other.kind == g.kind and re.sub(r"\d+", "#", other.fields[0].name) == pattern \
                    and abs(other.fields[0].box[0] - g.fields[0].box[0]) < 4:
                other.fields += g.fields
                other.rows += g.rows
                break
        else:
            joined.append(g)
    return joined


# ── Suggesting entries ────────────────────────────────────────────────

def _plain(text: str) -> str:
    """Lower case, without accents, with separators as spaces."""
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[_\-\[\]()]+", " ", text)


def suggest(group: Group) -> Suggestion:
    """Propose the entry of a group from the words around it.

    Parameters
    ----------
    group : Group
        From :func:`read_groups`.

    Returns
    -------
    Suggestion
        Entry as in the mapping, e.g. ``"row:company"`` or ``"today"``.
    """
    if group.kind == "signature":
        return Suggestion("signature", True)
    if group.kind == "radio":
        return Suggestion()
    first = group.fields[0]
    if group.rows:
        lists = [_WORDS_CHECK] if group.kind == "check" else [_WORDS_ROW]
    else:
        lists = [] if group.kind == "check" else [_WORDS_GLOBAL]
    # The part of the name after the last dot is the most telling one.
    for text, sure in ((first.tooltip, True), (first.name.rsplit(".", 1)[-1], True),
                       (first.near, False)):
        # "companyName" and "company_1" both give the word "company".
        text = _plain(re.sub(r"(?<=[a-z])(?=[A-Z])", " ", text))
        text = re.sub(r"\d+", " ", text)
        for words in lists:
            for pattern, entry in words:
                if re.search(pattern, text):
                    return Suggestion(f"row:{entry}" if group.rows else entry, sure)
    return Suggestion()


def choices(group: Group) -> dict[str, str]:
    """The entries offered for a group: entry → label.

    A field outside of the table may also show an application by its number,
    for forms whose table was not recognised.
    """
    if group.kind == "signature":
        return {"": tr("— laisser vide —"), "signature": tr(GLOBALS["signature"])}
    if group.kind == "radio":
        return {"": tr("— laisser vide (boutons à choix unique non pris en charge) —")}
    row = {k: tr(v[0]) for k, v in ROW_CHECK.items()} if group.kind == "check" else \
        {k: tr(v) for k, v in ROW_TEXT.items()}
    out = {"": tr("— laisser vide —")}
    if group.rows:
        out.update({f"row:{k}": v for k, v in row.items()})
        if group.kind != "check":
            out.update({k: tr(v) for k, v in GLOBALS.items() if k != "signature"})
        return out
    if group.kind != "check":
        out.update({k: tr(v) for k, v in GLOBALS.items()})
    for n in range(1, 13):
        out.update({f"{n}:{k}": tr("Postulation {n} · {entry}").format(
            n=n, entry=v) for k, v in row.items()})
    return out


# ── Forms kept by the user ────────────────────────────────────────────

@dataclass
class CustomForm:
    """A form with its confirmed entries.

    Attributes
    ----------
    title : str
        Name shown in the list of documents.
    file : str
        Name of the PDF inside :func:`forms_dir`.
    entries : dict of str to str
        Field name → entry. Rows are numbered from 1: ``"3:company"``.
    on : dict of str to str
        Field name → name of the ticked state, for check boxes.
    lang : str
        Language of the words written into the form.
    date_format : str
        Key of :data:`DATE_FORMATS`.
    """

    title: str
    file: str
    entries: dict[str, str]
    on: dict[str, str] = field(default_factory=dict)
    lang: str = "fr"
    date_format: str = "%d.%m.%Y"

    @property
    def path(self) -> Path:
        """The empty PDF."""
        return forms_dir() / self.file

    @property
    def rows(self) -> int:
        """Applications one copy of the form can hold; 0 without a table."""
        numbers = [int(e.split(":")[0]) for e in self.entries.values() if ":" in e]
        return max(numbers, default=0)


def forms_dir() -> Path:
    """Folder of the user's forms."""
    return config_dir() / "forms"


def confirm(source: Path, title: str, groups: list[Group], entries: list[str],
            lang: str = "fr", date_format: str = "%d.%m.%Y") -> CustomForm:
    """Keep a form with the entries the user has confirmed.

    Parameters
    ----------
    source : pathlib.Path
        The empty PDF; it is copied.
    title : str
        Name of the form. A form of the same name is replaced.
    groups : list of Group
        From :func:`read_groups`.
    entries : list of str
        One entry per group, "" for a field left empty.
    lang, date_format : str
        See :class:`CustomForm`.

    Raises
    ------
    ValueError
        If the title is empty or no field was given an entry.
    """
    title = title.strip()
    if not title:
        raise ValueError(tr("Donnez un nom au formulaire."))
    form = build(source.name, title, groups, entries, lang, date_format)
    slug = re.sub(r"[^a-z0-9]+", "-", _plain(title)).strip("-") or "formulaire"
    form.file = f"{slug}.pdf"
    forms_dir().mkdir(parents=True, exist_ok=True)
    if source.resolve() != form.path.resolve():
        shutil.copyfile(source, form.path)
    (forms_dir() / f"{slug}.json").write_text(
        json.dumps(asdict(form), ensure_ascii=False, indent=1), encoding="utf-8")
    return form


def build(file: str, title: str, groups: list[Group], entries: list[str],
          lang: str = "fr", date_format: str = "%d.%m.%Y") -> CustomForm:
    """Make a form without keeping it, for the preview; see :func:`confirm`."""
    mapping, on = {}, {}
    for group, entry in zip(groups, entries):
        if not entry:
            continue
        for i, f in enumerate(group.fields):
            mapping[f.name] = entry.replace("row:", f"{group.rows[i] + 1}:") if group.rows else entry
            if f.on:
                on[f.name] = f.on
    if not mapping:
        raise ValueError(tr("Aucun champ n'a reçu d'entrée."))
    return CustomForm(title, file, mapping, on, lang, date_format)


def entries_of(form: CustomForm, groups: list[Group]) -> list[str]:
    """The entry of each group in a kept form, to change it later."""
    out = []
    for g in groups:
        entry = form.entries.get(g.fields[0].name, "")
        out.append(re.sub(r"^\d+:", "row:", entry) if g.rows else entry)
    return out


def saved_forms() -> list[CustomForm]:
    """The user's forms, by title. Unreadable ones are skipped."""
    forms = []
    for f in forms_dir().glob("*.json"):
        try:
            form = CustomForm(**json.loads(f.read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError):
            continue
        if form.path.exists():
            forms.append(form)
    return sorted(forms, key=lambda f: f.title.lower())


def delete(form: CustomForm) -> None:
    """Remove a kept form; the PDF chosen by the user is not touched."""
    form.path.unlink(missing_ok=True)
    form.path.with_suffix(".json").unlink(missing_ok=True)


# ── Filling ───────────────────────────────────────────────────────────

def _row_value(key: str, a: Application, number: int, form: CustomForm) -> str | bool:
    """What an application gives for one entry."""
    if key in ROW_CHECK:
        _, attribute, wanted = ROW_CHECK[key]
        return (getattr(a, attribute) or "") in wanted

    def join(*parts):
        return ", ".join(p for p in parts if p)

    def translated(value, keys):
        return texts.word(keys[value], form.lang).replace("\n", " ") if value in keys else value

    result = translated(a.result or "en suspens", texts.RESULT_KEYS)
    contact = join(a.contact, a.phone)
    values = {
        "number": str(number),
        "date": a.date.strftime(form.date_format) if a.date else "",
        "day": a.date.strftime("%d") if a.date else "",
        "app_month": a.date.strftime("%m") if a.date else "",
        "company_address": join(a.company, a.address),
        "company_all": join(a.company, a.address) + (f"\n{contact}" if contact else ""),
        "contact_phone": contact,
        "title_rate": a.title + (f" ({a.rate} %)" if a.rate and a.rate not in a.title else ""),
        "activity": translated(a.activity, texts.ACTIVITY_KEYS).replace(" (%)", ""),
        "mode": translated(a.mode or "électronique", texts.MODE_KEYS),
        "result": result,
        "result_reason": join(result, a.reason),
    }
    return values[key] if key in values else getattr(a, key)


def values(form: CustomForm, rows: list[Application], person: dict, month: str,
           annex: bool = False) -> dict[str, str | bool]:
    """The value of each field for one copy of the form.

    Parameters
    ----------
    form : CustomForm
        The form.
    rows : list of Application
        At most :attr:`CustomForm.rows` applications.
    person : dict
        Keys ``name`` and ``avs``.
    month : str
        ``"YYYY-MM"``.
    annex : bool, default False
        Whether the job descriptions follow the form.

    Returns
    -------
    dict of str to str or bool
        Booleans for check boxes. The signature is not among them.
    """
    year, number = month.split("-")
    common = {
        "name": person.get("name", ""), "person_id": person.get("avs", ""),
        "month_year": texts.month_name(month, form.lang), "month": number, "year": year,
        "today": dt.date.today().strftime(form.date_format), "count": str(len(rows)),
        "annex": texts.word("annex_note", form.lang) if annex else "",
    }
    out: dict[str, str | bool] = {}
    for name, entry in form.entries.items():
        if entry in common:
            out[name] = common[entry]
        elif ":" in entry:
            n, key = entry.split(":", 1)
            i = int(n) - 1
            if i < len(rows):
                out[name] = _row_value(key, rows[i], i + 1, form)
    return out


#: Average width of a letter of Helvetica, as a share of the font size.
LETTER_WIDTH = 0.52

#: Smallest font size used to make a long text fit, in points.
SMALLEST = 5.0


def _shrink(annot, text: str) -> None:
    """Reduce the font of a one-line field whose text would be cut off."""
    from pypdf.generic import NameObject, TextStringObject
    look = str(_inherited(annot, "/DA") or "")
    size = re.search(r"([\d.]+)\s+Tf", look)
    if int(_inherited(annot, "/Ff") or 0) & 1 << 12 or not size or not text:
        return  # several lines, or no size to change
    x0, y0, x1, y1 = (float(v) for v in annot["/Rect"])
    # On a turned page the line runs along the longer side, as fields do.
    room, points = max(abs(x1 - x0), abs(y1 - y0)) - 4, float(size.group(1))
    needed = len(text) * points * LETTER_WIDTH
    if points and needed > room:  # a size of 0 already means "fit"
        smaller = max(SMALLEST, points * room / needed)
        annot[NameObject("/DA")] = TextStringObject(
            look[:size.start(1)] + f"{smaller:.1f}" + look[size.end(1):])


def _show_as_asked(writer, annot, value: str) -> None:
    """Draw a text with the font size and the cells that the form asks for."""
    flags, limit = int(_inherited(annot, "/Ff") or 0), int(_inherited(annot, "/MaxLen") or 0)
    wrap = bool(flags & 1 << 12)
    size = re.search(r"([\d.]+)\s+Tf", str(_inherited(annot, "/DA") or ""))
    # A size of 0 means "as large as fits".
    points = float(size.group(1)) if size else 0
    show(writer, annot, value[:limit] if limit else value, points or (9 if wrap else 12),
         limit if flags & 1 << 24 else 0, wrap)


def fill(path: Path, filled: dict[str, str | bool], on: dict[str, str],
         editable: bool = True):
    """Write values into the fields of a PDF.

    Parameters
    ----------
    path : pathlib.Path
        The empty form.
    filled : dict of str to str or bool
        Full field name → text, or whether a box is ticked.
    on : dict of str to str
        Name of the ticked state of each check box.
    editable : bool, default True
        Whether to keep the fields; see :func:`flatten`.

    Returns
    -------
    pypdf.PdfWriter
    """
    from pypdf import PdfWriter
    from pypdf.generic import BooleanObject, NameObject
    writer = PdfWriter(clone_from=str(path))
    for page in writer.pages:
        here = {}
        for ref in page.get("/Annots") or []:
            annot = ref.get_object()
            if annot.get("/Subtype") != "/Widget":
                continue
            name = _qualified(annot)
            if name not in filled:
                continue
            value = filled[name]
            if isinstance(value, bool):
                here[name] = on.get(name, "/Yes") if value else "/Off"
            else:
                limit = _inherited(annot, "/MaxLen")
                here[name] = value[:int(limit)] if limit else value
                _shrink(annot, here[name])
        if here:
            writer.update_page_form_field_values(page, here, auto_regenerate=False)
    if not editable:
        for page in writer.pages:
            for ref in page.get("/Annots") or []:
                annot = ref.get_object()
                value = filled.get(_qualified(annot)) if annot.get("/Subtype") == "/Widget" else None
                if isinstance(value, str) and value:
                    _show_as_asked(writer, annot, value)
        flatten(writer)
        return writer
    root = writer._root_object
    if "/AcroForm" in root:
        acro = root["/AcroForm"].get_object()
        # An XFA copy of the form would hide the values from Adobe Reader.
        acro.pop("/XFA", None)
        # Let PDF viewers redraw the text with proper wrapping and rotation.
        acro[NameObject("/NeedAppearances")] = BooleanObject(True)
    return writer


def show(writer, annot, value: str, size: float, comb: int = 0, wrap: bool = False,
         cover: bool = False) -> None:
    """Draw the value of a text field, instead of leaving it to pypdf or the PDF reader.

    Parameters
    ----------
    writer : pypdf.PdfWriter
        The form.
    annot : pypdf.generic.DictionaryObject
        The field on the page; changed in place.
    value : str
        Its text.
    size : float
        Font size wanted, in points.
    comb : int, default 0
        Number of cells for one character each, 0 for a plain text.
    wrap : bool, default False
        Whether the text may take several lines.
    cover : bool, default False
        Whether to hide what the form has printed there, such as cells for single digits.
    """
    from io import BytesIO
    from pypdf import PdfReader
    from pypdf.generic import (ArrayObject, DictionaryObject, FloatObject, NameObject,
                               StreamObject)
    from reportlab.pdfgen.canvas import Canvas

    x0, y0, x1, y1 = (float(v) for v in annot["/Rect"])
    turn = int((annot.get("/MK") or {}).get("/R", 0)) % 360
    width, height = abs(x1 - x0), abs(y1 - y0)
    if turn in (90, 270):  # the text runs along the page as the reader sees it
        width, height = height, width
    buffer = BytesIO()
    canvas = Canvas(buffer, pagesize=(width, height))
    if cover:
        canvas.setFillGray(1)
        # 1.5 points: the frame printed around the field stays.
        canvas.rect(1.5, 1.5, width - 3, height - 3, stroke=0, fill=1)
        canvas.setFillGray(0)
    if comb:
        cells.digits(canvas, (0, 0, width, height), value, comb, size)
    else:
        cells.text(canvas, (0, 0, width, height), value, size, wrap)
    canvas.save()
    drawn = PdfReader(buffer).pages[0]

    look = StreamObject()
    look.set_data(drawn.get_contents().get_data())
    matrix = {0: (1, 0, 0, 1, 0, 0), 90: (0, 1, -1, 0, height, 0),
              180: (-1, 0, 0, -1, width, height), 270: (0, -1, 1, 0, 0, width)}[turn]
    look.update({
        NameObject("/Type"): NameObject("/XObject"), NameObject("/Subtype"): NameObject("/Form"),
        NameObject("/BBox"): ArrayObject(FloatObject(v) for v in (0, 0, width, height)),
        NameObject("/Matrix"): ArrayObject(FloatObject(v) for v in matrix),
        NameObject("/Resources"): drawn["/Resources"].clone(writer)})
    annot[NameObject("/AP")] = DictionaryObject(
        {NameObject("/N"): writer._add_object(look)})


def flatten(writer, names: set[str] | None = None) -> None:
    """Print the values of fields on the pages, and remove these fields.

    Some PDF readers, Firefox among them, draw the content of a field in their own way, even
    when the PDF says how it looks. What is printed on the page is the same everywhere, but can
    no longer be changed.

    Parameters
    ----------
    writer : pypdf.PdfWriter
        The filled form; changed in place. Fields without a value leave no trace.
    names : set of str, optional
        Full names of the fields. All fields when None.
    """
    from pypdf.generic import (ArrayObject, DictionaryObject, NameObject, StreamObject,
                               TextStringObject)
    for page in writer.pages:
        kept, looks, commands = ArrayObject(), DictionaryObject(), []
        for ref in page.get("/Annots") or []:
            annot = ref.get_object()
            if annot.get("/Subtype") != "/Widget" or (
                    names is not None and _qualified(annot) not in names):
                kept.append(ref)
                continue
            look = ((annot.get("/AP") or {}).get("/N") or DictionaryObject()).get_object()
            if not isinstance(look, StreamObject):  # one look for each state of a check box
                state = annot.get("/AS", "/Off")
                look = look[state].get_object() if state != "/Off" and state in look else None
            elif _inherited(annot, "/V") in (None, TextStringObject("")):
                look = None
            if look is None or int(annot.get("/F", 0)) & 2:  # 2: hidden
                continue
            name = f"/JobMarmot{len(looks)}"
            looks[NameObject(name)] = look.indirect_reference or writer._add_object(look)
            place = " ".join(f"{v:.4f}" for v in _placement(annot, look))
            commands.append(f"q {place} cm {name} Do Q")
        if "/Annots" in page:
            page[NameObject("/Annots")] = kept
        if not commands:
            continue
        # Copies: the pages may share these dictionaries.
        resources = DictionaryObject((_inherited(page, "/Resources") or {}).get_object())
        pictures = DictionaryObject(resources.get("/XObject", DictionaryObject()).get_object())
        pictures.update(looks)
        resources[NameObject("/XObject")] = pictures
        page[NameObject("/Resources")] = resources
        printed, contents = StreamObject(), page.get_contents()
        # q and Q keep the settings of the page away from the values.
        # "is None": contents without entries of a dictionary count as false.
        before = b"" if contents is None else contents.get_data()
        printed.set_data(b"q\n" + before + b"\nQ\n" + "\n".join(commands).encode())
        page[NameObject("/Contents")] = writer._add_object(printed)
    if names is None:
        writer._root_object.pop("/AcroForm", None)
    elif "/AcroForm" in writer._root_object:
        form = writer._root_object["/AcroForm"].get_object()
        form[NameObject("/Fields")] = ArrayObject(
            ref for ref in form.get("/Fields", ArrayObject()).get_object()
            if _qualified(ref.get_object()) not in names)


def _placement(annot, look) -> tuple[float, ...]:
    """Matrix that brings the look of a field into its rectangle (PDF 32000-1, 12.5.5)."""
    a, b, c, d, e, f = (float(v) for v in look.get("/Matrix", (1, 0, 0, 1, 0, 0)))
    left, bottom, right, top = (float(v) for v in look["/BBox"])
    corners = [(a * x + c * y + e, b * x + d * y + f)
               for x in (left, right) for y in (bottom, top)]
    x0, x1 = min(x for x, _ in corners), max(x for x, _ in corners)
    y0, y1 = min(y for _, y in corners), max(y for _, y in corners)
    r = [float(v) for v in annot["/Rect"]]
    rx0, rx1, ry0, ry1 = min(r[0], r[2]), max(r[0], r[2]), min(r[1], r[3]), max(r[1], r[3])
    # A look without a surface shows nothing, whatever its size.
    sx, sy = (rx1 - rx0) / (x1 - x0 or 1), (ry1 - ry0) / (y1 - y0 or 1)
    return sx, 0, 0, sy, rx0 - x0 * sx, ry0 - y0 * sy


def hide(writer, names: set[str]) -> None:
    """Hide fields, whose background would cover the signature drawn there."""
    from pypdf.generic import NameObject, NumberObject
    for page in writer.pages:
        for ref in page.get("/Annots") or []:
            annot = ref.get_object()
            if annot.get("/Subtype") == "/Widget" and _qualified(annot) in names:
                annot[NameObject("/F")] = NumberObject(2)


def signature_boxes(form: CustomForm) -> list[tuple[int, tuple[float, float, float, float]]]:
    """Page and place of each field meant for the signature."""
    wanted = {n for n, e in form.entries.items() if e == "signature"}
    if not wanted:
        return []
    return [(f.page, f.box) for f in read_fields(form.path) if f.name in wanted]
