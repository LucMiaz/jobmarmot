"""
The post of a job at the employer itself, and its number.

Job sites link to the employer or to the tool of its HR department, often through an address of
their own that counts the clicks. The address there usually holds the number of the post. The
extension has the same rules in ``extension/lib/links.js``; ``tests/link_cases.json`` checks both.
"""

from __future__ import annotations

import re
from urllib.parse import parse_qsl, unquote, urlencode, urlsplit, urlunsplit

from .models import TRACKING_PARAMS

#: Sites that publish the posts of others.
_JOB_BOARDS = re.compile(
    r"(^|\.)(linkedin\.com|indeed\.[a-z.]+|jobup\.ch|jobs\.ch|jobscout24\.ch|alpha\.ch|"
    r"jobagent\.ch|job-room\.ch|jobcloud\.ch|jobwinner\.ch|topjobs\.ch|ictjobs\.ch|"
    r"glassdoor\.[a-z.]+|monster\.[a-z.]+|xing\.com|stepstone\.[a-z.]+|academics\.[a-z]+|"
    r"euraxess\.ec\.europa\.eu|welcometothejungle\.com|talent\.com|jooble\.org|adzuna\.[a-z.]+|"
    r"careerjet\.[a-z]+|experteer\.[a-z]+|efinancialcareers\.[a-z.]+|google\.[a-z.]+)$")

#: Sites a page links to beside the post: networks, applications, help.
_NOT_A_POST = re.compile(
    r"(^|\.)(facebook|instagram|youtube|youtu|twitter|x|tiktok|whatsapp|wa|apple|kununu|wikipedia|"
    r"microsoft|onetrust|cookiebot|licdn)\.(com|be|me|org|net)$")

_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-", re.I)
_NAMED = re.compile(
    r"^(job_?id|gh_jid|career_job_req_id|job_?(req|requisition)(_?id)?|req_?id|requisition_?id|"
    r"vacancy_?(id|no|nr)?|position_?id|stellen_?(id|nr)|offer_?id|offre_?id|job_?(nr|no|ref)|"
    r"ref(erence|erenz|nr|no|_?id)?|jid|yid)$", re.I)
_PLACE = re.compile(r"job|career|karriere|carriere|vacan|stelle|emploi|position|offre|offer|lavor|"
                    r"recruit|posting", re.I)
_FORWARD = ("url", "q", "u", "target", "redirect", "redirectUrl", "externalUrl")
_COUNTERS = re.compile(r"^(gh_src|lever-source.*|jobsource|sid)$", re.I)

_LABELLED = re.compile(
    r"(?:^|[^\w]|_)(?:job[ -]?(?:id|ref(?:erence)?|nr|no|number|code)|"
    r"req(?:uisition)?[ .-]?(?:id|nr|no|number)|n[°o]\.? de r[ée]f[ée]rence|"
    r"r[ée]f[ée]rence(?: (?:de l['’]annonce|du poste|de l['’]offre|interne|number|no|n°))?|"
    r"r[ée]f(?:-?nr)?|referenz(?:-?(?:nummer|nr|code))?|kennziffer|stellen-?(?:nummer|nr|id)|"
    r"vacancy (?:id|no|number)|(?:numero di )?riferimento)(?![^\W\d_])\.?\s*[:#]?\s*"
    r"([A-Z0-9][A-Z0-9_./$-]{2,29})", re.I)


def _split(url: str):
    try:
        parts = urlsplit(url.strip())
    except ValueError:
        return None
    return parts if parts.scheme in ("http", "https") and parts.hostname else None


def is_job_board(url: str) -> bool:
    """Whether an address belongs to a site that publishes the posts of others.

    Examples
    --------
    >>> is_job_board("https://ch.linkedin.com/jobs/view/1"), is_job_board("https://jobs.sbb.ch/1")
    (True, False)
    """
    parts = _split(url)
    return bool(parts and _JOB_BOARDS.search(parts.hostname))


def employer_link(url: str) -> str:
    """The address a job site sends the visitor to, without what counts the clicks.

    Returns
    -------
    str
        "" when the address leads to no other site.

    Examples
    --------
    >>> employer_link("https://www.linkedin.com/safety/go?url=https%3A%2F%2Fexample.org%2Fjobs"
    ...               "%2F7%3Futm_source%3Dli&trk=x")
    'https://example.org/jobs/7'
    """
    parts = _split(url)
    for _ in range(4):
        if not parts or not _JOB_BOARDS.search(parts.hostname):
            break
        query = dict(reversed(parse_qsl(parts.query)))
        parts = _split(next((query[k] for k in _FORWARD
                             if re.match("https?:", query.get(k, ""))), ""))
    if not parts or _JOB_BOARDS.search(parts.hostname) or _NOT_A_POST.search(parts.hostname):
        return ""
    query = parse_qsl(parts.query, keep_blank_values=True)
    kept = [(k, v) for k, v in query if not TRACKING_PARAMS.match(k) and not _COUNTERS.match(k)]
    return urlunsplit(parts._replace(path=parts.path or "/", query=parts.query if kept == query
                                     else urlencode(kept)))


def _plausible(text: str) -> str:
    """A number of a post, or "" for a date, a UUID or anything too short."""
    value = re.sub(r"[./-]+$", "", text)
    if len(value) > 30 or _UUID.match(value) or re.fullmatch(
            r"(19|20)\d\d|\d{1,2}[./-]\d{1,2}([./-]\d{2,4})?|\d{4}-\d\d-\d\d", value):
        return ""
    digits = len(re.sub(r"\D", "", value))
    enough = digits >= (3 if re.search("[A-Z]", value, re.I) else 4)
    return value if enough and re.fullmatch(r"[A-Za-z0-9_.$/-]+", value) else ""


def ref_from_url(url: str) -> tuple[str, float]:
    """The number of a post in its address.

    Returns
    -------
    tuple of (str, float)
        The number, "" if there is none, and how sure it is: 0.85 when the address names it or
        belongs to a known HR tool, 0.6 for a number that merely stands in the path.

    Examples
    --------
    >>> ref_from_url("https://example.wd3.myworkdayjobs.com/de/ext/job/Bern/Texter_R-12345")
    ('R-12345', 0.85)
    """
    parts = _split(url)
    if not parts or _JOB_BOARDS.search(parts.hostname):
        return "", 0.0
    # Single-page sites keep the address of the post after "#".
    inner = urlsplit("https://x/" + re.sub(r"^[!/]*", "", parts.fragment))
    for key, text in parse_qsl(parts.query) + parse_qsl(inner.query):
        if _NAMED.match(key) and _plausible(text):
            return _plausible(text), 0.85
    host, path = parts.hostname, unquote(parts.path + "/" + inner.path)
    if re.search(r"myworkday(jobs|site)\.com$", host):
        known = re.search(r"_([A-Z]{0,4}[-_]?\d{3,}(?:-\d+)?)(?:/|$)", path)
    elif host.endswith("greenhouse.io"):
        known = re.search(r"/jobs/(\d{5,})", path)
    elif host.endswith("smartrecruiters.com"):
        known = re.search(r"/(\d{9,})(?:-|/|$)", path)
    else:
        known = re.search(r"/Vacancies/(\d{2,})/", path, re.I)
    if known:
        return known[1], 0.85
    if _PLACE.search(host + path):
        numbers = [value for part in path.split("/") if not _UUID.match(part)
                   for n in re.findall(r"(?<![\da-f])\d{4,12}(?![\da-f])", part, re.I)
                   if (value := _plausible(n))]
        if numbers:
            return numbers[-1], 0.6
    return "", 0.0


def ref_from_text(text: str) -> str:
    """The number of a post in its text, "" if there is none.

    Examples
    --------
    >>> ref_from_text("Taux 80 %. Stellennummer: 48213"), ref_from_text("Référence 2026")
    ('48213', '')
    """
    federal = re.search(r"JRQ\$?\d{3}-\d{4,6}", text)
    if federal:
        return federal[0]
    return next((value for m in _LABELLED.finditer(text) if (value := _plausible(m[1]))), "")
