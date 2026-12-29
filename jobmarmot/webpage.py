"""
Web pages with job posts that the user adds, without a reader made for their site.

A page is read in this order:

1. If it is an RSS or Atom feed, or names a feed for its jobs, the feed is used.
2. Otherwise its links are taken that look like job posts, either by their address
   ("/stellen/…", "/offres/…", a long number) or by their text ("80 %", "h/f", "…/in").
3. The pages behind these links are opened, first those whose title holds a word of the
   user. Employers that describe their posts for search engines (schema.org) are read
   completely, from others the main text is taken.

This cannot work for pages that a script fills in the browser, which arrive empty. The
user therefore sees what is found before a page is added (:func:`probe`).

The ``robots.txt`` of every site is followed, for the list and for each post, and the
sites in :data:`REFUSED` are never read.
"""

from __future__ import annotations

import collections
import datetime as dt
import html
import re
import urllib.parse
import urllib.robotparser
from dataclasses import dataclass
from html.parser import HTMLParser

from . import sources
from .i18n import tr
from .linkedin import html_to_text
from .models import MAX_LENGTH, canonical_uid, without_icons
from .places import place_among
from .posts import Post, Version
from .sources import (USER_AGENT, Feed, Pages, SourceError, fetch, fill_from_posting, follow,
                      job_posting, parse_feed, workload)

#: Sites that do not want to be read by programs, whatever their robots.txt says.
REFUSED: tuple[str, ...] = ("job-room.ch", "linkedin.com", "indeed.com", "indeed.ch")

#: What the address of a job post usually holds, in the languages of the application.
_JOB_ADDRESS = re.compile(
    r"job|stell|vakan|karrier|ausschreib|inserat|emploi|poste|offre|carri|annonce|recrut"
    r"|vacan|career|position|recruit|lavor|impieg|concors|annunc|\d{5,}", re.I)

#: What the title of a job post often holds: a workload, or both genders.
_JOB_TEXT = re.compile(r"\d{2,3}\s*%|\b[mwfhd]\s*/\s*[mwfhdx]\b|\w[/:*·-]{1,2}(?:in|innen|e|trice)\b",
                       re.I)

#: Links that only say "more"; the title is then the heading above them.
_GENERIC = re.compile(
    r"^(?:mehr|details?|weiter|weiterlesen|ansehen|zum? (?:inserat|stelle)|jetzt bewerben|voir|"
    r"en savoir plus|plus|lire la suite|postuler|consulter|scopri|leggi|di più|dettagli|more|"
    r"read more|learn more|view|apply|apply now|show|pdf)\b.{0,12}$", re.I)

#: What some sites write before every title.
_BEFORE_TITLE = re.compile(r"^(?:détails? du poste|stellendetails?|job details?|"
                           r"dettagli del posto)\s*[-–:]\s*", re.I)

#: Titles of other lists, and of the subscription to new posts.
_A_LIST = re.compile(
    r"^(?:(?:toutes les |nos )?offres d.emplois?|(?:nos )?postes (?:vacants|ouverts)|"
    r"(?:alle |unsere )?(?:offenen? |freien? )?(?:stellen|jobs)(?:angebote|markt)?|"
    r"(?:all |our |open |current )?(?:jobs|positions|vacancies)|(?:tutte le )?offerte di lavoro|"
    r"job-?(?:abo|mail|alert)|subscribe|newsletter|karriere|carrières?|career)\b", re.I)

#: Classes and names of the blocks that hold the menus of a page. Only whole words, since a
#: block around the whole page may be called "nav-open".
_MENU_BLOCK = re.compile(r"(?!has|with|no)[\w-]*(?:nav|navi|navigation|menu|breadcrumbs?|cookies?)",
                         re.I)

#: Places that people share posts to, searches and subscriptions, and files that are not posts.
_NOT_A_POST = re.compile(r"(?:facebook|twitter|x|xing|linkedin|whatsapp|instagram|youtube)\.com"
                         r"|/(?:search|suche|recherche|ricerca)(?:\.\w+)?/?$|job-?(?:mail|abo|alert)"
                         r"|\.(?:jpe?g|png|gif|svg|zip|docx?|xlsx?|ics|mp4)$", re.I)


class NothingFound(SourceError):
    """A page was read but names no job post."""


@dataclass
class Found:
    """What an address holds, shown before it is added.

    Attributes
    ----------
    url : str
        The address to read, which is the one of the feed if the page names one.
    kind : {"feed", "page"}
        How it is read.
    name : str
        Title of the feed or of the page.
    titles : list of str
        Titles of the posts found.
    """

    url: str
    kind: str
    name: str
    titles: list[str]


class _Links(HTMLParser):
    """Collects the links of a page outside its menus, with their title.

    Attributes
    ----------
    links : list of (str, str)
        Address as written, and title.
    feeds : list of (str, str)
        Address and title of the feeds the page names.
    title : str
        Title of the page.
    menu_texts : set of str
        Texts of the links in its menus, which the pages of the posts repeat.
    base : str
        Address the links are relative to, if the page names one.
    beside : list of (int, list of str)
        For each link, the number of its row or card, and the other texts in it and after it.
    """

    #: Parts of a page that only lead around the site.
    MENUS = ("nav", "header", "footer")

    #: What holds one post and its details in a list.
    ROWS = ("tr", "li", "article")

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str]] = []
        self.feeds: list[tuple[str, str]] = []
        self.title = ""
        self.menu_texts: set[str] = set()
        self.base = ""
        self.beside: list[tuple[int, list[str]]] = []
        self._row = 0
        self._menus = 0
        self._block: tuple[str, int] | None = None  # element of a menu, and its depth
        self._href: str | None = None
        self._text: list[str] = []      # of the link
        self._inside: list[str] = []    # of a heading within the link
        self._heading: list[str] = []   # of the last heading
        self._in_heading = self._in_title = False

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        self._row += tag in self.ROWS
        if tag == "article":
            self._heading = []  # a logo before the title must not get the title of the last post
        if self._block and tag == self._block[0]:
            self._block = (tag, self._block[1] + 1)
        elif not self._block and tag in ("div", "ul", "ol", "section", "aside") and any(
                _MENU_BLOCK.fullmatch(name) for name in
                f"{values.get('class') or ''} {values.get('id') or ''}".split()):
            self._block = (tag, 1)
        if tag in self.MENUS:
            self._menus += 1
        elif tag == "a" and values.get("href"):
            self._finish()
            # The site of the canton of Jura adds the number of the post with a script.
            self._href = values["href"] + (values.get("data-href-suffix") or "")
            self._text, self._inside = [], []
        elif tag == "base":
            self.base = values.get("href") or ""
        elif re.fullmatch("h[1-6]", tag):
            self._in_heading, self._heading = True, []
        elif tag == "title":
            self._in_title = True
        elif tag == "link" and re.search(r"rss|atom", values.get("type") or "") \
                and values.get("href"):
            self.feeds.append((values["href"], values.get("title") or ""))
        elif self._href is not None:
            self._text.append("\n")  # cards hold the title, the place and the date

    def handle_endtag(self, tag):
        self._row += tag in self.ROWS
        if self._block and tag == self._block[0]:
            self._block = (tag, self._block[1] - 1) if self._block[1] > 1 else None
        if tag in self.MENUS:
            self._menus = max(0, self._menus - 1)
        elif tag == "a":
            self._finish()
        elif re.fullmatch("h[1-6]", tag):
            self._in_heading = False
        elif tag == "title":
            self._in_title = False
        elif self._href is not None:
            self._text.append("\n")

    def handle_data(self, data):
        data = without_icons(data)  # an arrow before a title would be taken for it
        if self._in_title:
            self.title += data
        if self._in_heading:
            self._heading.append(data)
            if self._href is not None:
                self._inside.append(data)
        elif self._href is not None:
            self._text.append(data)
        elif data.strip() and self.beside and self.beside[-1][0] == self._row \
                and not self._menus and not self._block:
            self.beside[-1][1].append(" ".join(data.split()))

    def _finish(self):
        if self._href is None:
            return
        href, self._href = self._href, None
        if self._menus or self._block:
            self.menu_texts.add(" ".join("".join(self._text).split()))
            return
        lines = [" ".join(t.split()) for t in "".join(self._text).split("\n")]
        text = " ".join("".join(self._inside).split()) or next((t for t in lines if t), "")
        if not text or _GENERIC.match(text):
            text = " ".join("".join(self._heading).split())
        if text:
            self.links.append((href, _BEFORE_TITLE.sub("", text)))
            self.beside.append((self._row, [t for t in lines if t and t != text]))


class WebPage(Pages):
    """The posts a web page links to.

    Parameters
    ----------
    url : str
        Address of the page with the list.
    name : str, optional
        Name for the user; the site by default.
    """

    #: Fewer than for a known site, since it is not known what the links lead to.
    MOST_WANTED = 40
    MOST = 40

    def __init__(self, url: str, name: str = ""):
        self.url = url
        self.name = name or urllib.parse.urlsplit(url).hostname or url
        self._robots: dict[str, urllib.robotparser.RobotFileParser] = {}
        self._menu_texts: set[str] = set()

    def pause(self) -> float:
        """The pause the site asks for in its robots.txt, or else the usual one."""
        parts = urllib.parse.urlsplit(self.url)
        rules = self._robots.get(f"{parts.scheme}://{parts.netloc}")
        asked = rules.crawl_delay(USER_AGENT) if rules else None
        return max(sources.PAUSE, min(float(asked or 0), 30))

    def titles(self) -> dict[str, Post]:
        check(self.url, self._robots)
        data, url = follow(self.url)
        check(url, self._robots)
        parser = _parsed(decode(data))
        self._menu_texts = parser.menu_texts
        posts = links_of(parser, url)
        if not posts:
            raise NothingFound(tr("aucune annonce trouvée sur cette page"))
        return posts

    def open(self, url: str) -> str:
        """Read a page if the site allows it."""
        check(url, self._robots)
        return decode(fetch(url))

    def complete(self, post: Post, page: str) -> None:
        if page.startswith("%PDF"):
            return  # only its title is known
        data, version = job_posting(page), next(iter(post.versions.values()))
        if data:
            fill_from_posting(post, version, data)
        else:
            # A word in the menu of the site would otherwise bring every post of it.
            text = "\n".join(line for line in main_text(page).splitlines()
                             if not line.strip() or line.strip(" •-") not in self._menu_texts)
            version.text = version.description = \
                re.sub(r"\n{3,}", "\n\n", text).strip()[:MAX_LENGTH["description"]]

    def read(self, key, known, search, say):
        posts = super().read(key, known, search, say)
        for post in posts.values():
            # Most pages give no date. The day the post was first seen sorts it.
            before = known.get(post.key)
            post.published = post.published or (before.published if before else "") \
                or dt.date.today().isoformat()
        return posts


def _parsed(page: str) -> _Links:
    parser = _Links()
    parser.feed(page)
    parser.close()
    return parser


def links_of(page: str | _Links, base: str) -> dict[str, Post]:
    """The links of a page that look like job posts.

    Parameters
    ----------
    page : str
        HTML of the page.
    base : str
        Its address, for the links relative to it.

    Returns
    -------
    dict of str to Post
        Posts without text by their address, in the order of the page.
    """
    parser = _parsed(page) if isinstance(page, str) else page
    out: dict[str, Post] = {}
    here = canonical_uid(base)
    root = urllib.parse.urlsplit(base)
    folder = root.path.rstrip("/")
    if "." in folder.rpartition("/")[2]:  # "/jobs/list.html" lists what is in "/jobs"
        folder = folder.rpartition("/")[0]
    base = urllib.parse.urljoin(base, parser.base)
    urls = [urllib.parse.urldefrag(urllib.parse.urljoin(base, href.strip()))[0]
            for href, _ in parser.links]
    for url, (_, title) in zip(urls, parser.links):
        parts = urllib.parse.urlsplit(url)
        uid = canonical_uid(url)
        if parts.scheme not in ("http", "https") or uid == here or len(title) < 4 \
                or _NOT_A_POST.search(parts.netloc + parts.path):
            continue
        looks_like = bool(_JOB_TEXT.search(title))
        if not looks_like:
            rest, below = parts.path, False
            if parts.netloc == root.netloc:
                below = bool(folder) and rest.startswith(folder + "/")
                # What the address shares with the one of the list says nothing: a list in
                # "/jobs/" would make every link beside it look like a post.
                rest = _beyond(rest, folder)
            if _A_LIST.match(title) or not (_JOB_ADDRESS.search(rest + "?" + parts.query)
                                            or (below and "/" in rest and re.search(r"\d", rest))
                                            or (below and root.path.rstrip("/") == folder)):
                continue
        low, high = workload(title)
        out.setdefault(url, Post(uid, "", {"": Version(title[:200], url=url)}, low=low, high=high,
                                 complete=False))
    details: dict[str, list[str]] = {}
    last = "", -1  # address of the last post, and its row
    for url, (row, texts) in zip(urls, parser.beside):
        if url in out:
            last = url, row
        # Another link in the row, such as the one of the employer, may come before the place.
        if last[1] == row:
            details.setdefault(last[0], []).extend(texts)
    for url, post in out.items():
        next(iter(post.versions.values())).location = place_among(details[url])
    # The posts of a list have addresses of the same form. Where such a form shows, a link
    # that is alone with its own leads elsewhere, unless its title is clearly one of a post.
    forms = {url: _form(url) for url in out}
    count = collections.Counter(forms.values())
    if max(count.values(), default=0) >= 3:
        out = {url: post for url, post in out.items() if count[forms[url]] > 1
               or _JOB_TEXT.search(next(iter(post.versions.values())).title)}
    return out


def _beyond(path: str, folder: str) -> str:
    """What is left of a path without the folders it shares with another one.

    Examples
    --------
    >>> _beyond("/de/jobs/12/pub", "/de/jobs"), _beyond("/de/team", "/de/jobs")
    ('12/pub', 'team')
    """
    names, shared = path.strip("/").split("/"), folder.strip("/").split("/")
    while names and shared and names[0] == shared[0]:
        del names[0], shared[0]
    return "/".join(names)


def _form(url: str) -> tuple[str, str]:
    """The site and the folder of an address, with the same sign for every number.

    Examples
    --------
    >>> _form("https://ats.example/67/1417/pub/index.html")
    ('ats.example', '/#/#/pub')
    """
    parts = urllib.parse.urlsplit(url)
    return parts.netloc, re.sub(r"\d+", "#", parts.path.rstrip("/").rpartition("/")[0])


def main_text(page: str) -> str:
    """The text of a page without its menus."""
    page = re.sub(r"(?is)<(script|style|nav|header|footer|form|noscript)\b.*?</\1>", " ", page)
    main = re.search(r"(?is)<(main|article)\b[^>]*>(.*)</\1>", page) \
        or re.search(r"(?is)<(body)\b[^>]*>(.*)</\1>", page)
    return html_to_text(main[2] if main else page)


def decode(data: bytes) -> str:
    """The text of a page, in the encoding it names or else the one it seems to have."""
    named = re.search(rb"charset=[\"']?([\w-]+)", data[:3000])
    for name in (named[1].decode() if named else "utf-8", "utf-8"):
        try:
            return data.decode(name)
        except (LookupError, UnicodeDecodeError):
            continue
    return data.decode("cp1252", "replace")


def check(url: str, cache: dict[str, urllib.robotparser.RobotFileParser] | None = None) -> None:
    """Make sure that a site allows an address to be read by programs.

    Parameters
    ----------
    url : str
        The address.
    cache : dict, optional
        Rules already read, by site; completed by this function.

    Raises
    ------
    SourceError
        If the site does not allow it; the message is for the user.
    """
    parts = urllib.parse.urlsplit(url)
    host = parts.hostname or ""
    if any(host == name or host.endswith("." + name) for name in REFUSED):
        raise SourceError(tr("ce site ne veut pas être lu par un programme. Utilisez l'extension "
                             "du navigateur pour enregistrer ses annonces"))
    site = f"{parts.scheme}://{parts.netloc}"
    cache = {} if cache is None else cache
    if site not in cache:
        rules = cache[site] = urllib.robotparser.RobotFileParser()
        try:
            rules.parse(decode(fetch(site + "/robots.txt")).splitlines())
        except SourceError:
            rules.allow_all = True  # no such file: nothing is forbidden
    if not cache[site].can_fetch(USER_AGENT, url):
        raise SourceError(tr("ce site n'autorise pas les programmes à lire cette page"))


def complete_address(text: str) -> str:
    """An address as typed by the user, with "https://" if it is missing.

    Raises
    ------
    ValueError
        If it cannot be an address; the message is for the user.

    Examples
    --------
    >>> complete_address(" jobs.example.ch/stellen ")
    'https://jobs.example.ch/stellen'
    """
    url = text.strip()
    if url and "://" not in url:
        url = "https://" + url
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in ("http", "https") or "." not in (parts.hostname or "") or " " in url:
        raise ValueError(tr("Indiquez l'adresse complète de la page (https://…)."))
    return url


def probe(url: str) -> Found:
    """Look at an address the user wants to add.

    Parameters
    ----------
    url : str
        A complete address.

    Returns
    -------
    Found
        What would be read there.

    Raises
    ------
    SourceError
        If it cannot be read, or if no job post is found.
    """
    check(url)
    data, url = follow(url)
    check(url)  # it may have led to another site
    if _is_feed(data):
        return _feed(url, data)
    parser = _parsed(decode(data))
    for href, title in parser.feeds:
        # Most feeds of a site are its news.
        if _JOB_ADDRESS.search(href + " " + title):
            address = urllib.parse.urljoin(url, href)
            try:
                check(address)
                data = fetch(address)
            except SourceError:
                continue
            if _is_feed(data):
                return _feed(address, data)
    found = links_of(parser, url)
    if not found:
        raise SourceError(tr(
            "aucune annonce trouvée sur cette page. Elle est peut-être construite par un script, "
            "que JobMarmot ne peut pas lire. Cherchez un flux RSS, ou la page de la liste "
            "elle-même"))
    return Found(url, "page", " ".join(html.unescape(parser.title).split())[:80],
                 [next(iter(p.versions.values())).title for p in found.values()])


def _is_feed(data: bytes) -> bool:
    return bool(re.search(rb"<(?:rss|feed|rdf:RDF)\b", data[:3000]))


def _feed(url: str, data: bytes) -> Found:
    entries = Feed(url).entries("", data)
    title = next((e.text or "" for e in parse_feed(data).iter()
                  if isinstance(e.tag, str) and e.tag.rpartition("}")[2] == "title"), "")
    return Found(url, "feed", " ".join(title.split())[:80],
                 [next(iter(p.versions.values())).title for p in entries])
