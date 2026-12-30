"""
Completing saved applications from the employers' own sites.

A post saved on a job site often lacks its number, the address of the employer or the link to the
post on the employer's site. For each record, :func:`complete` looks

1. in what was saved with it: links and numbers in the text, and the address of another
   application to the same employer in the same town;
2. on the page of the post at the employer or in its HR tool, if the site allows programs to read
   it (:func:`jobmarmot.webpage.check`);
3. for the address of an application, in the registers the user has allowed
   (:mod:`jobmarmot.registers`).

LinkedIn, Indeed and the Job-Room are never read. A record that only has a link there is left for
the user, who opens the post; the extension then completes the record.
"""

from __future__ import annotations

import html
import re
import time
import ipaddress
import socket
import urllib.parse
from collections.abc import Callable, Iterable

from . import addresses, identifiers, letters, linkedin, registers, sources, webpage
from .i18n import mark, tr
from .letters import is_junk_location
from .places import same_town
from .models import RECORD_FIELDS
from .storage import Store

Record = dict[str, str]

#: Names of the fields that can be completed, for the user.
LABELS = {"post_url": mark("lien de l'employeur"), "ref": mark("référence"),
          "location": mark("adresse"), "contact": mark("personne de contact"),
          "contact_info": mark("téléphone ou e-mail"), "description": mark("description")}


def lacking(record: Record) -> bool:
    """Whether something is missing that a page of the employer could give."""
    return not (record["ref"] and record["street"] and record["postcode"] and record["contact"])


def to_open(records: Iterable[Record]) -> list[Record]:
    """The records whose post is only known on a job site, which the user has to open."""
    return [r for r in records if identifiers.is_job_board(r["url"]) and not r["post_url"]]


def _fits(there: dict[str, str], record: Record) -> bool:
    """Whether an address with a street is the one of the record's place of work."""
    if not (there["postcode"] and there["town"] and (there["street"] or there["po_box"])):
        return False
    if record["postcode"] and record["street"]:
        return False  # nothing is missing
    if record["postcode"]:
        return record["postcode"] == there["postcode"]
    # A name that is not known is left alone: another town would be a wrong address.
    return not record["town"] or same_town(record["town"], there["town"])


def from_saved(record: Record, others: Iterable[Record]) -> Record:
    """What the saved data say about a record.

    Parameters
    ----------
    record : dict
        The record.
    others : iterable of dict
        All records; one for the same employer and town may have the address.

    Returns
    -------
    dict of str to str
        The fields to add. None of them had a value, except a place without a street.
    """
    found: Record = {}
    if not record["post_url"] and identifiers.is_job_board(record["url"]):
        links = [identifiers.employer_link(u.rstrip(".,;)")) for u in
                 re.findall(r"https?://[^\s<>\"']+", record["description"])]
        found["post_url"] = next((u for u in links if u and identifiers.ref_from_url(u)[0]), "")
    if not record["ref"]:
        number, sure = identifiers.ref_from_url(
            record["post_url"] or found.get("post_url") or record["url"])
        found["ref"] = (number if sure >= 0.8 else "") or identifiers.ref_from_text(
            record["description"])
    if record["town"]:
        found["location"] = next((o["location"] for o in others if o["uid"] != record["uid"]
                                  and letters.employer_key(o["company"])
                                  == letters.employer_key(record["company"])
                                  and _fits(o, record)), "")
    return {key: value for key, value in found.items() if value}


def from_page(record: Record, page: str) -> Record:
    """What the page of the post at the employer adds to a record.

    Parameters
    ----------
    record : dict
        The record.
    page : str
        HTML of the page.
    """
    def items(value) -> list:
        return value if isinstance(value, list) else [] if value is None else [value]

    def text(value) -> str:
        return " ".join(html.unescape(str(value or "")).split())

    data, found = sources.job_posting(page), {}
    number = data.get("identifier")
    number = text(number.get("value") if isinstance(number, dict) else number)
    # Some sites give a UUID, which nobody would call the number of the post.
    if not record["ref"]:
        found["ref"] = number if re.search(r"\d{3}", number) and len(number) <= 30 else \
            identifiers.ref_from_text(webpage.main_text(page))
    for place in items(data.get("jobLocation")):
        address = place.get("address") if isinstance(place, dict) else None
        if not isinstance(address, dict):
            continue
        country = address.get("addressCountry")
        country = text(country.get("name") if isinstance(country, dict) else country)
        there = {**addresses.split(text(address.get("streetAddress")) + ", 0000 X"),
                 "postcode": text(address.get("postalCode")),
                 "town": text(address.get("addressLocality")),
                 "country": addresses.country_code(country) or "CH"}
        # A company with several places lists them all: the one in the town of the post counts.
        if _fits(there, record) and (record["town"] or len(items(data["jobLocation"])) == 1):
            found["location"] = addresses.compose(there)
            break
    person = next((c for c in items(data.get("applicationContact")) if isinstance(c, dict)), {})
    if not record["contact"]:
        found["contact"] = text(person.get("name"))
    if not record["contact_info"]:
        found["contact_info"] = ", ".join(filter(None, (text(person.get("telephone")),
                                                        text(person.get("email")))))
    if not record["description"]:
        found["description"] = linkedin.html_to_text(html.unescape(str(data.get("description") or "")))
    return {key: value for key, value in found.items() if value}


def _is_public(url: str) -> bool:
    """Whether an address is on the Internet and not, for example, the router at home.

    It comes from a page that anyone may have written.
    """
    try:
        found = socket.getaddrinfo(urllib.parse.urlsplit(url).hostname, None)
    except (OSError, ValueError):
        return True  # unknown here, e.g. behind a proxy; reading it says what is wrong
    return all(ipaddress.ip_address(entry[4][0].partition("%")[0]).is_global for entry in found)


def from_employer(record: Record) -> tuple[Record, str]:
    """What the page of the post at the employer adds to a post being saved.

    Parameters
    ----------
    record : dict
        The record, with the link to the employer in ``post_url``. It need not be saved.

    Returns
    -------
    found : dict of str to str
        The fields to add.
    error : str
        Why the page could not be read, for the user; "" if it was.

    Examples
    --------
    >>> from_employer({"post_url": "https://www.linkedin.com/jobs/view/1"})
    ({}, '')
    """
    record = addresses.completed({key: str(record.get(key) or "") for key in RECORD_FIELDS})
    url = record["post_url"]
    if not url.startswith(("https://", "http://")) or identifiers.is_job_board(url):
        return {}, ""
    try:
        if not _is_public(url):
            raise sources.SourceError(tr("Adresse refusée: {url}").format(url=url))
        webpage.check(url)
        data, where = sources.follow(url)
        if identifiers.is_job_board(where):
            return {}, ""
        webpage.check(where)
    except sources.SourceError as exc:
        return {}, str(exc)
    return ({} if data.startswith(b"%PDF") else from_page(record, webpage.decode(data))), ""


def complete(store: Store, say: Callable[[str], None], lookup: str = "none"
             ) -> tuple[int, list[Record]]:
    """Complete every record that lacks something.

    Parameters
    ----------
    store : Store
        The storage; it is written after each record.
    say : callable
        Receives a line about each record that was completed, or whose page could not be read.
    lookup : str, default "none"
        Which registers to ask, one of :data:`jobmarmot.registers.CHOICES`.

    Returns
    -------
    changed : int
        Number of records completed.
    waiting : list of dict
        Those whose post the user has to open, see :func:`to_open`.

    Raises
    ------
    StoreError
        If the storage cannot be read or written.
    """
    records = {r["uid"]: r for r in store.list()}
    robots: dict = {}
    asked = registers.Registers(lookup, say)
    changed = 0
    for uid, record in records.items():
        if is_junk_location(record["location"]) or not lacking(record):
            continue
        name = f"{record['company'] or '?'} — {record['title']}"
        found = from_saved(record, records.values())
        url = record["post_url"] or found.get("post_url") or record["url"]
        now = {**record, **addresses.settle(record, found)}
        if url.startswith(("https://", "http://")) and not identifiers.is_job_board(url) \
                and lacking(now):
            try:
                webpage.check(url, robots)
                data, where = sources.follow(url)
                webpage.check(where, robots)
                if not data.startswith(b"%PDF"):
                    found.update(from_page(now, webpage.decode(data)))
            except sources.SourceError as exc:
                say(f"{name}: {exc}")
            time.sleep(sources.PAUSE)
        origin = ""
        # Only for what was applied for, so that no more names than needed leave the computer.
        if record["date_applied"] and not found.get("location"):
            line, origin = asked.address(record)
            if line:
                found["location"] = line
        if found:
            records[uid] = store.upsert({"uid": uid, **found})
            changed += 1
            say(tr("{name}: {fields} ajouté(s)").format(name=name, fields=", ".join(
                tr(LABELS[key]) for key in found))
                + (f" ({tr(registers.NAMES[origin])})" if origin else ""))
    return changed, to_open(records.values())
