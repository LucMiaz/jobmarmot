"""
Bring the extension's records into the Excel workbook.

The extension and the user can both change an application: the first through
its store, the second directly in Excel. For each cell three values are
compared, as in a three-way merge:

    new   the value in the store,
    seen  the value the store had at the previous synchronisation,
    cell  the value in Excel.

- ``cell == seen``: the user has not touched the cell, so *new* is written;
- ``cell == new``: nothing to do;
- otherwise the user has edited or emptied the cell: it is kept, and the
  difference is reported once.

The *seen* values are kept in a hidden sheet of the workbook
(:data:`SHEET_STATE`), so they follow the file when it is moved. Posts saved
without an application date are not reported on the ORP form and therefore do
not enter the workbook, unless a cover letter gives a date.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

from . import letters
from .models import APP_DATES, KEY_TO_HEADER, SHEET_APPS, Application, record_to_application
from .storage import Store
from .workbook import (_write_row, create_workbook, ensure_columns, header_map,
                       load_workbook_data, save_workbook, set_cell)

#: Hidden sheet holding the values of the previous synchronisation.
SHEET_STATE = "_sync"

#: Attributes copied from a record to the workbook. ``letter`` and ``source``
#: are absent: the store does not know the first, and the second is only
#: written when the row is created.
SYNC_KEYS: tuple[str, ...] = (
    "date", "company", "address", "contact", "phone", "title", "activity", "rate",
    "assigned", "mode", "result", "reason", "url", "description", "at_status", "added",
    "ref", "interview_date", "rejected_date", "hired_date", "notes",
)

#: Values a row has when nobody chose them. They count as untouched the first
#: time an existing row meets its record.
DEFAULTS: dict[str, str] = {"result": "en suspens", "mode": "électronique", "assigned": "non"}

#: Above this length only a hash of the value is kept in the hidden sheet.
_MAX_STATE_TEXT = 200


@dataclass
class SyncReport:
    """What a synchronisation did.

    Parameters
    ----------
    added, updated : int
        Rows created and rows changed.
    waiting : int
        Posts saved but not applied to, left out of the workbook.
    messages : list of str
        Remarks for the user, in French.
    """

    added: int = 0
    updated: int = 0
    waiting: int = 0
    messages: list[str] = field(default_factory=list)

    def summary(self) -> str:
        """One line for the log window."""
        text = f"{self.added} ajoutée(s), {self.updated} mise(s) à jour"
        if self.waiting:
            text += (f", {self.waiting} annonce(s) enregistrée(s) sans date de postulation "
                     "(non reportée(s))")
        return text


def _text(value) -> str:
    """A cell or attribute value as text, for comparisons."""
    if value is None:
        return ""
    if isinstance(value, (dt.date, dt.datetime)):
        return value.strftime("%Y-%m-%d")
    # Excel stores line breaks as "\n"; web pages may use "\r\n".
    return str(value).replace("\r\n", "\n").strip()


def _fingerprint(text: str) -> str:
    """*text* itself, or a hash of it when it is long."""
    if len(text) <= _MAX_STATE_TEXT:
        return text
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def _read_state(wb) -> dict[str, dict[str, str]]:
    """The *seen* values, by uid."""
    if SHEET_STATE not in wb.sheetnames:
        return {}
    state = {}
    for uid, values in wb[SHEET_STATE].iter_rows(max_col=2, values_only=True):
        try:
            state[str(uid)] = json.loads(values)
        except (TypeError, ValueError):
            continue  # a damaged line only means that its row is compared afresh
    return state


def _write_state(wb, state: dict[str, dict[str, str]]) -> None:
    """Replace the hidden sheet by *state*."""
    if SHEET_STATE in wb.sheetnames:
        del wb[SHEET_STATE]
    ws = wb.create_sheet(SHEET_STATE)
    ws.sheet_state = "hidden"
    for uid, values in state.items():
        ws.append([uid, json.dumps(values, ensure_ascii=False)])


def _date_from_letters(pending: list[Application], known: list[Application],
                       folder: Path | None) -> int:
    """Date the undated posts that have a cover letter; returns how many."""
    if folder is None or not pending:
        return 0
    # A letter already linked to a row belongs to that application.
    used = {a.letter for a in known if a.letter}
    free = [l for l in letters.scan_folder(folder) if l.path.name not in used]
    dated = 0
    for match in letters.match_letters(free, pending):
        if match.row_index is not None:
            app = pending[match.row_index]
            letters.fill_from_letter(app, match.letter)
            app.at_status, dated = "postulée", dated + 1
    return dated


def _same_job(app: Application, rows: list[Application]) -> Application | None:
    """The row typed by hand or made from a cover letter for the same job.

    Such rows have no address to identify them. They are recognised by the
    job reference, or by the employer together with a very similar title.
    0.8 lets "Graphic Designer (80 %)" match "Graphic Designer" but not "Senior
    Data Engineer".
    """
    for row in rows:
        if row.url:
            continue
        if app.ref and letters.normalise_ref(app.ref) == letters.normalise_ref(row.ref):
            return row
        if letters.employer_score(app.company, row.company) == 1 \
                and letters.title_score(app.title, row.title) >= 0.8:
            return row
    return None


def _merge_row(ws, row: int, cols: dict[str, int], app: Application,
               seen: dict[str, str] | None, report: SyncReport) -> bool:
    """Apply the three-way rule to one row; returns whether a cell changed."""
    changed = False
    for key in SYNC_KEYS:
        if key not in cols:
            continue
        cell = ws.cell(row=row, column=cols[key])
        current, new = _text(cell.value), _text(getattr(app, key))
        if current == new:
            continue
        previous = (seen or {}).get(key)
        if seen is None:
            untouched = current in ("", DEFAULTS.get(key, "")) and new != ""
        else:
            untouched = _fingerprint(current) == (previous or "")
        if untouched:
            set_cell(cell, key, getattr(app, key))
            changed = True
        elif new and _fingerprint(new) != previous and key not in ("description", "added"):
            report.messages.append(
                f"Ligne {row} ({app.company}), {KEY_TO_HEADER[key]}: « {current[:40]} » gardé, "
                f"l'extension indique « {new[:40]} ».")
    return changed


def sync_store(path: Path, store: Store, letters_dir: Path | None = None) -> SyncReport:
    """Update the workbook from the store.

    Parameters
    ----------
    path : pathlib.Path
        The workbook, created if it does not exist.
    store : Store
        Source of the records.
    letters_dir : pathlib.Path, optional
        Folder of cover letters, used to date posts without application date.

    Returns
    -------
    SyncReport
        Counts and remarks. The file is left alone when nothing changed.

    Raises
    ------
    PermissionError
        If the workbook is open in Excel.
    StoreError
        If the store cannot be read.

    Examples
    --------
    >>> with open_store() as store:  # doctest: +SKIP
    ...     print(sync_store(Path("Recherches_emploi.xlsx"), store).summary())
    """
    from openpyxl import load_workbook  # slow import, not needed to open the window
    report = SyncReport()
    apps = [record_to_application(r) for r in store.list()]
    if not apps:
        return report
    # Taken before the letters complete the records: what a letter adds is
    # the workbook's own data, which an empty field of the store must not
    # erase at the next synchronisation.
    stored = {a.uid: {k: _fingerprint(_text(getattr(a, k))) for k in SYNC_KEYS} for a in apps}
    if not Path(path).exists():
        create_workbook(path)
    existing, _ = load_workbook_data(path)
    by_key = {a.key(): a for a in existing}
    for app in apps:
        if app.key() not in by_key:
            twin = _same_job(app, existing)
            if twin:
                by_key[app.key()] = twin
    pending = [a for a in apps if a.date is None and a.key() not in by_key]
    n_dated = _date_from_letters(pending, existing, letters_dir)
    if n_dated:
        report.messages.append(f"{n_dated} annonce(s) datée(s) d'après la lettre de motivation.")

    wb = load_workbook(path)
    ws = wb[SHEET_APPS]
    ensure_columns(ws)
    cols = header_map(ws)
    state = _read_state(wb)
    before = json.dumps(state, sort_keys=True)
    next_row = max([a.row for a in existing if a.row] + [1]) + 1
    for app in sorted(apps, key=lambda a: a.date or dt.date.max):
        old, seen = by_key.get(app.key()), state.get(app.uid)
        if old is None and seen is not None:
            continue  # the user deleted the row on purpose
        if old is None and app.date is None:
            report.waiting += 1
            continue
        if old is None:
            _write_row(ws, next_row, app, cols)
            next_row += 1
            report.added += 1
        elif _merge_row(ws, old.row, cols, app, seen, report):
            report.updated += 1
        if old is not None and "uid" in cols and old.uid != app.uid:
            ws.cell(row=old.row, column=cols["uid"]).value = app.uid
        state[app.uid] = stored[app.uid]
    if report.added or report.updated or json.dumps(state, sort_keys=True) != before:
        _write_state(wb, state)
        save_workbook(wb, path)
    return report


# Kept next to the code that relies on it: every date must be a sync key, or
# a date changed in the extension would never reach the workbook.
assert set(APP_DATES) <= set(SYNC_KEYS)
