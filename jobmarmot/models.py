"""
Data model shared by every part of the application.

Two shapes describe a job application:

- a **record**, a plain ``dict`` with the keys of :data:`RECORD_FIELDS`. This
  is what the Firefox extension sends and what the storage back ends keep.
  Dates are ISO strings (``"2026-12-04"``), empty values are ``""``.
- an :class:`Application`, one row of the Excel workbook, with the values the
  ORP form 716.007 f needs (French vocabulary, ``datetime.date`` dates).

:func:`record_to_application` converts the first into the second, and
:func:`application_to_record` the second into the first. The identity
of a job post is its *uid* (:func:`canonical_uid`): ``li:<number>`` on
LinkedIn, ``url:<address without tracking parameters>`` elsewhere. The
extension computes the same uid in ``extension/lib/model.js``, and
``tests/uid_cases.json`` checks both implementations.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit

from . import addresses
from .i18n import tr
from .letters import is_junk_location

# ── Records (extension and storage) ───────────────────────────────────

#: Name shown in titles and messages.
APP_NAME = "JobMarmot"

#: Keys of a record, in the order of the CSV and database columns. ``location`` is the address in
#: one line, also held by the fields after it (:mod:`jobmarmot.addresses`). ``url`` is where the
#: post was saved, often a job site; ``post_url`` the same post at the employer, if known.
RECORD_FIELDS: tuple[str, ...] = (
    "uid", "status", "title", "company", "location", *addresses.PARTS, "contact",
    "contact_info", "rate", "mode", "assigned", "ref", "url", "post_url", "site", "description", "notes",
    "reason", "date_saved", "date_applied", "date_interview", "date_rejected",
    "date_hired", "created_at", "updated_at",
)

#: Record keys holding an ISO date.
DATE_FIELDS: tuple[str, ...] = (
    "date_saved", "date_applied", "date_interview", "date_rejected", "date_hired")

#: Record status -> (French label shown in Excel, "Résultat" box of the form).
#: A withdrawn application has no box of its own; it counts as negative and
#: :func:`record_to_application` writes "Candidature retirée" as the reason.
STATUSES: dict[str, tuple[str, str]] = {
    "saved": ("enregistrée", "en suspens"),
    "applied": ("postulée", "en suspens"),
    "interview": ("entretien", "entretien"),
    "hired": ("engagement", "engagement"),
    "rejected": ("refusée", "négatif"),
    "withdrawn": ("retirée", "négatif"),
}

#: Reason written on the form for a withdrawn application, unless there is another.
WITHDRAWN_REASON = "Candidature retirée"

#: Longest value kept per field, in characters. The description is capped by
#: Excel (32 767 characters per cell); the others are far above real values
#: and only stop a broken page from filling the database.
MAX_LENGTH: dict[str, int] = {"description": 32000, "notes": 8000, "url": 4000, "post_url": 4000}
DEFAULT_MAX_LENGTH: int = 1000

#: Names of icons. Many sites draw their arrows and symbols with a font (Material Icons) that
#: replaces such a word by a picture; read as text, the word stays. Only names that no
#: sentence holds. Also used by the extension, so only what JavaScript understands too.
ICONS: str = (
    r"\b(?:(?:chevron|arrow|keyboard|expand|unfold|navigate|open_in|subdirectory_arrow|"
    r"check_box|check_circle|radio_button|calendar|location|bookmark|favorite|star|help|info|"
    r"error|add|remove|file|cloud|account|content|picture_as|more|first|last|zoom)"
    r"_(?:left|right|up|down|back|forward|upward|downward|drop|double|arrow|more|less|before|"
    r"next|new|full|browser|outline|outlined|blank|checked|unchecked|border|half|today|month|on|"
    r"off|circle|download|upload|copy|pdf|vert|horiz|page|in|out|ios|all|return|tab)"
    r"(?:_(?:left|right|up|down|ios|new|outline|outlined|circle|blank|checked|unchecked|alt))*|"
    r"access_time|date_range|work_outline|mail_outline|person_outline|attach_file|home_work|"
    r"arrow_drop_(?:down|up))\b")
_ICONS = re.compile(rf"[ \t]*{ICONS}[ \t]*")

#: Query parameters that describe the visit, not the job post. They are
#: removed from the uid so that the same post opened from a search, an e-mail
#: alert or a shared link is recognised.
TRACKING_PARAMS = re.compile(
    r"^(utm_.*|trk.*|track|tracking.*|refid|ref_?src|src|source|gclid|fbclid|msclkid|"
    r"mc_[ce]id|jobpipeline|sessionid|campaign.*)$", re.I)

#: Longest uid. MariaDB indexes at most 191 utf8mb4 characters in the row
#: formats of older servers, so longer addresses are shortened with a hash.
MAX_UID = 180

# ── Workbook layout ───────────────────────────────────────────────────
SHEET_APPS = "Candidatures"
SHEET_PARAMS = "Paramètres"

# (header, key, width). The key is what the code uses; the header is what the
# user sees. Columns are looked up by header at run time, so the user may
# reorder them or add their own columns without breaking the tool.
COLUMNS = [
    ("Date", "date", 11),
    ("Entreprise", "company", 24),
    ("Adresse / lieu", "address", 22),
    ("Rue", "street", 20),
    ("Numéro", "house_number", 8),
    ("Case postale", "po_box", 9),
    ("NPA", "postcode", 8),
    ("Localité", "town", 16),
    ("Pays", "country", 7),
    ("Personne de contact", "contact", 18),
    ("Téléphone / e-mail", "phone", 18),
    ("Poste", "title", 32),
    ("Activité", "activity", 13),
    ("Taux (%)", "rate", 8),
    ("Assignation ORP", "assigned", 10),
    ("Mode", "mode", 12),
    ("Résultat", "result", 12),
    ("Motif", "reason", 22),
    ("Lien", "url", 30),
    ("Annonce de l'employeur", "post_url", 30),
    ("Description du poste", "description", 50),
    ("Statut", "at_status", 12),
    ("Source", "source", 11),
    ("ID", "uid", 16),
    ("Ajouté le", "added", 11),
    ("Référence annonce", "ref", 16),
    ("Lettre de motivation", "letter", 30),
    ("Entretien le", "interview_date", 11),
    ("Réponse négative le", "rejected_date", 11),
    ("Engagement le", "hired_date", 11),
    ("Notes", "notes", 30),
]
KEY_TO_HEADER = {k: h for h, k, _ in COLUMNS}
HEADER_TO_KEY = {h: k for h, k, _ in COLUMNS}
#: Headers of workbooks made by earlier versions, still recognised.
HEADER_TO_KEY["Statut ApplyTrack"] = "at_status"

#: Attributes of :class:`Application` that hold a date.
APP_DATES: tuple[str, ...] = ("date", "added", "interview_date", "rejected_date", "hired_date")

ACTIVITIES = ["plein temps", "temps partiel"]
MODES = ["électronique", "lettre", "visite", "téléphone"]
RESULTS = ["en suspens", "entretien", "engagement", "négatif"]
YESNO = ["oui", "non"]

# Statuses of other trackers' CSV exports -> the form's "Résultat" boxes.
STATUS_TO_RESULT = {
    **{label: box for label, box in STATUSES.values()},
    "applied": "en suspens",
    "saved": "en suspens",
    "pending": "en suspens",
    "interviewing": "entretien",
    "interview": "entretien",
    "offered": "engagement",
    "offer": "engagement",
    "accepted": "engagement",
    "hired": "engagement",
    "rejected": "négatif",
    "declined": "négatif",
    "ghosted": "en suspens",
}

EXAMPLE_SOURCE = "EXEMPLE"

#: Source of an application typed in the window.
MANUAL_SOURCE = "manuel"
ROWS_PER_FORM = 14  # 8 rows on page 1, 6 on page 2


@dataclass
class Application:
    """One job application, i.e. one row of the workbook."""

    date: dt.date | None = None
    company: str = ""
    address: str = ""
    contact: str = ""
    phone: str = ""
    title: str = ""
    activity: str = ""
    rate: str = ""
    assigned: str = "non"
    mode: str = "électronique"
    result: str = "en suspens"
    reason: str = ""
    url: str = ""
    description: str = ""
    at_status: str = ""
    source: str = ""
    uid: str = ""
    added: dt.date | None = None
    ref: str = ""
    letter: str = ""
    interview_date: dt.date | None = None
    rejected_date: dt.date | None = None
    hired_date: dt.date | None = None
    notes: str = ""
    street: str = ""
    house_number: str = ""
    po_box: str = ""
    postcode: str = ""
    town: str = ""
    country: str = ""
    post_url: str = ""
    row: int | None = field(default=None, compare=False)
    #: Texts for the annex of a document; they are not in the workbook. See :mod:`jobmarmot.dossier`.
    documents: tuple = field(default=(), compare=False, repr=False)

    def __post_init__(self) -> None:
        if self.address and not any(getattr(self, key) for key in addresses.PARTS):
            self.locate(self.address)

    def locate(self, address: str) -> None:
        """Change the address, and the fields that hold its parts."""
        self.address = address
        for key, value in addresses.split(address).items():
            setattr(self, key, value)

    def key(self) -> str:
        """Identity used to avoid importing the same application twice."""
        if self.uid:
            return self.uid
        if self.url:
            return canonical_uid(self.url)
        return "|".join(
            [self.company.strip().lower(), self.title.strip().lower(),
             self.date.isoformat() if self.date else ""])


# ── Small helpers ─────────────────────────────────────────────────────

def without_icons(text: str) -> str:
    """A text without the names of :data:`ICONS`. Lines that held nothing else are removed.

    Examples
    --------
    >>> without_icons("chevron_right\\nIhr Profil chevron_left\\n• Latein")
    'Ihr Profil\\n• Latein'
    """
    if "_" not in text or not _ICONS.search(text):
        return text
    out = []
    for line in text.split("\n"):
        rest = _ICONS.sub(" ", line)
        if rest == line:
            out.append(line)
        elif rest.strip(" \t\r•·-–|"):
            out.append(rest.strip())
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()


def app_dir() -> Path:
    """Folder of the running executable, or of the package when not frozen."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def linkedin_job_id(url: str) -> str:
    """Extract the numeric LinkedIn job id from any LinkedIn job URL.

    Examples
    --------
    >>> linkedin_job_id("https://ch.linkedin.com/jobs/view/graphic-designer-at-x-1234567890?trk=a")
    '1234567890'
    >>> linkedin_job_id("https://example.org/jobs/1234567890")
    ''
    """
    if not url or not re.search(r"(^|\.)linkedin\.com$", urlsplit(url).hostname or ""):
        return ""
    m = re.search(r"(?:currentJobId=|/jobs/view/(?:[^/?#]*?-)?|jobPosting/)(\d{6,})", url)
    return m.group(1) if m else ""


def canonical_uid(url: str) -> str:
    """The identity of a job post, from its address.

    Parameters
    ----------
    url : str
        Address of the post, with or without tracking parameters.

    Returns
    -------
    str
        ``li:<id>`` for a LinkedIn job, else ``url:<host><path>?<query>`` in
        lower-case host, without scheme, ``www.``, fragment, trailing slash
        and the parameters of :data:`TRACKING_PARAMS`. Addresses longer than
        :data:`MAX_UID` end with a SHA-256 prefix. Empty for an empty *url*.

    Examples
    --------
    >>> canonical_uid("https://www.Example.org/job/?id=7&utm_source=mail#top")
    'url:example.org/job?id=7'
    """
    if not url:
        return ""
    job = linkedin_job_id(url)
    if job:
        return f"li:{job}"
    parts = urlsplit(url.strip())
    host = (parts.hostname or "").removeprefix("www.")
    query = sorted((k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
                   if not TRACKING_PARAMS.match(k))
    uid = f"url:{host}{parts.path.rstrip('/')}" + (f"?{urlencode(query)}" if query else "")
    # Single-page sites keep the job id after "#/"; a plain "#top" does not count.
    if parts.fragment.startswith(("/", "!")):
        uid += "#" + parts.fragment
    if len(uid) > MAX_UID:
        uid = uid[:MAX_UID - 17] + "~" + hashlib.sha256(uid.encode("utf-8")).hexdigest()[:16]
    return uid


def parse_date(value) -> dt.date | None:
    """Accept dates, ISO strings, Swiss dd.mm.yyyy, US m/d/yyyy or epoch ms/s."""
    if value is None or value == "":
        return None
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    if isinstance(value, (int, float)):
        # Epoch in ms (JS Date.now()) or s; anything else is not a date.
        if value > 1e11:
            return dt.datetime.fromtimestamp(value / 1000).date()
        if value > 1e8:
            return dt.datetime.fromtimestamp(value).date()
        return None
    s = str(value).strip()
    if re.fullmatch(r"\d{10,13}", s):
        return parse_date(int(s))
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).date()
    except ValueError:
        pass
    first = s.split(" ")[0].rstrip(",")
    for fmt in ("%d.%m.%Y", "%d/%m/%Y", "%m/%d/%Y", "%Y-%m-%d", "%d.%m.%y",
                "%b %d, %Y", "%d %b %Y", "%B %d, %Y"):
        for cand in (s, first):
            try:
                return dt.datetime.strptime(cand, fmt).date()
            except ValueError:
                continue
    m = re.match(r"\w{3} (\w{3} \d{1,2} \d{4})", s)  # JS Date.toString()
    if m:
        try:
            return dt.datetime.strptime(m.group(1), "%b %d %Y").date()
        except ValueError:
            pass
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        return dt.date(*map(int, m.groups()))
    return None


def normalise_result(status: str) -> str:
    """Map a tracker's status, or free text, to one of :data:`RESULTS`."""
    s = (status or "").strip().lower()
    if s in RESULTS:
        return s
    return STATUS_TO_RESULT.get(s, "en suspens")


def guess_activity(text: str) -> tuple[str, str]:
    """Guess full/part time and the rate from a title or description.

    Swiss offers usually state the workload as '80 %', '80-100%' or
    '50 – 80 %'. A range ending below 100 % is part time.
    """
    text = text or ""
    # Look in the title (first line) first, then near workload keywords.
    title = text.split("\n", 1)[0]
    near = " ".join(re.findall(r"(?:taux|pensum|workload|taux d'activité|beschäftigungsgrad)[^\n]{0,40}",
                               text, re.I))
    for chunk in (title, near):
        m = re.search(r"(\d{2,3})\s*%?\s*(?:-|–|à|bis|to)\s*(\d{2,3})\s*%", chunk)
        if m:
            lo, hi = int(m.group(1)), int(m.group(2))
            if 10 <= lo <= hi <= 100:
                return ("plein temps" if hi == 100 else "temps partiel"), f"{lo}-{hi}"
        m = re.search(r"(\d{2,3})\s*%", chunk)
        if m and 10 <= int(m.group(1)) <= 100:
            n = int(m.group(1))
            return ("plein temps" if n == 100 else "temps partiel"), str(n)
    if re.search(r"part[- ]time|temps partiel|teilzeit", text, re.I):
        return "temps partiel", ""
    if re.search(r"full[- ]time|plein temps|vollzeit", text, re.I):
        return "plein temps", "100"
    return "", ""


# ── Records ───────────────────────────────────────────────────────────

def clean_record(raw: dict) -> dict[str, str]:
    """Validate a record received from the extension or read from a file.

    Unknown keys are dropped, texts are stripped and capped, dates become ISO
    strings, an unknown status becomes ``"applied"`` when there is an
    application date and ``"saved"`` otherwise. Only the keys present in
    *raw* are returned, so a partial record updates only what it holds.

    Parameters
    ----------
    raw : dict
        Keys from :data:`RECORD_FIELDS`; values of any JSON type.

    Returns
    -------
    dict of str to str
        The clean record. ``uid`` is always set.

    Raises
    ------
    ValueError
        If the record has neither ``uid`` nor ``url``, or a date is invalid.

    Examples
    --------
    >>> clean_record({"url": "https://example.org/a", "date_applied": "4.12.2026"})["date_applied"]
    '2026-12-04'
    """
    rec: dict[str, str] = {}
    for key in RECORD_FIELDS:
        if key not in raw:
            continue
        value = raw[key]
        text = "" if value is None else str(value).replace("\x00", "").strip()
        if key in DATE_FIELDS and text:
            day = parse_date(value if isinstance(value, dt.date) else text)
            if day is None:
                raise ValueError(
                    tr("{key}: « {text} » n'est pas une date").format(key=key, text=text[:40])
                )
            text = day.isoformat()
        elif key in ("title", "description"):
            text = without_icons(text)
        rec[key] = text[:MAX_LENGTH.get(key, DEFAULT_MAX_LENGTH)]
    if not rec.get("uid"):
        rec["uid"] = canonical_uid(rec.get("url", ""))
    if not rec["uid"]:
        raise ValueError(tr("L'annonce n'a ni identifiant (uid) ni adresse (url)."))
    if "status" in rec and rec["status"] not in STATUSES:
        rec["status"] = "applied" if rec.get("date_applied") else "saved"
    return rec


def record_to_application(rec: dict, source: str = "Extension Firefox") -> Application:
    """Convert a stored record into a workbook row.

    Parameters
    ----------
    rec : dict
        A full record, as returned by a store.
    source : str, default "Extension Firefox"
        Value of the "Source" column.

    Returns
    -------
    Application
        ``date`` is None when the post was saved but not applied to yet.
    """
    get = lambda key: str(rec.get(key) or "")  # noqa: E731 - local shorthand
    activity, rate = guess_activity(get("title") + "\n" + get("description"))
    if get("rate"):
        activity_from_rate, rate_only = guess_activity(get("rate").rstrip(" %") + " %")
        activity, rate = activity_from_rate or activity, rate_only or get("rate")
    label, result = STATUSES.get(get("status"), STATUSES["applied"])
    reason = get("reason") or (WITHDRAWN_REASON if get("status") == "withdrawn" else "")
    junk = is_junk_location(get("location"))
    return Application(
        date=parse_date(get("date_applied")), company=get("company"),
        address="" if junk else get("location"),
        contact=get("contact"), phone=get("contact_info"), title=get("title"),
        activity=activity, rate=rate,
        assigned="oui" if get("assigned").lower() in ("oui", "yes", "true", "1") else "non",
        mode=get("mode") if get("mode") in MODES else "électronique",
        result=result, reason=reason, url=get("url"), description=get("description"),
        at_status=label, source=source, uid=get("uid"), added=parse_date(get("date_saved")),
        ref=get("ref"), interview_date=parse_date(get("date_interview")),
        rejected_date=parse_date(get("date_rejected")),
        hired_date=parse_date(get("date_hired")), notes=get("notes"),
        post_url=get("post_url"), **{key: "" if junk else get(key) for key in addresses.PARTS})


#: Attribute of :class:`Application` -> key of a record, for the values both
#: hold in the same form. ``result`` becomes ``status`` in
#: :func:`application_to_record`; ``activity`` has no key, as it is deduced from
#: the title and the rate.
ATTR_TO_FIELD: dict[str, str] = {
    "date": "date_applied", "company": "company", "address": "location", "contact": "contact",
    "phone": "contact_info", "title": "title", "rate": "rate", "assigned": "assigned",
    "mode": "mode", "reason": "reason", "url": "url", "description": "description",
    "added": "date_saved", "ref": "ref", "interview_date": "date_interview",
    "rejected_date": "date_rejected", "hired_date": "date_hired", "notes": "notes",
    "post_url": "post_url", **{key: key for key in addresses.PARTS},
}


def status_of(app: Application) -> str:
    """The status of a workbook row, one of the keys of :data:`STATUSES`.

    The box "négatif" stands for two statuses. The column "Statut" tells them
    apart, or the reason when the row was typed by hand.

    Examples
    --------
    >>> status_of(Application(result="négatif", reason="Candidature retirée"))
    'withdrawn'
    """
    if app.result == "négatif":
        if app.at_status == STATUSES["rejected"][0]:
            return "rejected"
        withdrawn = "retirée" in (app.at_status, app.reason.rpartition(" ")[2])
        return "withdrawn" if withdrawn else "rejected"
    return {"entretien": "interview", "engagement": "hired"}.get(
        app.result, "applied" if app.date else "saved")


def change_status(app: Application, status: str, day: dt.date | None = None) -> dict[str, object]:
    """What changes in a row when the user gives it another status.

    Parameters
    ----------
    app : Application
        The row; it is not modified.
    status : str
        Key of :data:`STATUSES`.
    day : datetime.date, optional
        Date of a refusal or of a contract that has none yet; today by default.
        An interview gets no date, since it is usually ahead.

    Returns
    -------
    dict of str to object
        New values by attribute. The date of a refusal or of a contract is None
        when it contradicts the new status. "saved" means that the user has not applied yet, so
        it erases every date of the application.

    Examples
    --------
    >>> change_status(Application(), "rejected", dt.date(2026, 12, 8))["rejected_date"]
    datetime.date(2026, 12, 8)
    """
    label, result = STATUSES[status]
    new: dict[str, object] = {"result": result, "at_status": label}
    for key, owner in (("rejected_date", "rejected"), ("hired_date", "hired")):
        new[key] = (getattr(app, key) or day or dt.date.today()) if status == owner else None
    if status == "withdrawn":
        new["reason"] = app.reason or WITHDRAWN_REASON
    elif status == "saved":
        new.update(date=None, interview_date=None, reason="")
    elif app.reason == WITHDRAWN_REASON:
        new["reason"] = ""
    return {key: value for key, value in new.items() if value != getattr(app, key)}


def application_to_record(app: Application) -> dict[str, str]:
    """Convert a workbook row into a record the extension can show.

    Parameters
    ----------
    app : Application
        A row of the workbook.

    Returns
    -------
    dict of str to str
        Every key of :data:`RECORD_FIELDS` except ``uid`` and the two time
        stamps, which the caller and the store set.

    Examples
    --------
    >>> rec = application_to_record(Application(date=dt.date(2026, 12, 4), result="négatif"))
    >>> rec["date_applied"], rec["status"]
    ('2026-12-04', 'rejected')
    """
    rec = {}
    for attr, key in ATTR_TO_FIELD.items():
        value = getattr(app, attr)
        rec[key] = value.isoformat() if isinstance(value, dt.date) else value or ""
    rec["status"] = status_of(app)
    rec["site"] = (urlsplit(app.url).hostname or "").removeprefix("www.") if app.url else ""
    return rec
