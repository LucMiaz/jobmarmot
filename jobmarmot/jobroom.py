"""
A month prepared for the Job-Room, the online service of the ORP.

The Job-Room takes the applications one by one in a form of its website and
offers no import of a file. The application therefore writes the month to
the storage, the bridge hands it to the Firefox extension, and the extension fills the website's form. The user checks
each entry there and saves it: nothing is sent on the user's behalf.

The entries come from the workbook, like those of the PDF form, so that both
always say the same. :func:`gaps` tells beforehand what the website would ask for.
"""

from __future__ import annotations

import json
import re

from . import addresses, places, registers
from .i18n import mark, tr
from .models import Application
from .storage import Store, open_store
from .storage.tables import JOBROOM, SETTINGS
from .workbook import apps_for_month

#: Name of the setting that holds the choices of :data:`DEFAULTS`.
SETTING = "jobroom"

#: What the user wants written where a post says too little. ``workload`` answers a post with a
#: range such as 80-100 %: "max" takes the highest, "preferred" the closest to ``percent``, and
#: "empty" leaves the question to the user. ``contact`` writes :data:`NO_CONTACT` where no person
#: is known. ``lookup`` names the registers that are asked for missing addresses
#: (:data:`jobmarmot.registers.CHOICES`), which only the application does. The extension has the same choices when it works alone (extension/lib/jobroom.js).
DEFAULTS: dict[str, object] = {"workload": "max", "percent": 80, "contact": False,
                               "lookup": "none"}

#: Written instead of a contact person if the user wants so.
NO_CONTACT = mark("Pas de personne de contact indiquée")

_RANGE = re.compile(r"(?<!\d)(\d{2,3})\s*%?\s*(?:-|–|—|à|bis|to|a)\s*(\d{2,3})\s*%")


def options(saved: object = None) -> dict:
    """The choices of the user, completed by the defaults.

    Parameters
    ----------
    saved : object, optional
        What was stored; anything that is not usable is ignored.

    Examples
    --------
    >>> options({"workload": "preferred", "percent": 400})
    {'workload': 'preferred', 'percent': 80, 'contact': False, 'lookup': 'none'}
    """
    saved = saved if isinstance(saved, dict) else {}
    out = dict(DEFAULTS)
    if saved.get("workload") in ("max", "preferred", "empty"):
        out["workload"] = saved["workload"]
    if isinstance(saved.get("percent"), int) and 10 <= saved["percent"] <= 100:
        out["percent"] = saved["percent"]
    out["contact"] = saved.get("contact") is True
    if saved.get("lookup") in registers.CHOICES:
        out["lookup"] = saved["lookup"]
    return out


def stored_options(store: Store) -> dict:
    """The choices of the user, for the extension: ``contact`` is the text, or ""."""
    rows = store.rows(SETTINGS, SETTING)
    try:
        chosen = options(json.loads(rows[0]["content"]) if rows else None)
    except ValueError:
        chosen = options()
    del chosen["lookup"]
    return {**chosen, "contact": tr(NO_CONTACT) if chosen["contact"] else ""}


def guess_rate(title: str, description: str) -> str:
    """The rate a post offers, as "80-100" or "80"; "" when it says none.

    A single number in the text only counts next to a word such as "Pensum", because it may
    be anything else, such as a discount for employees. The extension has the same function;
    ``tests/rate_cases.json`` checks both.

    Examples
    --------
    >>> guess_rate("Graphiste", "Nous cherchons, à 60 – 80 %, une personne…")
    '60-80'
    """
    near = " ".join(re.findall(
        r"(?:taux|pensum|workload|taux d'activité|beschäftigungsgrad)[^\n]{0,40}", description, re.I))
    for text, single in ((title, True), (near, True), (description, False)):
        found = _RANGE.search(text)
        if found and 10 <= int(found[1]) <= int(found[2]) <= 100:
            return f"{int(found[1])}-{int(found[2])}"
        found = re.search(r"(?<!\d)(\d{2,3})\s*%", text) if single else None
        if found and 10 <= int(found[1]) <= 100:
            return found[1]
    return ""


def gaps(a: Application, chosen: dict) -> tuple[list[str], list[str]]:
    """What the Job-Room would ask for, or could not be filled in, for an application.

    Parameters
    ----------
    a : Application
        The application.
    chosen : dict
        See :func:`options`.

    Returns
    -------
    required : list of str
        What the form refuses to be saved without: the fields marked as such on the site in
        December 2026, and the rules that depend on the way of applying, from its source of 2019.
    advised : list of str
        What it also has a field for, and what the user should look at.

    Examples
    --------
    >>> gaps(Application(company="Exemple SA", title="Graphiste", mode="lettre"), options())[0]
    ['date', 'rue ou case postale', 'NPA', 'localité', "taux d'occupation"]
    >>> gaps(Application(company="Exemple SA", title="Graphiste 80%", date="2026-12-03",
    ...                  url="https://exemple.ch"), options())[0]
    ['localité']
    """
    required, advised = [], []

    def need(ok: object, text: str, always: bool = True) -> None:
        if not ok:
            (required if always else advised).append(tr(text))
    electronic = a.mode in ("", "électronique")
    need(a.date, mark("date"))
    need(a.company, mark("entreprise"))
    need(a.title, mark("poste"))
    if electronic:
        need(re.match("https?:", a.post_url or a.url) or re.search(r"\S@\S+\.\w", a.phone),
             mark("lien ou e-mail"))
    if a.mode == "téléphone":
        need(re.search(r"(?:\+|\b0)\d[\d\s/().'-]{7,}", a.phone), mark("téléphone"))
    need(a.street or a.po_box, mark("rue ou case postale"), not electronic)
    # In Switzerland, the town alone finds its entry in the list of the site.
    need(a.postcode, mark("NPA"), not electronic or a.country not in ("", "CH"))
    need(a.town, mark("localité"))
    if a.country in ("", "CH") and a.postcode and not places.is_postcode(a.postcode):
        advised.append(tr("NPA absent de la liste officielle, à choisir dans Job-Room"))
    if not chosen["contact"]:
        need(a.contact, mark("personne de contact"), a.mode in ("visite", "téléphone"))
    if chosen["workload"] != "empty":
        need(a.activity or a.rate or guess_rate(a.title, a.description),
             mark("taux d'occupation"))
    if a.result == "négatif":
        need(a.reason, mark("motif du refus"))
    return required, advised


def entry(a: Application) -> dict[str, str]:
    """One application with the field names of the extension.

    Parameters
    ----------
    a : Application
        A row of the workbook with a date.
    """
    return {
        "uid": a.key(), "date_applied": a.date.isoformat(), "title": a.title,
        "company": a.company, "location": a.address,
        **{key: getattr(a, key) for key in addresses.PARTS}, "contact": a.contact,
        "contact_info": a.phone, "activity": a.activity, "rate": a.rate or guess_rate(a.title, a.description),
        "mode": a.mode or "électronique", "assigned": a.assigned or "non",
        "result": a.result or "en suspens", "reason": a.reason,
        "url": a.url, "post_url": a.post_url,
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
    """The prepared month: ``month`` ("" when there is none), ``entries`` and ``options``.

    Raises
    ------
    StoreError
        If the storage cannot be reached.
    """
    with open_store() as store:
        found = sorted(store.rows(JOBROOM), key=lambda r: r["uid"])
        chosen = stored_options(store)
    return {"month": found[0]["month"] if found else "", "options": chosen, "entries": [
        {**{k: v for k, v in r.items() if k not in ("month", "application_uid")},
         "uid": r["application_uid"]} for r in found]}
