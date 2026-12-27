"""
A month prepared for the Job-Room, the online service of the ORP.

The Job-Room takes the applications one by one in a form of its website and
offers no import of a file. The application therefore writes the month to
the storage, the bridge hands it to the Firefox extension, and the extension fills the website's form. The user checks
each entry there and saves it: nothing is sent on the user's behalf.

The entries come from the workbook, like those of the PDF form, so that both
always say the same.
"""

from __future__ import annotations

from .i18n import tr
from .models import Application
from .storage import open_store
from .storage.tables import JOBROOM
from .workbook import apps_for_month


def entry(a: Application) -> dict[str, str]:
    """One application with the field names of the extension.

    Parameters
    ----------
    a : Application
        A row of the workbook with a date.
    """
    return {
        "uid": a.key(), "date_applied": a.date.isoformat(), "title": a.title,
        "company": a.company, "location": a.address, "contact": a.contact,
        "contact_info": a.phone, "activity": a.activity, "rate": a.rate,
        "mode": a.mode or "électronique", "assigned": a.assigned or "non",
        "result": a.result or "en suspens", "reason": a.reason, "url": a.url,
    }


def prepare(apps: list[Application], month: str) -> int:
    """Keep a month for the extension; replaces the one prepared before.

    Returns
    -------
    int
        Number of applications.

    Raises
    ------
    ValueError
        If the month has none.
    StoreError
        If the storage cannot be written.
    """
    entries = [entry(a) for a in apps_for_month(apps, month)]
    if not entries:
        raise ValueError(tr("Aucune postulation pour {month}.").format(month=month))
    with open_store() as store:
        store.replace(JOBROOM, rows(month, entries))
    return len(entries)


def rows(month: str, entries: list[dict[str, str]]) -> list[dict]:
    """The rows of the storage for a month."""
    return [{**e, "uid": f"{n:03}", "application_uid": e.get("uid"), "month": month}
            for n, e in enumerate(entries, 1)]


def prepared() -> dict:
    """The prepared month: keys ``month`` ("" when there is none) and ``entries``.

    Raises
    ------
    StoreError
        If the storage cannot be reached.
    """
    with open_store() as store:
        found = sorted(store.rows(JOBROOM), key=lambda r: r["uid"])
    return {"month": found[0]["month"] if found else "", "entries": [
        {**{k: v for k, v in r.items() if k not in ("month", "application_uid")},
         "uid": r["application_uid"]} for r in found]}
