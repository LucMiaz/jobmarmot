"""
Keep the Excel workbook and the extension's records in step.

The extension and the user can both change an application: the first through
its store, the second directly in Excel. For each cell three values are
compared, as in a three-way merge:

    new   the value in the store,
    seen  the value the store had at the previous synchronisation,
    cell  the value in Excel.

- ``cell == new``: nothing to do;
- ``cell == seen``: only the store changed, so *new* is written in the cell;
- ``new == seen``: only the user changed the cell, so *cell* goes to the store;
- otherwise both changed: the cell is kept, the difference is reported once, and the
  next synchronisation sends the cell to the store.

Rows the store does not know (typed by hand, read from a cover letter or from
another tracker) are sent to it, so that the extension lists every
application. An application deleted on one side is neither deleted nor
created again on the other.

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

from . import addresses, letters
from .i18n import tr
from .models import (APP_DATES, ATTR_TO_FIELD, EXAMPLE_SOURCE, KEY_TO_HEADER, MAX_UID, SHEET_APPS,
                     Application, application_to_record, canonical_uid, record_to_application)
from .storage import Store, StoreError
from .storage.tables import JOBROOM, SETTINGS
from .workbook import (_write_row, create_workbook, ensure_columns, header_map,
                       load_workbook_data, save_workbook, set_cell)

#: Hidden sheet holding the values of the previous synchronisation.
SHEET_STATE = "_sync"

#: Line of the hidden sheet that tells which store the values were read from.
#: No uid starts with an underscore.
STORE_LINE = "_store"

#: Name of the setting that tells which record took the place of another one, by uid.
MERGED = "merged"

#: Start of the uids that only the workbook gave: rows made from a cover letter,
#: and rows typed by hand (see :func:`_row_uid`).
ROW_UIDS = ("lettre:", "excel:")

#: Attributes copied from a record to the workbook. ``letter`` and ``source``
#: are absent: the store does not know the first, and the second is only
#: written when the row is created.
SYNC_KEYS: tuple[str, ...] = (
    "date", "company", "address", "contact", "phone", "title", "activity", "rate",
    "assigned", "mode", "result", "reason", "url", "description", "at_status", "added",
    "ref", "interview_date", "rejected_date", "hired_date", "notes",
    *addresses.PARTS, "post_url",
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
    sent : int
        Applications of the workbook created or completed in the store.
    waiting : int
        Posts saved but not applied to, left out of the workbook.
    messages : list of str
        Remarks for the user, in French.
    """

    added: int = 0
    updated: int = 0
    sent: int = 0
    waiting: int = 0
    messages: list[str] = field(default_factory=list)

    def summary(self) -> str:
        """One line for the log window."""
        text = (tr("{added} ajoutée(s) et {updated} mise(s) à jour dans Excel, "
                   "{sent} envoyée(s) à l'extension").format(
                       added=self.added, updated=self.updated, sent=self.sent))
        if self.waiting:
            text += (tr(", {waiting} annonce(s) enregistrée(s) sans date de postulation "
                        "(non reportée(s))").format(waiting=self.waiting))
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
        if current == new or key == "country" and addresses.country_code(current) == new != "":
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
                tr("Ligne {row} ({company}), {column}: « {here} » gardé, "
                   "l'extension indique « {there} ».").format(
                       row=row, company=app.company, column=KEY_TO_HEADER[key], here=current[:40],
                       there=new[:40]))
    return changed


def _store_id(store: Store) -> str:
    """Identity of a store. Hashed, as its label may hold an account and a path."""
    return hashlib.sha256(store.label.encode("utf-8")).hexdigest()[:16]


def _row_uid(app: Application, taken: set[str]) -> str:
    """A uid for a row that has no record yet.

    The address comes first, so that the extension recognises the page of the
    post. A row without address gets a hash of its content: the same one at
    the next attempt if the workbook could not be saved.
    """
    candidates = [canonical_uid(app.url), app.uid if len(app.uid) <= MAX_UID else ""]
    for uid in candidates:
        if uid and uid not in taken:
            return uid
    base = "|".join([app.company, app.title, _text(app.date)]).lower()
    n = 0
    while True:
        uid = "excel:" + hashlib.sha256(f"{base}|{n}".encode("utf-8")).hexdigest()[:24]
        if uid not in taken:
            return uid
        n += 1


def _edits(ws, row: Application, cols: dict[str, int], record: dict[str, str],
           seen: dict[str, str] | None) -> dict[str, str]:
    """What the user changed in a row since the last synchronisation.

    Parameters
    ----------
    ws : openpyxl.worksheet.worksheet.Worksheet
        The sheet of the applications.
    row : Application
        The row.
    cols : dict of str to int
        Columns the user's file has. An absent column is not an erased value.
    record : dict of str to str
        The record of the store.
    seen : dict of str to str or None
        The *seen* values; None when the two meet for the first time, and then
        only the empty fields of the record are completed.

    Returns
    -------
    dict of str to str
        The fields of the record to change; empty when there are none.
    """
    app, wanted, patch = record_to_application(record), application_to_record(row), {}
    for key in (*ATTR_TO_FIELD, "result"):
        if key not in cols or key == "added":
            continue
        cell, new = _text(getattr(row, key)), _text(getattr(app, key))
        if cell == new:
            continue
        if not cell and _text(ws.cell(row=row.row, column=cols[key]).value):
            continue  # a date typed in a form that is not understood
        if seen is None:
            edited = cell not in ("", DEFAULTS.get(key, "")) and new in ("", DEFAULTS.get(key, ""))
        else:
            edited = _fingerprint(cell) != seen.get(key, "") \
                and _fingerprint(new) == seen.get(key, "")
        if edited:
            field_name = ATTR_TO_FIELD.get(key, "status")
            patch[field_name] = wanted[field_name]
    # Refused and withdrawn share the box "négatif": only the status differs.
    if "at_status" in cols and seen is not None and {record["status"], wanted["status"]} == \
            {"rejected", "withdrawn"} and _text(app.at_status) == seen.get("at_status") \
            and _text(row.at_status) != seen.get("at_status"):
        patch["status"] = wanted["status"]
    if patch.get("date_applied") and record["status"] == "saved":
        patch.setdefault("status", wanted["status"])
    elif patch.get("date_applied") == "" and wanted["status"] == "saved":
        patch["status"] = "saved"  # not applied to after all
    # Some values change when they are read back ("80 %" becomes "80"): what
    # the record already holds must not be sent at each synchronisation.
    return {k: v for k, v in patch.items() if v != record[k]}


def _push(ws, store: Store, records: dict[str, dict[str, str]], existing: list[Application],
          cols: dict[str, int], state: dict[str, dict[str, str]], new_store: bool,
          report: SyncReport) -> None:
    """Send the user's rows and edits to the store; *records* is kept up to date.

    Parameters
    ----------
    ws : openpyxl.worksheet.worksheet.Worksheet
        The sheet of the applications. Rows receive their uid.
    store : Store
        The store.
    records : dict
        Its records by uid, changed in place.
    existing : list of Application
        The rows of the workbook; their uid is changed in place.
    cols : dict of str to int
        Columns the user's file has.
    state : dict
        The *seen* values by uid, changed in place.
    new_store : bool
        Whether the store was never synchronised with this workbook. If not, a
        known row without record was deleted in the extension.
    report : SyncReport
        Receives the count.
    """
    taken = set(records) | {a.uid for a in existing if a.uid}
    # The latest application is sent last, because the extension lists the
    # record changed last first.
    for row in sorted(existing, key=lambda a: a.date or dt.date.min):
        if row.source == EXAMPLE_SOURCE or not (row.company or row.title):
            continue
        uid = row.key() if row.uid or row.url else ""
        try:
            if uid in records:
                patch = _edits(ws, row, cols, records[uid], state.get(uid))
                if patch:
                    records[uid] = store.upsert({"uid": uid, **patch})
                    report.sent += 1
                    if patch.get("status") == "saved":
                        # The month prepared for the Job-Room would still offer it.
                        store.remove(JOBROOM, [r["uid"] for r in store.rows(JOBROOM)
                                               if r["application_uid"] == uid])
                continue
            if uid in state and not new_store:
                continue
            uid = _row_uid(row, taken - {row.uid})
            taken.add(uid)
            records[uid] = store.upsert({"uid": uid, **application_to_record(row)})
        except ValueError as exc:
            report.messages.append(tr("Ligne {row} ({company}) non envoyée: {error}").format(
                row=row.row, company=row.company, error=exc))
            continue
        report.sent += 1
        app = record_to_application(records[uid])
        state[uid] = {k: _fingerprint(_text(getattr(app, k))) for k in SYNC_KEYS}
        if row.uid != uid:
            row.uid = uid
            ws.cell(row=row.row, column=header_map(ws)["uid"]).value = uid


def _adopt(store: Store, records: dict[str, dict[str, str]], old: str, new: str) -> None:
    """Replace the record a row gave by the one of the post itself.

    The user first had a row without address, and now saved the post from its
    page. Both would be listed otherwise. What only the first record holds is
    kept.
    """
    former = records.pop(old)
    missing = {k: v for k, v in former.items() if v and not records[new][k]}
    if missing:
        records[new] = store.upsert({**missing, "uid": new})
    store.delete(old)


def _merged(store: Store) -> dict[str, str]:
    rows = store.rows(SETTINGS, MERGED)
    try:
        found = json.loads(rows[0]["content"]) if rows else {}
    except ValueError:
        found = {}
    return found if isinstance(found, dict) else {}


def merge_records(store: Store, record: dict, drop: str) -> dict[str, str]:
    """Save a record made of two, and remove the other one of them.

    Which one took the place of the other is kept, so that the next synchronisation also removes
    the second row of the workbook (:func:`_drop_merged`).

    Parameters
    ----------
    store : Store
        The store.
    record : dict
        The merged record; its uid is the one of the record that stays.
    drop : str
        The uid that goes away.

    Returns
    -------
    dict of str to str
        The record as stored.

    Raises
    ------
    ValueError
        If the record is not valid, or both are the same.
    StoreError
        If the store cannot be written. The second record is then still there.
    """
    if record.get("uid") == drop:
        raise ValueError("uid")
    new = store.upsert(record)
    # A former merge may have led to the record that goes away now.
    merged = {old: new["uid"] if to == drop else to for old, to in _merged(store).items()}
    store.put(SETTINGS, [{"uid": MERGED, "content": json.dumps({**merged, drop: new["uid"]})}])
    store.delete(drop)
    # The month prepared for the Job-Room would still offer both.
    prepared = store.rows(JOBROOM)
    if any(r["application_uid"] == new["uid"] for r in prepared):
        store.remove(JOBROOM, [r["uid"] for r in prepared if r["application_uid"] == drop])
    return new


def _delete_row(ws, row: int) -> None:
    """Delete a row; openpyxl moves the cells, but neither their links nor the heights."""
    heights = {r: d.height for r, d in ws.row_dimensions.items()}
    ws.delete_rows(row)
    for r in range(row, ws.max_row + 2):
        if r in heights or r + 1 in heights:
            ws.row_dimensions[r].height = heights.get(r + 1)
    for line in ws.iter_rows(min_row=row):
        for cell in line:
            if cell.hyperlink:
                cell.hyperlink.ref = cell.coordinate


def _drop_merged(ws, existing: list[Application], cols: dict[str, int], merged: dict[str, str],
                 records: dict[str, dict[str, str]], state: dict[str, dict[str, str]],
                 report: SyncReport) -> bool:
    """Remove the rows of the records that were merged into another one.

    A row that the user has changed since the last synchronisation stays, and is reported.

    Returns
    -------
    bool
        Whether the sheet changed.
    """
    changed = False
    for old, new in merged.items():
        if old in records or new not in records:
            continue
        row = next((a for a in existing if a.uid == old), None)
        if row is None:
            continue
        if not any(a.uid == new for a in existing):
            # The only row of the two now belongs to the record that stays.
            row.uid = ws.cell(row=row.row, column=cols["uid"]).value = new
            if old in state:
                state[new] = state.pop(old)
            changed = True
            continue
        seen = state.get(old)
        if seen is None or any(key in cols and _fingerprint(_text(getattr(row, key))) != seen.get(key, "")
                               for key in SYNC_KEYS):
            report.messages.append(tr(
                "Ligne {row} ({company}): fusionnée dans l'extension, mais modifiée dans Excel. Elle "
                "est gardée; supprimez-la si elle est en trop.").format(row=row.row, company=row.company))
            continue
        _delete_row(ws, row.row)
        existing.remove(row)
        for other in existing:
            if other.row > row.row:
                other.row -= 1
        changed = True
    return changed


def sync_store(path: Path, store: Store, letters_dir: Path | None = None,
               push: bool = True) -> SyncReport:
    """Bring the workbook and the store to the same state.

    Parameters
    ----------
    path : pathlib.Path
        The workbook, created if it does not exist and there are records.
    store : Store
        The records of the extension.
    letters_dir : pathlib.Path, optional
        Folder of cover letters, used to date posts without application date.
    push : bool, default True
        Also send the workbook's rows and edits to the store. False for a file
        that is only read, such as an exported CSV.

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
    if push:
        try:
            store.convert()
        except StoreError:
            pass  # without the right to write, the fields are made at each reading
    records = {r["uid"]: r for r in store.list()}
    if not records and not (push and Path(path).exists()):
        return report
    if not Path(path).exists():
        create_workbook(path)
    existing, _ = load_workbook_data(path)
    wb = load_workbook(path)
    ws = wb[SHEET_APPS]
    user_cols = header_map(ws)  # before the missing columns are added, empty
    ensure_columns(ws)
    cols = header_map(ws)
    state = _read_state(wb)
    before = json.dumps(state, sort_keys=True)
    known_store = state.pop(STORE_LINE, {}).get("id")

    dropped = push and _drop_merged(ws, existing, cols, _merged(store), records, state, report)

    by_key = {}
    for row in existing:
        by_key.setdefault(row.key(), row)
        if row.url:
            # The uid of another tracker does not hide the address.
            uid = canonical_uid(row.url)
            if by_key.setdefault(uid, row) is row and uid in records and row.uid not in records:
                row.uid = uid
    adopted = []
    for uid, record in records.items():
        if uid in by_key:
            continue
        # A row that has a record of its own is another application, unless the
        # record was made from that row.
        free = [a for a in existing if a.uid not in records or a.uid.startswith(ROW_UIDS)]
        twin = _same_job(record_to_application(record), free)
        if twin:
            by_key[uid] = twin
            if twin.uid in records and push:
                adopted.append((twin.uid, uid))
            twin.uid = uid
    if push:
        # No line yet: a workbook of version 1.1 or older. A store that knows
        # none of the applications already exchanged is a new one.
        new_store = known_store != _store_id(store) and not any(uid in records for uid in state)
        try:
            for old, new in adopted:
                _adopt(store, records, old, new)
            _push(ws, store, records, existing, user_cols, state, new_store, report)
        except StoreError as exc:
            # The way to the workbook does not need the right to write.
            report.messages.append(tr("Envoi à l'extension interrompu. {error}").format(error=exc))
        for row in existing:
            by_key.setdefault(row.key(), row)

    apps = [record_to_application(r) for r in records.values()]
    # Taken before the letters complete the records: what a letter adds is
    # the workbook's own data, which an empty field of the store must not
    # erase at the next synchronisation.
    stored = {a.uid: {k: _fingerprint(_text(getattr(a, k))) for k in SYNC_KEYS} for a in apps}
    pending = [a for a in apps if a.date is None and a.uid not in by_key]
    n_dated = _date_from_letters(pending, existing, letters_dir)
    if n_dated:
        report.messages.append(tr("{n} annonce(s) datée(s) d'après la lettre de "
                                  "motivation.").format(
            n=n_dated))

    next_row = max([a.row for a in existing if a.row] + [1]) + 1
    renamed = False
    for app in sorted(apps, key=lambda a: a.date or dt.date.max):
        old, seen = by_key.get(app.uid), state.get(app.uid)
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
        if old is not None:
            cell = ws.cell(row=old.row, column=cols["uid"])
            if _text(cell.value) != app.uid:
                cell.value, renamed = app.uid, True
        state[app.uid] = stored[app.uid]
    if push:
        state[STORE_LINE] = {"id": _store_id(store)}
    elif known_store:
        state[STORE_LINE] = {"id": known_store}
    if report.added or report.updated or renamed or dropped or json.dumps(state, sort_keys=True) != before:
        _write_state(wb, state)
        save_workbook(wb, path)
    return report


# Kept next to the code that relies on it: every date must be a sync key, or
# a date changed in the extension would never reach the workbook.
assert set(APP_DATES) <= set(SYNC_KEYS)
