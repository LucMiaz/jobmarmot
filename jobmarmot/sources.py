"""
Sites whose job posts are read for the search of new posts.

Only sites that allow it are read: their ``robots.txt`` was checked on 25 December 2026.
Job-Room asks not to read its posts ("Do not crawl Job Adverts"), and LinkedIn and Indeed
forbid it, so they are left out on purpose.

- :class:`Confederation`, the federal portal ``jobs.admin.ch``. It runs on the software
  of Prospective, whose public service returns the posts with their full text. Each
  language of the portal is a list of its own, called *medium*.
- :class:`Railways`, the SBB: one list with the titles, then the page of each post.
- :class:`PublicJobs`, ``publicjobs.ch``: cantons, towns, hospitals, schools and
  utilities. Its site map names every post; the pages are large, so only those with a
  promising title and the latest ones are opened.
- :class:`Feed`, any RSS or Atom feed: myScience, which covers universities and the ETH
  Domain (Eawag, Empa, WSL, PSI), and those added by the user.
- Any page with a list of posts added by the user, see :mod:`jobmarmot.webpage`.
- Sites for some fields only, which the user ticks, see :mod:`jobmarmot.moresites`.

These services are not documented and may change. A site that cannot be read is reported,
its posts of the last time are kept, and the others go on.

The application says who it is (:data:`USER_AGENT`) and pauses between two pages. A site
that refuses it is left alone.
"""

from __future__ import annotations

import contextlib
import dataclasses
import datetime as dt
import gzip
import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections.abc import Callable
from email.utils import parsedate_to_datetime

from . import __version__
from .cantons import CANTONS
from .i18n import mark, tr
from .linkedin import html_to_text
from .models import MAX_LENGTH, canonical_uid, guess_activity, parse_date
from .places import CANTON_NAMES, COUNTRIES, abroad_in, cantons_in, country_of, plain
from .posts import HEADINGS, Post, Search, Version, found_in

#: How the application presents itself, with an address to complain to.
USER_AGENT = f"JobMarmot/{__version__} (+https://github.com/lucmiaz/jobmarmot)"

#: Seconds before a request is given up.
TIMEOUT = 40

#: Seconds between two pages of the same site.
PAUSE = 0.5

#: Seconds spent at most on waiting between the pages of a site that asks for longer pauses.
LONGEST = 120

#: Largest answer accepted, in bytes. The longest list today has 2 MB.
MAX_SIZE = 40_000_000

#: Days a post of a feed is kept after it was published. A feed only names the latest
#: ones, so one that is gone from it is not necessarily closed.
FEED_DAYS = 45

#: Called with a line for the log.
Say = Callable[[str], None]


class SourceError(Exception):
    """A site could not be read; the message is for the user."""


def fetch(url: str) -> bytes:
    """Read an address; see :func:`follow`."""
    return follow(url)[0]


def follow(url: str, accept: str = "") -> tuple[bytes, str]:
    """Read an address, and tell where the site led to.

    Parameters
    ----------
    url : str
        The address.
    accept : str, optional
        The format wanted, for a site that has several.

    Returns
    -------
    data : bytes
        The answer.
    url : str
        The address it comes from, after the redirections.

    Raises
    ------
    SourceError
        If the site does not answer, refuses, or sends too much.
    """
    if not url.lower().startswith(("https://", "http://")):
        raise SourceError(tr("Adresse refusée: {url}").format(url=url))
    request = urllib.request.Request(url, headers={
        "User-Agent": USER_AGENT, "Accept-Encoding": "gzip",
        "Accept-Language": "de-CH,fr-CH;q=0.9,it-CH;q=0.8,en;q=0.7",
        **({"Accept": accept} if accept else {})})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as answer:
            data, url = answer.read(MAX_SIZE + 1), answer.geturl()
            if len(data) <= MAX_SIZE and answer.headers.get("Content-Encoding") == "gzip":
                data = gzip.decompress(data)
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403, 429):
            raise SourceError(tr("le site refuse d'être lu par un programme "
                                 "(réponse {code}). L'extension du navigateur peut enregistrer "
                                 "les annonces que vous y ouvrez").format(code=exc.code)) from exc
        raise SourceError(tr("le site a répondu {code}").format(code=exc.code)) from exc
    except (OSError, EOFError) as exc:
        raise SourceError(tr("le site est inaccessible ({error})").format(error=exc)) from exc
    if len(data) > MAX_SIZE:
        raise SourceError(tr("la réponse est anormalement grande"))
    return data, url


def read_json(url: str, accept: str = ""):
    """Read an address that answers with JSON; see :func:`follow`."""
    try:
        return json.loads(follow(url, accept)[0] if accept else fetch(url))
    except ValueError as exc:
        raise SourceError(tr("la réponse du site n'est pas comprise")) from exc


def _plain(fragment: str) -> str:
    return html_to_text(fragment or "")


def _day(value) -> str:
    """An ISO date, or "" when there is none."""
    day = parse_date(value) if value else None
    return day.isoformat() if day else ""


def workload(text: str) -> tuple[int, int]:
    """The workload written in a text, as (low, high); zeros if there is none.

    Examples
    --------
    >>> workload("Projektleiter/in 60 - 80 %"), workload("50%"), workload("Leitung")
    ((60, 80), (50, 50), (0, 0))
    """
    rate = guess_activity(text)[1]
    if not rate:
        return 0, 0
    low, _, high = rate.partition("-")
    return int(low), int(high or low)


def _codes(text: str) -> list[str]:
    """The codes of cantons in the name of a region.

    Examples
    --------
    >>> _codes("Espace Mittelland (BE, FR, JU, NE, SO)")
    ['BE', 'FR', 'JU', 'NE', 'SO']
    """
    return [code for code in re.findall(r"\b[A-Z]{2}\b", text) if code in CANTONS]


def job_posting(page: str) -> dict:
    """The description of a post that its page holds for search engines.

    Parameters
    ----------
    page : str
        HTML of the page.

    Returns
    -------
    dict
        The ``JobPosting`` of schema.org; empty if the page has none.
    """
    for block in re.findall(r"<script[^>]+application/ld\+json[^>]*>(.*?)</script>", page, re.S):
        try:
            data = json.loads(block, strict=False)  # some hold line breaks in their texts
        except ValueError:
            continue
        items = data if isinstance(data, list) else [data]
        for item in items:
            if not isinstance(item, dict):
                continue
            kind = item.get("@type")
            if kind == "JobPosting" or isinstance(kind, list) and "JobPosting" in kind:
                return item
            if isinstance(item.get("@graph"), list):
                items.extend(item["@graph"])  # looked at next
    return {}


# ── The federal portal ────────────────────────────────────────────────

class Confederation:
    """The posts of the federal administration, with their full text."""

    name = mark("Confédération (jobs.admin.ch)")

    #: Number of the list of each language, as the portal itself calls them.
    MEDIA = {"fr": 1000625, "de": 1000624, "it": 1000626, "en": 1007546}

    LIST = "https://ohws.prospective.ch/public/v1/medium/{medium}/jobs?lang={lang}" \
           "&offset={offset}&limit=500"

    def read(self, key: str, _known: dict[str, Post], _search: Search, _say: Say
             ) -> dict[str, Post]:
        """Read every post; see :func:`read_all`."""
        items = [(lang, item) for lang in self.MEDIA for item in self._items(lang)]
        posts: dict[str, Post] = {}
        for (lang, item), number in zip(items, _numbers(items)):
            post = posts.setdefault(f"{key}:{number}", Post(f"{key}:{number}", key))
            self._add(post, item, item.get("language") or lang)
        return posts

    def _items(self, lang: str) -> list[dict]:
        found: list[dict] = []
        while True:
            answer = read_json(self.LIST.format(medium=self.MEDIA[lang], lang=lang,
                                            offset=len(found)))
            try:
                batch, total = answer["jobs"], int(answer["total"])
            except (KeyError, TypeError, ValueError) as exc:
                raise SourceError(tr("la réponse du site n'est pas comprise")) from exc
            found += batch
            if not batch or len(found) >= total:
                return found
            time.sleep(PAUSE)

    @staticmethod
    def _add(post: Post, item: dict, lang: str) -> None:
        """Complete a post with one of its versions."""
        parts, attributes = item.get("szas") or {}, item.get("attributes") or {}
        text = "\n\n".join(filter(None, (_plain(parts.get("sza_tasks")),
                                         _plain(parts.get("sza_requirements")))))
        # The office is in an attribute whose name ends with a number; without one, the
        # department is the employer.
        units = [v[0] for k, v in sorted(attributes.items(), reverse=True)
                 if k.startswith("verwaltungseinheit") and v]
        post.versions.setdefault(lang, Version(
            title=item.get("title", ""), company=units[0] if units else "",
            location=parts.get("sza_location.city") or ", ".join(attributes.get("arbeitsort", [])),
            url=(item.get("links") or {}).get("directlink", ""), text=text,
            description=described(parts, lang, "sza_company_profil")))
        if len(post.versions) > 1:
            return
        regions = [(region, _codes(region)) for region in attributes.get("region", [])]
        post.cantons = sorted({code for _, codes in regions for code in codes})
        post.abroad = bool(regions) and not post.cantons
        post.low, post.high = (int(parts.get(f"sza_pensum.{x}") or 0) for x in ("min", "max"))
        post.published, post.closes = _day(item.get("start_date")), _day(item.get("end_date"))
        number = _request_number(item)
        # The portal prints the reference with this beginning on every post.
        post.ref = f"JRQ$540-{number}" if number else ""
        contact = parts.get("sza_contact") or ""
        name = re.search(r"<b>(.*?)</b>", contact, re.S)
        post.contact = _plain(name[1]) if name else ""
        post.contact_info = _phone_or_mail(_plain(contact))


def described(parts: dict, lang: str, first: str) -> str:
    """The whole text of a post of Prospective, with a heading before each part.

    Parameters
    ----------
    parts : dict
        The texts of the post, in HTML.
    lang : str
        Language of the headings.
    first : str
        Name of the text that comes before the tasks.
    """
    tasks, profile = HEADINGS.get(lang, HEADINGS["en"])
    out = [_plain(parts.get(first))]
    for heading, name in ((tasks, "sza_tasks"), (profile, "sza_requirements")):
        text = _plain(parts.get(name))
        if text:
            out.append(f"{heading}\n{text}")
    return "\n\n".join(filter(None, out))[:MAX_LENGTH["description"]]


def _request_number(item: dict) -> str:
    link = (item.get("szas") or {}).get("sza_apply_link") or ""
    found = re.search(r"req_id=(\d+)", link)
    return found[1] if found else ""


def _numbers(items: list[tuple[str, dict]]) -> list[str]:
    """An identity for each item that is the same in all languages.

    Most posts have the number of their request. About one in fifteen has none; its
    versions are recognised by what they share, unless several posts share it.
    """
    def shared(item: dict) -> tuple:
        parts = item.get("szas") or {}
        return ("", *(str(x) for x in (item.get("hk_id"), item.get("end_date"),
                                       parts.get("sza_pensum.min"), parts.get("sza_pensum.max"),
                                       parts.get("sza_location.boundingBox"))))

    groups: dict[tuple, list[tuple[str, str]]] = {}
    for lang, item in items:
        number = _request_number(item)
        groups.setdefault((number,) if number else shared(item), []).append((lang, item["viewkey"]))
    same = {}
    for key, members in groups.items():
        alone = len({lang for lang, _ in members}) == len(members)
        for _, viewkey in members:
            # The languages are always read in the same order, so the identity stays.
            same[viewkey] = key[0] or (members[0][1] if alone else viewkey)
    return [same[item["viewkey"]] for _, item in items]


def _phone_or_mail(text: str) -> str:
    """The first phone number and the first e-mail address of a text."""
    phone = re.search(r"(?:\+\s?41|\b0)[\s\d()/]{8,16}\d", text)
    mail = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]*\w", text)
    return ", ".join(" ".join(m[0].split()) for m in (phone, mail) if m)


def fill_from_posting(post: Post, version: Version, data: dict) -> None:
    """Complete a post with what its page holds for search engines.

    Parameters
    ----------
    post : Post
        The post, changed in place.
    version : Version
        The version of the language of the page, changed in place.
    data : dict
        Result of :func:`job_posting`.
    """
    def part(value) -> dict:
        value = value[0] if isinstance(value, list) and value else value
        return value if isinstance(value, dict) else {}

    version.title = " ".join(html.unescape(data.get("title") or version.title).split())
    version.text = version.description = _plain(
        "\n".join(str(data[k]) for k in ("description", "responsibilities", "qualifications")
                  if data.get(k)))[:MAX_LENGTH["description"]]
    version.company = html.unescape(part(data.get("hiringOrganization")).get("name") or "")
    address = part(part(data.get("jobLocation")).get("address"))
    version.location = ", ".join(filter(None, (
        address.get("streetAddress"),
        " ".join(filter(None, (address.get("postalCode"), address.get("addressLocality")))))))
    region = str(address.get("addressRegion") or "")
    country = address.get("addressCountry")
    country = str((country.get("name") if isinstance(country, dict) else country) or "")
    post.country = country_of(country)
    if post.country not in ("", "CH"):
        # The region is no canton, although "BE" may be written there.
        post.abroad, post.cantons = True, []
        version.location = ", ".join(filter(None, (
            version.location, region, COUNTRIES[post.country][0])))
    elif region in CANTONS:
        post.cantons = [region]
    if workload(version.title)[1]:
        post.low, post.high = workload(version.title)
    post.published = _day(data.get("datePosted")) or post.published
    post.closes = _day(data.get("validThrough"))
    contact = part(data.get("applicationContact"))
    post.contact = contact.get("name") or ""
    post.contact_info = ", ".join(filter(None, (contact.get("telephone"), contact.get("email"))))


# ── Sites with a page for each post ───────────────────────────────────

class Pages:
    """What the sites have in common whose posts are read one page after the other."""

    name = ""

    #: Pages opened at most in one search because of their title, and in total.
    MOST_WANTED = 150
    MOST = 200

    def pause(self) -> float:
        """Seconds to wait before each page."""
        return PAUSE

    def titles(self) -> dict[str, Post]:
        """Every post of the site by its address, with what the list says about it."""
        raise NotImplementedError

    def complete(self, post: Post, page: str) -> None:
        """Add what the page of a post says."""
        raise NotImplementedError

    def refresh(self, post: Post, _listed: Post) -> Post:
        """A post whose page was read before, with what the list says about it today."""
        return post

    def open(self, url: str) -> str:
        """Read the page of a post."""
        return fetch(url).decode("utf-8", "replace")

    def read(self, key: str, known: dict[str, Post], search: Search, say: Say
             ) -> dict[str, Post]:
        """Read the list, then the pages not read before; see :func:`read_all`."""
        listed = self.titles()
        done = {v.url: post for post in known.values() for v in post.versions.values()
                if post.complete}
        # Versions already merged stay together, as long as one of them is listed.
        posts = {post.key: self.refresh(post, listed[url]) for url, post in done.items()
                 if url in listed}
        todo = [url for url in listed if url not in done]
        wanted = [u for u in todo if found_in(search.words, self._title(listed[u]))]
        rest = [u for u in todo if u not in set(wanted)]
        # The newest posts have the highest numbers, and the lists end or start with them.
        rest.sort(key=lambda u: (listed[u].published, listed[u].key), reverse=True)
        pause = self.pause()
        # A site that asks for long pauses is read over several days.
        most = min(self.MOST, int(LONGEST / pause)) if pause > PAUSE else self.MOST
        chosen = [*wanted[:self.MOST_WANTED], *rest][:most]
        if len(chosen) > 20:
            say(tr("{site}: lecture de {n} annonces…").format(site=tr(self.name), n=len(chosen)))
        failures = 0
        for url in chosen:
            time.sleep(pause)
            try:
                self.complete(listed[url], self.open(url))
                listed[url].complete = True
                failures = 0
            except SourceError:
                failures += 1
                if failures == 5:
                    break  # the site had enough; the others are read next time
        for url in todo:
            post = listed[url]
            post.key = f"{key}:{post.key}"
            post.source = key
            if post.key in posts:  # another language of a post already there
                for lang, version in post.versions.items():
                    posts[post.key].versions.setdefault(lang, version)
            else:
                posts[post.key] = post
        return posts

    @staticmethod
    def _title(post: Post) -> str:
        return next(iter(post.versions.values())).title


class Railways(Pages):
    """The posts of the Swiss Federal Railways."""

    name = mark("CFF (jobs.sbb.ch)")

    LIST = "https://company.sbb.ch/content/internet/corporate/de/jobs-karriere/jobs/job-suche/" \
           "jcr:content/parmain/jobfilter.results.json"

    def titles(self) -> dict[str, Post]:
        out = {}
        for item in read_json(self.LIST):
            try:
                attributes, url = item["attributes"], item["links"]["directlink"]
                rates = re.findall(r"\d+", " ".join(attributes.get("160", [])))
                regions = attributes.get("110", [])
                out[url] = Post(
                    item["viewkey"], "", {"": Version(
                        item["title"], "SBB CFF FFS", ", ".join(attributes.get("100", [])), url)},
                    cantons=sorted({c for r in regions for c in _codes(r)}),
                    abroad=attributes.get("65", ["Schweiz"]) != ["Schweiz"],
                    low=int(rates[0]) if rates else 0, high=int(rates[-1]) if rates else 0,
                    published=_day(item.get("start_date")), closes=_day(item.get("end_date")),
                    complete=False)
            except (KeyError, TypeError) as exc:
                raise SourceError(tr("la réponse du site n'est pas comprise")) from exc
        return out

    def complete(self, post: Post, page: str) -> None:
        data = job_posting(page)
        version = post.versions.pop("")
        version.text = "\n\n".join(filter(None, (_plain(data.get("responsibilities", "")),
                                                 _plain(data.get("qualifications", "")))))
        version.description = _plain(data.get("description", ""))[:MAX_LENGTH["description"]]
        lang = re.search(r'<html[^>]+lang="(\w\w)', page)
        post.versions[lang[1] if lang else ""] = version
        # The versions of a post in other languages have the same number.
        number = re.search(r"Job ID (\d+)(.{0,200})", page, re.S)
        if number:
            post.key = post.ref = number[1]
            lines = [line for line in _plain(number[2].partition("<a")[0]).splitlines() if line]
            post.contact = lines[0].split(",")[0] if lines else ""
            post.contact_info = _phone_or_mail(" ".join(lines[1:]))


class PublicJobs(Pages):
    """Cantons, towns, hospitals, schools, utilities and foundations."""

    name = mark("Cantons, communes et institutions (publicjobs.ch)")

    LIST = "https://publicjobs.ch/sitemap.xml"

    #: A page has 700 kB, so fewer are opened. New posts are always among the latest.
    MOST_WANTED = 60
    MOST = 60

    def titles(self) -> dict[str, Post]:
        site_map = fetch(self.LIST).decode("utf-8", "replace")
        out = {}
        for url, french, canton, number, name in re.findall(
                r"<loc>\s*(https://publicjobs\.ch/(fr/)?jobs/([^/<\s]+)/[^/<\s]+/(\d+)-([^/<\s]+))",
                site_map):
            rates = re.search(r"-(\d{2,3})(?:-(\d{2,3}))?$", name)
            low, high = (int(rates[1]), int(rates[2] or rates[1])) if rates else (0, 0)
            if not 0 < low <= high <= 100:
                low = high = 0
            title = urllib.parse.unquote(name[:rates.start()] if high else name).replace("-", " ")
            out[url] = Post(number.zfill(9), "", {"fr" if french else "de": Version(
                title[:1].upper() + title[1:], url=url)}, low=low, high=high, complete=False,
                cantons=[CANTON_NAMES[canton]] if canton in CANTON_NAMES else [])
        if not out:
            raise SourceError(tr("la réponse du site n'est pas comprise"))
        return out

    def complete(self, post: Post, page: str) -> None:
        data = job_posting(page)
        if not data:
            return
        fill_from_posting(post, next(iter(post.versions.values())), data)


# ── Feeds ─────────────────────────────────────────────────────────────

class Feed:
    """An RSS or Atom feed.

    Parameters
    ----------
    url : str
        Its address.
    name : str, optional
        Name for the user; the site by default.
    employer_first : bool, default False
        Whether the description starts with the employer, followed by " - ".
    """

    def __init__(self, url: str, name: str = "", employer_first: bool = False):
        self.url, self.employer_first = url, employer_first
        self.name = name or urllib.parse.urlsplit(url).hostname or url

    def read(self, key: str, known: dict[str, Post], _search: Search, _say: Say
             ) -> dict[str, Post]:
        """Read the feed; see :func:`read_all`."""
        limit = (dt.date.today() - dt.timedelta(days=FEED_DAYS)).isoformat()
        # Before 1.13 the place was not kept.
        posts = {k: self._placed(p) for k, p in known.items() if p.published > limit}
        for post in self.entries(key, fetch(self.url)):
            posts[post.key] = post
        return posts

    def entries(self, key: str, data: bytes) -> list[Post]:
        """The posts of a feed.

        Parameters
        ----------
        key : str
            Key of the source, put before the identity of each post.
        data : bytes
            The feed.

        Raises
        ------
        SourceError
            If *data* is not a feed.
        """
        out = []
        for item in parse_feed(data).iter():
            if _tag(item) not in ("item", "entry"):
                continue
            values = {}
            for child in item:
                # Atom has the address in an attribute, RSS in the text.
                values.setdefault(_tag(child), child.get("href") or "".join(child.itertext()))
            title = " ".join(html.unescape(values.get("title", "")).split())
            # myScience writes the date before the title.
            title = re.sub(r"^\d{1,2} \w{3,9} \d{4}\s*-\s*", "", title)
            url = values.get("link", "").strip()
            if not title or not url:
                continue
            url = urllib.parse.urljoin(self.url, url)
            text = _plain(values.get("content") or values.get("encoded")
                          or values.get("summary") or values.get("description") or "")
            low, high = workload(title)
            out.append(self._placed(Post(
                f"{key}:{canonical_uid(url)}", key, {"": Version(
                    title, text.split(" - ")[0] if self.employer_first else "", "", url, text,
                    "" if self.employer_first else text)},
                low=low, high=high, published=_published(values))))
        return out

    def _placed(self, post: Post) -> Post:
        """A post with the place that myScience only names in the address.

        It ends with the employer, then the town unless the employer already names it:
        ``…-berner_fachhochschule_bfh-zollikofen``, ``…-eth_zuerich``.
        """
        version = next(iter(post.versions.values()))
        if not self.employer_first or version.location or post.cantons:
            return post
        address = plain(urllib.parse.unquote(version.url.rstrip("/").rpartition("/")[2]))
        employer = plain(version.company)
        town = address.rpartition(f"-{employer}-")[2] if employer and \
            f"-{employer}-" in address else ""
        country = abroad_in(town)
        cantons = [] if country else sorted(cantons_in(town) or cantons_in(version.company))
        return dataclasses.replace(
            post, cantons=cantons, abroad=bool(country), country=country, versions={
                code: dataclasses.replace(v, location=town.replace("-", " ").title())
                for code, v in post.versions.items()})


def parse_feed(data: bytes) -> ET.Element:
    """The root of a feed, even if it names the wrong encoding.

    The feed of myScience says that it is UTF-8 but is written in Windows-1252, so that a
    strict reader stops at the first accent.

    Raises
    ------
    SourceError
        If *data* is not XML.

    Examples
    --------
    >>> parse_feed('<?xml version="1.0" encoding="UTF-8"?><a>Zürich</a>'.encode("cp1252")).text
    'Zürich'
    """
    try:
        return ET.fromstring(data)
    except ET.ParseError as exc:
        try:
            data.decode("utf-8")
        except UnicodeDecodeError:
            # The encoding named in the first line does not count for a text.
            with contextlib.suppress(ET.ParseError):
                return ET.fromstring(data.decode("cp1252", "replace"))
        raise SourceError(tr("ce n'est pas un flux RSS")) from exc


def _tag(element: ET.Element) -> str:
    """Name of an XML element without its namespace."""
    return element.tag.rpartition("}")[2].lower() if isinstance(element.tag, str) else ""


def _published(values: dict[str, str]) -> str:
    """Date of an entry; today if it has none, so that it is kept for a while."""
    text = (values.get("pubdate") or values.get("published") or values.get("updated")
            or values.get("date") or "").strip()
    try:
        return parsedate_to_datetime(text).date().isoformat()
    except (TypeError, ValueError):
        return _day(text) or dt.date.today().isoformat()


# ── All of them ───────────────────────────────────────────────────────

#: Every site by the key kept in the settings, in the order in which a vacancy found
#: twice is shown: the employer's own site first.
SOURCES: dict[str, Confederation | Pages | Feed] = {
    "jobs.admin.ch": Confederation(),
    "jobs.sbb.ch": Railways(),
    "publicjobs.ch": PublicJobs(),
    "myscience.ch": Feed("https://www.myscience.ch/jobs&mode=rss",
                         mark("Hautes écoles et recherche (myscience.ch)"), employer_first=True),
}


def read_all(known: dict[str, Post], search: Search, say: Say) -> dict[str, Post]:
    """Read every site the user wants.

    Parameters
    ----------
    known : dict of str to Post
        The posts of the last time. Those of a site that cannot be read stay.
    search : Search
        The criteria, which name the sites.
    say : callable
        Receives a line for the log, for each site.

    Returns
    -------
    dict of str to Post
        All posts, by key; *known* is not changed.
    """
    posts: dict[str, Post] = {}
    # Both need this module itself.
    from .moresites import MORE, chosen
    from .webpage import WebPage
    sites = {**SOURCES, **MORE, **{site["url"]: (Feed if site["kind"] == "feed" else WebPage)(
        site["url"], site["name"]) for site in search.sites}}
    wanted = chosen(search)
    for key, site in sites.items():
        before = {k: p for k, p in known.items() if p.source == key}
        if key not in wanted:
            if key not in MORE:  # one of them that is unticked leaves nothing behind
                posts.update(before)
            continue
        try:
            found = site.read(key, before, search, say)
        except SourceError as exc:
            say(tr("{site}: {error}.").format(site=tr(site.name), error=exc))
            found = before
        except (KeyError, TypeError, ValueError, AttributeError, IndexError) as exc:
            # The site changed its format; the other ones must not suffer from it.
            say(tr("{site}: {error}.").format(site=tr(site.name), error=tr(
                "la réponse du site n'est pas comprise") + f" ({type(exc).__name__}: {exc})"))
            found = before
        else:
            say(tr("{site}: {n} annonces.").format(site=tr(site.name), n=len(found)))
        posts.update(found)
    return posts
