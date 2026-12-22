"""
Import of CSV exports from other job trackers (ApplyTrack, Job Tracker…).

Trackers name their columns differently, so each field is looked up through
the aliases of :data:`_FIELD_ALIASES`. Files written by the Firefox extension
or by the CSV back end are not read here: they hold full records and go
through :mod:`jobmarmot.sync` (see :func:`is_records_file`).
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import re
from pathlib import Path

from .letters import is_junk_location
from .models import (Application, canonical_uid, guess_activity, linkedin_job_id,
                     normalise_result, parse_date)

_FIELD_ALIASES = {
    "company": ["company", "companyname", "company_name", "employer", "organization",
                "organisation", "entreprise"],
    "title": ["title", "jobtitle", "job_title", "position", "role", "poste", "jobname"],
    "url": ["url", "link", "joburl", "job_url", "href", "joblink", "lien", "canonicalurl"],
    # The application date comes first; the Job Tracker extension only has
    # "dateSaved" (when the post was saved), used when nothing better exists.
    "date": ["date", "appliedat", "applied_at", "dateapplied", "date_applied",
             "applieddate", "applied_date", "createdat", "created_at", "timestamp",
             "appliedon", "submittedat", "datesaved", "date_saved", "savedat", "saved_at"],
    "status": ["status", "stage", "state", "statut"],
    "location": ["location", "joblocation", "city", "place", "lieu", "adresse", "address"],
    "description": ["description", "jobdescription", "job_description", "desc"],
    "notes": ["notes", "note", "comments", "comment"],
    "id": ["id", "jobid", "job_id", "uid"],
}


def _norm(k: str) -> str:
    return re.sub(r"[^a-z_]", "", k.lower())


def _pick(d: dict, field_name: str):
    lookup = {_norm(k): v for k, v in d.items()}
    for alias in _FIELD_ALIASES[field_name]:
        if alias in lookup and lookup[alias] not in (None, ""):
            return lookup[alias]
    return None


def row_to_application(d: dict, source: str) -> Application:
    """Convert one CSV line of another tracker to an :class:`Application`."""
    title = str(_pick(d, "title") or "").strip()
    status = str(_pick(d, "status") or "").strip()
    desc = str(_pick(d, "description") or "").strip()
    url = str(_pick(d, "url") or "").strip()
    act, rate = guess_activity(title + "\n" + desc)
    rid = str(_pick(d, "id") or "")
    # Trackers number their entries differently at each export, so their own
    # id is the last resort.
    uid = canonical_uid(url) if linkedin_job_id(url) or not rid else f"at:{rid}"
    location = str(_pick(d, "location") or "").strip()
    # Job Tracker sometimes stores another job's title or "See more jobs
    # like this" as the location; an empty cell is better for the form.
    if is_junk_location(location):
        location = ""
    return Application(
        date=parse_date(_pick(d, "date")),
        company=str(_pick(d, "company") or "").strip(),
        address=location,
        title=title,
        activity=act,
        rate=rate,
        url=url,
        description=desc,
        at_status=status,
        result=normalise_result(status),
        reason=str(_pick(d, "notes") or "").strip()[:120] if normalise_result(status) == "négatif" else "",
        source=source,
        uid=uid,
        added=dt.date.today(),
    )


def _decode(path: Path) -> str:
    """The text of a CSV file in UTF-8 (with or without BOM) or cp1252."""
    raw = Path(path).read_bytes()
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")  # never fails: every byte is a character


def is_records_file(path: Path) -> bool:
    """Whether a CSV was written by the extension or by the CSV back end."""
    header = _decode(path).split("\n", 1)[0]
    return "uid" in header and "date_applied" in header


def read_tracker_csv(path: Path) -> list[Application]:
    """Read a CSV export of ApplyTrack or Job Tracker (any reasonable column names).

    Job descriptions span several lines inside quoted fields. Only the csv
    module decides where a record ends: ``str.splitlines`` also splits at
    carriage returns and at U+2028, which occur in pasted descriptions, and
    used to turn one description into several bogus rows.

    Parameters
    ----------
    path : pathlib.Path
        The CSV file. UTF-8 (with or without BOM), cp1252 and latin-1 are tried.

    Returns
    -------
    list of Application
        One per record that has a company or a title. The source is
        "Job Tracker CSV" when the file has Job Tracker's ``dateSaved``
        column, "ApplyTrack CSV" otherwise.
    """
    text = _decode(path)
    # Only the delimiter is guessed, from the header line. csv.Sniffer also
    # guesses quoting from a sample that ends inside a long description,
    # and then splits records at newlines inside quoted fields.
    header = text.split("\n", 1)[0]
    delimiter = max(",;\t", key=header.count) if header else ","
    rows = list(csv.DictReader(io.StringIO(text, newline=""), delimiter=delimiter))
    source = "Job Tracker CSV" if rows and "datesaved" in {_norm(k) for k in rows[0]} \
        else "ApplyTrack CSV"
    return [row_to_application(r, source) for r in rows
            if _pick(r, "company") or _pick(r, "title")]
