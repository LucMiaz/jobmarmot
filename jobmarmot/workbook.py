"""
The Excel workbook that holds the applications.

The workbook is where the user checks and completes the data, and what the
form is filled from. Columns are found by their header, so they may be moved
and the user may add others. No function here overwrites a cell the user has
filled, except :func:`save_edits`, which writes what the user typed in the window;
:mod:`jobmarmot.sync` handles changes coming from the extension.
"""

from __future__ import annotations

import datetime as dt
import os
from pathlib import Path

from . import addresses, letters
from .i18n import tr
from .models import (ACTIVITIES, APP_DATES, COLUMNS, EXAMPLE_SOURCE, HEADER_TO_KEY,
                     KEY_TO_HEADER, MODES, RESULTS, SHEET_APPS, SHEET_PARAMS, YESNO,
                     Application, canonical_uid, guess_activity, normalise_result, parse_date,
                     status_of)


def save_workbook(wb, path: Path) -> None:
    """Save *wb* without ever leaving a damaged file behind.

    The workbook is written next to its final place and then swapped in, so a
    full disk or a crash keeps the previous version.

    Parameters
    ----------
    wb : openpyxl.Workbook
        The workbook.
    path : pathlib.Path
        Destination.

    Raises
    ------
    PermissionError
        If the file is open in Excel (Windows locks it).
    """
    path = Path(path)
    tmp = path.with_name(f"~{path.stem}.tmp.xlsx")
    try:
        wb.save(tmp)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def create_workbook(path: Path, with_example: bool = True) -> None:
    """Create an empty tracking workbook with drop-downs and a legend."""
    from openpyxl import Workbook
    from openpyxl.comments import Comment
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.worksheet.datavalidation import DataValidation

    wb = Workbook()
    ws = wb.active
    ws.title = SHEET_APPS
    head_fill = PatternFill("solid", fgColor="1F4E78")
    thin = Side(style="thin", color="BFBFBF")
    for c, (h, k, w) in enumerate(COLUMNS, start=1):
        cell = ws.cell(row=1, column=c, value=h)
        cell.font = Font(name="Arial", bold=True, color="FFFFFF", size=10)
        cell.fill = head_fill
        cell.alignment = Alignment(vertical="center", wrap_text=True)
        cell.border = Border(bottom=thin)
        ws.column_dimensions[cell.column_letter].width = w
    ws.row_dimensions[1].height = 30
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = f"A1:{ws.cell(row=1, column=len(COLUMNS)).column_letter}1"

    def col(key):
        return ws.cell(row=1, column=[k for _, k, _ in COLUMNS].index(key) + 1).column_letter

    for key, values in (("activity", ACTIVITIES), ("assigned", YESNO),
                        ("mode", MODES), ("result", RESULTS)):
        dv = DataValidation(type="list", formula1='"' + ",".join(values) + '"', allow_blank=True)
        dv.add(f"{col(key)}2:{col(key)}2000")
        ws.add_data_validation(dv)
    dv = DataValidation(type="date", operator="greaterThan", formula1="36526", allow_blank=True)
    dv.error = "Entrez une date (jj.mm.aaaa)"
    dv.add(f"{col('date')}2:{col('date')}2000")
    ws.add_data_validation(dv)

    comments = {
        "date": "Date de la postulation (offre de service).",
        "address": "Lieu / adresse de l'entreprise (repris dans la colonne « Entreprise, adresse » du formulaire).",
        "street": "Rue, sans le numéro. Ces colonnes sont celles que demande le Job-Room; elles suivent "
                  "la colonne « Adresse / lieu », et inversement.",
        "po_box": "Numéro de la case postale, s'il y en a une.",
        "country": "Code du pays: CH, DE, FR…",
        "post_url": "Adresse de l'annonce chez l'employeur, si « Lien » est celle d'un site d'emploi. "
                    "C'est elle qui est donnée au Job-Room.",
        "activity": "plein temps ou temps partiel",
        "rate": "Taux d'activité en %, p. ex. 80 ou 50-80",
        "assigned": "oui si le poste vous a été assigné par l'ORP",
        "mode": "électronique (= « par lettre / électronique »), lettre, visite, téléphone",
        "result": "en suspens, entretien, engagement, négatif",
        "reason": "Motif (surtout en cas de réponse négative)",
        "description": "Texte complet de l'annonce; imprimé dans l'annexe du PDF.",
        "source": "Extension Firefox, CSV, lettre, manuel… Les lignes « EXEMPLE » sont ignorées.",
        "uid": "Identifiant utilisé pour éviter les doublons lors des imports. Ne pas modifier.",
        "ref": "Référence de l'annonce (p. ex. JRQ$540-12345 pour la Confédération), "
               "lue dans la lettre de motivation ou l'annonce.",
        "interview_date": "Date de l'entretien, saisie dans l'extension ou ici.",
        "rejected_date": "Date de la réponse négative.",
        "hired_date": "Date de l'engagement.",
        "at_status": "Dernier statut reçu de l'extension ou du CSV.",
        "letter": "Fichier de la lettre de motivation dans le dossier Postulations.",
    }
    for key, text in comments.items():
        ws[f"{col(key)}1"].comment = Comment(text, "JobMarmot")

    if with_example:
        ex = Application(
            date=dt.date(2026, 11, 2), company="Exemple SA", address="Rue du Marché 1, 1700 Fribourg",
            contact="Mme Dupont", phone="026 000 00 00", title="Graphiste (exemple)",
            activity="temps partiel", rate="80", assigned="non", mode="électronique",
            result="en suspens", url="https://www.linkedin.com/jobs/view/0000000000/",
            description="Ligne d'exemple: montre le format attendu. Elle est ignorée par l'application; vous pouvez la supprimer.",
            source=EXAMPLE_SOURCE, uid="exemple", added=dt.date(2026, 11, 2))
        _write_row(ws, 2, ex, {k: i + 1 for i, (_, k, _) in enumerate(COLUMNS)})
        for c in range(1, len(COLUMNS) + 1):
            ws.cell(row=2, column=c).font = Font(name="Arial", size=10, italic=True, color="808080")

    p = wb.create_sheet(SHEET_PARAMS)
    p.column_dimensions["A"].width = 26
    p.column_dimensions["B"].width = 70
    p["A1"] = "Paramètres pour le formulaire ORP"
    p["A1"].font = Font(name="Arial", bold=True, size=12)
    p["A3"], p["A4"] = "Nom et prénoms", "No AVS"
    for r in (3, 4):
        p[f"A{r}"].font = Font(name="Arial", bold=True, size=10)
        p[f"B{r}"].fill = PatternFill("solid", fgColor="FFF2CC")
        p[f"B{r}"].font = Font(name="Arial", size=10)
    p["B4"].number_format = "@"
    legend = [
        "Mode d'emploi",
        "• Cellules jaunes: à remplir une fois (repris sur chaque formulaire).",
        "• Feuille « Candidatures »: une ligne par postulation. L'application « JobMarmot » ajoute les",
        "  postulations de l'extension Firefox sans jamais écraser ce que vous avez modifié.",
        "• Complétez au besoin: personne de contact, téléphone, assignation ORP, résultat, motif.",
        "• Les menus déroulants proposent les valeurs reconnues par le formulaire.",
        "• Fermez ce fichier Excel avant d'importer depuis l'application (Windows le verrouille).",
        "• Le formulaire compte 14 lignes; au-delà, un second formulaire est généré pour le même mois.",
    ]
    for i, line in enumerate(legend, start=6):
        p[f"A{i}"] = line
        p[f"A{i}"].font = Font(name="Arial", size=10, bold=(i == 6))
    save_workbook(wb, path)


def set_cell(cell, key: str, value) -> None:
    """Write one value, as a date, a link or a plain text according to *key*.

    Parameters
    ----------
    cell : openpyxl.cell.cell.Cell
        The cell to fill.
    key : str
        Attribute name of :class:`~jobmarmot.models.Application`.
    value : object
        The value; "" and None clear the cell.
    """
    cell.value = value if value != "" else None
    if key in APP_DATES and value:
        cell.number_format = "DD.MM.YYYY"
    if isinstance(value, str) and value.startswith("="):
        # Texts come from web pages: never let one become a formula.
        cell.data_type = "s"
    if key in ("house_number", "po_box", "postcode"):
        cell.number_format = "@"  # or Excel would make a date of "5-7" typed there later
    if key in ("url", "post_url"):
        cell.hyperlink = value if str(value or "").startswith("http") else None


def _write_row(ws, r: int, a: Application, cols: dict[str, int]) -> None:
    """Write all the columns of one application in row *r*."""
    from openpyxl.styles import Alignment, Font
    for key, c in cols.items():
        cell = ws.cell(row=r, column=c)
        set_cell(cell, key, getattr(a, key, None))
        cell.font = Font(name="Arial", size=10)
        cell.alignment = Alignment(vertical="top", wrap_text=key not in ("description", "url", "post_url"))
        if key in ("url", "post_url") and cell.hyperlink:
            cell.font = Font(name="Arial", size=10, color="0563C1", underline="single")


def ensure_columns(ws) -> None:
    """Append the columns of :data:`COLUMNS` missing from an older workbook.

    Workbooks made before a column existed (e.g. "Référence annonce") get it
    at the right end, styled like the first header cell, so the user's own
    column order and extra columns stay as they are.

    Parameters
    ----------
    ws : openpyxl.worksheet.worksheet.Worksheet
        The "Candidatures" sheet, modified in place.
    """
    from copy import copy
    # Compared by key, so that a renamed header is not added a second time.
    present = {HEADER_TO_KEY.get(ws.cell(row=1, column=c).value)
               for c in range(1, ws.max_column + 1)}
    model = ws.cell(row=1, column=1)
    col = ws.max_column
    for header, key, width in COLUMNS:
        if key in present:
            continue
        col += 1
        cell = ws.cell(row=1, column=col, value=header)
        cell.font, cell.fill = copy(model.font), copy(model.fill)
        cell.alignment, cell.border = copy(model.alignment), copy(model.border)
        ws.column_dimensions[cell.column_letter].width = width


def header_map(ws) -> dict[str, int]:
    """Column number of each known attribute, read from the header line.

    Raises
    ------
    ValueError
        If the date, company or title column is missing.
    """
    cols = {}
    for c in range(1, ws.max_column + 1):
        h = ws.cell(row=1, column=c).value
        if h in HEADER_TO_KEY:
            cols[HEADER_TO_KEY[h]] = c
    missing = [KEY_TO_HEADER[k] for k in ("date", "company", "title") if k not in cols]
    if missing:
        raise ValueError(tr("Colonnes manquantes dans « {sheet} »: {columns}").format(
            sheet=SHEET_APPS, columns=', '.join(missing)))
    return cols


def _cell_str(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def load_workbook_data(path: Path) -> tuple[list[Application], dict]:
    """Read applications and form parameters from the workbook."""
    from openpyxl import load_workbook
    wb = load_workbook(path)
    ws = wb[SHEET_APPS]
    cols = header_map(ws)
    apps = []
    for r in range(2, ws.max_row + 1):
        vals = {k: ws.cell(row=r, column=c).value for k, c in cols.items()}
        if not any(v not in (None, "") for v in vals.values()):
            continue
        a = Application(row=r)
        for k, v in vals.items():
            if k in APP_DATES:
                setattr(a, k, parse_date(v))
            else:
                setattr(a, k, _cell_str(v))
        if a.address and not any(getattr(a, k) for k in addresses.PARTS):
            a.locate(a.address)  # typed by hand, or a workbook of before version 1.16
        a.country = addresses.country_code(a.country) or a.country
        apps.append(a)
    params = {"name": "", "avs": ""}
    if SHEET_PARAMS in wb.sheetnames:
        p = wb[SHEET_PARAMS]
        params = {"name": _cell_str(p["B3"].value), "avs": _cell_str(p["B4"].value)}
    return apps, params


def save_params(path: Path, name: str, avs: str) -> None:
    """Store the name and the AVS number printed on every form."""
    from openpyxl import load_workbook
    wb = load_workbook(path)
    p = wb[SHEET_PARAMS] if SHEET_PARAMS in wb.sheetnames else wb.create_sheet(SHEET_PARAMS)
    p["A3"], p["A4"] = "Nom et prénoms", "No AVS"
    p["B3"], p["B4"] = name, avs
    save_workbook(wb, path)


def merge_into_workbook(path: Path, new_apps: list[Application]) -> tuple[int, int]:
    """Append unseen applications; fill blanks of known ones.

    Never overwrites a non-empty cell, so manual edits in Excel are kept.
    Returns (added, updated).
    """
    from openpyxl import load_workbook
    wb = load_workbook(path)
    ws = wb[SHEET_APPS]
    ensure_columns(ws)
    cols = header_map(ws)
    existing, _ = load_workbook_data(path)
    by_key = {a.key(): a for a in existing}

    def same_post(a: Application) -> tuple[str, str, str]:
        return canonical_uid(a.url), a.company.strip().lower(), a.title.strip().lower()
    # The synchronisation replaces the uid of another tracker by the address.
    # The address alone would not do: some sites have one for all their posts.
    by_post = {same_post(a): a for a in existing if a.url}
    added = updated = 0
    next_row = max([a.row for a in existing if a.row] + [1]) + 1
    for a in new_apps:
        old = by_key.get(a.key()) or by_post.get(same_post(a))
        if old is None:
            _write_row(ws, next_row, a, cols)
            by_key[a.key()] = a
            next_row += 1
            added += 1
            continue
        touched = False
        for k, c in cols.items():
            cell = ws.cell(row=old.row, column=c)
            new_val = getattr(a, k, None)
            if cell.value in (None, "") and new_val not in (None, ""):
                cell.value = new_val
                if k in APP_DATES:
                    cell.number_format = "DD.MM.YYYY"
                touched = True
        # Status changes of the tracker are followed unless the user changed
        # the result by hand (i.e. result still matches the old status).
        if "at_status" in cols and a.at_status and a.at_status != old.at_status:
            ws.cell(row=old.row, column=cols["at_status"]).value = a.at_status
            if "result" in cols and old.result == normalise_result(old.at_status):
                ws.cell(row=old.row, column=cols["result"]).value = normalise_result(a.at_status)
            touched = True
        updated += touched
    save_workbook(wb, path)
    return added, updated


def update_rows(path: Path, apps: list[Application], keys: tuple[str, ...]) -> None:
    """Write back selected fields of existing rows (e.g. fetched descriptions)."""
    from openpyxl import load_workbook
    wb = load_workbook(path)
    ws = wb[SHEET_APPS]
    ensure_columns(ws)
    cols = header_map(ws)
    if "address" in keys:
        keys = (*keys, *addresses.PARTS)
    for a in apps:
        for k in keys:
            if k in cols and a.row:
                cell = ws.cell(row=a.row, column=cols[k])
                cell.value = getattr(a, k) or None
                if k in APP_DATES and cell.value:
                    cell.number_format = "DD.MM.YYYY"
    save_workbook(wb, path)


class RowNotFound(Exception):
    """An application is no longer in the workbook; the message is for the user."""


def _find_row(rows: list[Application], app: Application) -> Application:
    """The row that holds *app* now, although rows may have moved in Excel.

    Raises
    ------
    RowNotFound
        If no row, or more than one, can be the application.
    """
    def content(a: Application) -> tuple:
        return a.company, a.title, a.date, a.url
    found = [a for a in rows if app.uid and a.uid == app.uid]
    # The synchronisation can give a row its uid, or another one.
    found = found or [a for a in rows if content(a) == content(app)]
    # Two identical rows are told apart by their place.
    found = [a for a in found if a.row == app.row] or found
    if len(found) != 1:
        raise RowNotFound(tr("« {company} — {title} » a changé dans l'Excel entre-temps. "
                             "Cliquez sur Actualiser, puis recommencez.").format(
                                 company=app.company, title=app.title))
    return found[0]


class AlreadyThere(Exception):
    """An application typed by hand is already in the workbook; for the user."""


def add_application(path: Path, app: Application) -> None:
    """Append an application typed by hand, or complete the row of a post without date.

    Parameters
    ----------
    path : pathlib.Path
        The workbook.
    app : Application
        The new application; its row is not used.

    Raises
    ------
    AlreadyThere
        If the workbook has the same post, or the same title at the same employer on the
        same day.
    PermissionError
        If the workbook is open in Excel.
    """
    from openpyxl import load_workbook
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

    def words(a: Application) -> tuple[str, str]:
        return a.company.strip().lower(), a.title.strip().lower()
    rows, _ = load_workbook_data(path)
    waiting = None  # the row of this post, put back among those kept
    for a in rows:
        same_url = bool(app.url) and canonical_uid(a.url) == canonical_uid(app.url)
        if status_of(a) == "saved" and a.source != EXAMPLE_SOURCE and (
                same_url or words(a) == words(app) and not (a.url and app.url)):
            waiting = waiting or a
            continue
        if a.source != EXAMPLE_SOURCE and words(a) == words(app) and (
                a.date == app.date or same_url):
            raise AlreadyThere(tr("« {company} — {title} » est déjà dans la liste.").format(
                company=app.company, title=app.title))
    for key, value in vars(app).items():
        if isinstance(value, str):
            setattr(app, key, ILLEGAL_CHARACTERS_RE.sub("", value))
    wb = load_workbook(path)
    ws = wb[SHEET_APPS]
    ensure_columns(ws)
    cols = header_map(ws)
    if waiting:
        # It keeps its uid, by which the extension knows it, and what only the row holds.
        for key, c in cols.items():
            value = getattr(app, key, None)
            if value and key not in ("uid", "source", "added"):
                set_cell(ws.cell(row=waiting.row, column=c), key, value)
    else:
        _write_row(ws, max([a.row for a in rows] + [1]) + 1, app, cols)
    save_workbook(wb, path)


def save_edits(path: Path, edits: list[tuple[Application, dict[str, object]]]) -> None:
    """Write what the user changed in the window; all of it or nothing.

    Parameters
    ----------
    path : pathlib.Path
        The workbook.
    edits : list of (Application, dict)
        Each application as it was read, and its new values by attribute. Only these
        cells are written, so that other changes made in Excel meanwhile stay.

    Raises
    ------
    RowNotFound
        If an application is no longer in the workbook.
    PermissionError
        If the workbook is open in Excel.
    """
    from openpyxl import load_workbook
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
    rows, _ = load_workbook_data(path)
    wb = load_workbook(path)
    ws = wb[SHEET_APPS]
    ensure_columns(ws)
    cols = header_map(ws)
    for app, changes in edits:
        row = _find_row(rows, app).row
        for key, value in changes.items():
            if isinstance(value, str):
                # Texts pasted from a PDF may hold characters Excel refuses.
                value = ILLEGAL_CHARACTERS_RE.sub("", value)
            set_cell(ws.cell(row=row, column=cols[key]), key, value)
    save_workbook(wb, path)


# ── Cover letters (Postulations folder) ───────────────────────────────

def default_letters_dir(xlsx: Path) -> Path:
    """A ``Postulations`` folder beside the folder that holds the workbook."""
    return Path(xlsx).resolve().parent.parent / "Postulations"


def prefer_letter_dates(new_apps: list[Application], folder: Path) -> int:
    """Give freshly imported applications the date of their cover letter.

    A CSV from Job Tracker only knows when a post was saved. When a letter
    in *folder* matches an imported record, the letter date replaces that
    date before the record reaches the workbook, and the contact, address,
    reference and letter name are filled. Existing rows are not touched here.

    Parameters
    ----------
    new_apps : list of Application
        Records just read from a CSV or from ApplyTrack, modified in place.
    folder : pathlib.Path
        The Postulations folder; nothing happens if it does not exist.

    Returns
    -------
    int
        Number of records that got a letter.
    """
    found = letters.scan_folder(folder)
    n = 0
    for m in letters.match_letters(found, new_apps):
        if m.row_index is None:
            continue
        a = new_apps[m.row_index]
        a.date = m.letter.date or a.date
        letters.fill_from_letter(a, m.letter)
        n += 1
    return n


def apply_letters(path: Path, folder: Path, add_missing: bool = True) -> list[str]:
    """Complete the workbook from the cover letters of *folder*.

    Each letter is matched to at most one row (see
    :func:`jobmarmot.letters.match_letters`). Empty cells of the matched row get
    the letter's date, contact person, address, reference and file name;
    a location that is LinkedIn debris counts as empty. A non-empty date
    that differs from the letter's is kept and reported, since it may be a
    manual correction. Letters with no row become new rows when
    *add_missing* is True. Rows without a reference get one when their
    description holds a federal ``JRQ$…`` number.

    Parameters
    ----------
    path : pathlib.Path
        The tracking workbook. It must be closed in Excel.
    folder : pathlib.Path
        The Postulations folder (sub-folders such as ``archives`` are skipped).
    add_missing : bool, default True
        Add a row for every letter that matches no row.

    Returns
    -------
    list of str
        Human-readable report, one line per change or remark.

    Raises
    ------
    PermissionError
        If the workbook is open in Excel.
    """
    report: list[str] = []
    found = letters.scan_folder(folder)
    if not found:
        return [tr("Aucune lettre de motivation trouvée dans {folder}.").format(folder=folder)]
    apps, _ = load_workbook_data(path)
    apps = [a for a in apps if a.source != EXAMPLE_SOURCE]
    changed_rows: list[Application] = []
    new_rows: list[Application] = []
    for m in letters.match_letters(found, apps):
        lt = m.letter
        if m.row_index is None:
            if not add_missing:
                report.append(tr("Sans ligne: {name}").format(name=lt.path.name))
                continue
            act, rate = guess_activity(lt.title)
            new_rows.append(Application(
                date=lt.date, company=lt.company, address=lt.address, contact=lt.contact,
                title=lt.title, activity=act, rate=rate, ref=lt.ref, letter=lt.path.name,
                source="Lettre de motivation", uid=f"lettre:{lt.path.stem}",
                added=dt.date.today()))
            report.append(tr("Ajoutée depuis la lettre: {name} ({company} — {title})").format(
                name=lt.path.name, company=lt.company, title=lt.title))
            continue
        a = apps[m.row_index]
        before_addr = a.address
        fields = letters.fill_from_letter(a, lt)
        if before_addr and not a.address:
            fields.append("address")
        if fields:
            changed_rows.append(a)
            report.append(tr("{name} → ligne {row} ({company}): ").format(
                name=lt.path.name, row=a.row, company=a.company)
                          + ", ".join(KEY_TO_HEADER[f] for f in dict.fromkeys(fields)))
        if a.date and lt.date and a.date != lt.date:
            report.append(tr("  Date gardée pour la ligne {row}: {date:%d.%m.%Y} (la lettre "
                             "{name} indique {other:%d.%m.%Y}, source: {origin}).").format(
                                 row=a.row, date=a.date, name=lt.path.name, other=lt.date,
                                 origin=tr(lt.date_origin)))
    for a in apps:
        if not a.ref:
            ref = letters.normalise_ref(a.description) if letters._JRQ.search(a.description) else ""
            if ref:
                a.ref = ref
                if a not in changed_rows:
                    changed_rows.append(a)
                report.append(tr("Ligne {row} ({company}): référence {ref} lue dans "
                                 "l'annonce").format(
                    row=a.row, company=a.company, ref=ref))
    if changed_rows:
        update_rows(path, changed_rows, ("date", "contact", "address", "ref", "letter",
                                         "company", "title"))
    if new_rows:
        merge_into_workbook(path, new_rows)
    if not report:
        report.append(tr("Les lettres de motivation sont déjà toutes reportées."))
    return report


def months_available(apps: list[Application]) -> list[str]:
    """Months (``"2026-12"``) with at least one dated application, latest first."""
    return sorted({a.date.strftime("%Y-%m") for a in apps
                   if a.date and a.source != EXAMPLE_SOURCE}, reverse=True)


def apps_for_month(apps: list[Application], month: str) -> list[Application]:
    """The applications sent in *month* (``"2026-12"``), by date then company."""
    sel = [a for a in apps if a.date and a.source != EXAMPLE_SOURCE
           and a.date.strftime("%Y-%m") == month]
    return sorted(sel, key=lambda a: (a.date, a.company.lower()))
