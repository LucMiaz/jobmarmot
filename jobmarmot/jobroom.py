"""
A month prepared for the Job-Room, the online service of the ORP.

The Job-Room takes the applications one by one in a form of its website and
offers no import of a file. The application therefore writes the month to
``jobroom.json`` in the configuration folder, the bridge hands it to the
Firefox extension, and the extension fills the website's form. The user checks
each entry there and saves it: nothing is sent on the user's behalf.

The entries come from the workbook, like those of the PDF form, so that both
always say the same.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from .config import config_dir
from .i18n import tr
from .models import Application
from .workbook import apps_for_month


def month_file() -> Path:
    """The file holding the prepared month."""
    return config_dir() / "jobroom.json"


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
    """Write a month for the extension; replaces the one prepared before.

    Returns
    -------
    int
        Number of applications.

    Raises
    ------
    ValueError
        If the month has none.
    """
    rows = apps_for_month(apps, month)
    if not rows:
        raise ValueError(tr("Aucune postulation pour {month}.").format(month=month))
    path = month_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    # The bridge may read the file at any time: it must never see half of it.
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"month": month, "entries": [entry(a) for a in rows]},
                              ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)
    return len(rows)


def prepared() -> dict:
    """The prepared month: keys ``month`` ("" when there is none) and ``entries``."""
    try:
        return json.loads(month_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"month": "", "entries": []}
