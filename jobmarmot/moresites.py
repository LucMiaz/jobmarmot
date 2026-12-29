"""
More sites with job posts, which are only read when the user ticks them.

They cover fields that not everybody looks for: the environment, universities, research,
computing and pharma. Their ``robots.txt`` was checked on 26 December 2026, and is read
again by :func:`jobmarmot.webpage.check` before each search.

- :class:`Prospective`, universities whose posts come from the same service as those of
  the federal portal, with their full text.
- :class:`JobBoard`, naturschutz.ch. A script fills its list, but the public interface of
  WordPress returns the posts with their full text.
- :class:`DevJobs`, SwissDevJobs. Its RSS feed stopped in November 2025, so the site map is
  read instead.
- :class:`Listing`, the page with the posts of an employer, read like a page of the user.

Left out on purpose: emplois-environnement.ch, datacareer.ch and the portal of the
University of Lausanne do not allow programs, and Swiss Biotech refuses them.
"""

from __future__ import annotations

import contextlib
import dataclasses
import html
import re
import time
import urllib.parse

from . import sources, webpage
from .i18n import mark, tr
from .models import MAX_LENGTH
from .places import abroad_in, cantons_in, cantons_of
from .posts import Post, Search, Version
from .sources import Confederation, Pages, Say, SourceError, fill_from_posting, job_posting


class Prospective(Confederation):
    """The posts of a university, from the service the federal portal uses.

    Parameters
    ----------
    name : str
        Name for the user.
    medium : int
        Number of its list. It holds the posts of all languages.
    employer : str
        Name of the university, put before the one of the department.
    cantons : list of str
        Codes of the cantons where it is.
    """

    def __init__(self, name: str, medium: int, employer: str, cantons: list[str]):
        self.name, self.employer, self.cantons = name, employer, cantons
        self.MEDIA = {"de": medium}

    def read(self, key: str, _known: dict[str, Post], _search: Search, _say: Say
             ) -> dict[str, Post]:
        """Read every post; see :func:`jobmarmot.sources.read_all`."""
        webpage.check(self.LIST.format(medium=self.MEDIA["de"], lang="de", offset=0))
        posts = {}
        for item in self._items("de"):
            post = Post(f"{key}:{item['viewkey']}", key)
            self._add(post, item, item.get("language") or "")
            parts, version = item.get("szas") or {}, next(iter(post.versions.values()))
            version.company = ", ".join(filter(None, (self.employer, parts.get("sza_department"))))
            # The subject of a research post is often only in its introduction.
            version.description = sources.described(parts, item.get("language") or "",
                                                    "sza_introduction")
            post.cantons, post.abroad = list(self.cantons), False
            posts[post.key] = post
        return posts


class JobBoard:
    """A job board made with WordPress and its extension WP Job Manager.

    Parameters
    ----------
    name : str
        Name for the user.
    site : str
        Address of the site.
    """

    #: Posts in one answer, the most WordPress allows.
    BATCH = 100

    def __init__(self, name: str, site: str):
        self.name, self.site = name, site

    def read(self, key: str, _known: dict[str, Post], _search: Search, _say: Say
             ) -> dict[str, Post]:
        """Read every post; see :func:`jobmarmot.sources.read_all`."""
        posts: dict[str, Post] = {}
        while True:
            # An offset past the end returns an empty list, a page past the end an error.
            url = f"{self.site}/wp-json/wp/v2/job-listings?per_page={self.BATCH}" \
                  f"&offset={len(posts)}"
            webpage.check(url)
            batch, before = sources.read_json(url), len(posts)
            for item in batch:
                post = self._post(key, item)
                posts[post.key] = post
            if len(batch) < self.BATCH or len(posts) == before:
                return posts
            time.sleep(sources.PAUSE)

    @staticmethod
    def _post(key: str, item: dict) -> Post:
        about = item.get("meta") or {}
        about = about if isinstance(about, dict) else {}
        title = " ".join(html.unescape(item["title"]["rendered"]).split())
        text = sources.html_to_text(item["content"]["rendered"])[:MAX_LENGTH["description"]]
        place = html.unescape(about.get("_job_location") or "")
        low, high = sources.workload(title)
        return Post(f"{key}:{item['id']}", key, {"": Version(
            title, html.unescape(about.get("_company_name") or ""), place, item["link"], text,
            text)}, cantons=cantons_of(place), low=low, high=high,
            published=str(item.get("date") or "")[:10])


class DevJobs(Pages):
    """Posts for developers and data scientists, all with their salary."""

    name = mark("Informatique et données (swissdevjobs.ch)")

    LIST = "https://swissdevjobs.ch/sitemap.xml"

    MOST_WANTED = 60
    MOST = 60

    def titles(self) -> dict[str, Post]:
        webpage.check(self.LIST)
        out = {}
        for url, lang, name, day in re.findall(
                r"<loc>\s*(https://swissdevjobs\.ch/(?:(de|fr)/)?jobs/([^/<\s]+))\s*</loc>"
                r"(?:\s*<lastmod>([\d-]{10}))?",
                sources.fetch(self.LIST).decode("utf-8", "replace")):
            # Until its page is read, the title is the address: employer and post.
            title = re.sub(r"-+", " ", urllib.parse.unquote(name)).strip()
            out[url] = Post(name, "", {lang or "en": Version(title, url=url)}, published=day,
                            complete=False)
        if not out:
            raise SourceError(tr("la réponse du site n'est pas comprise"))
        return out

    def complete(self, post: Post, page: str) -> None:
        data = job_posting(page)
        if not data:
            return
        version = next(iter(post.versions.values()))
        fill_from_posting(post, version, data)
        # Everything after the cup is an advertisement for working at home.
        version.title = version.title.partition("🏆")[0].strip()
        place = data.get("jobLocation")
        address = place.get("address") if isinstance(place, dict) else None
        if isinstance(address, dict):
            post.cantons = cantons_of(str(address.get("addressRegion") or "")) or post.cantons


class Listing(webpage.WebPage):
    """The page with the posts of an employer whose site is known.

    Parameters
    ----------
    name : str
        Name for the user.
    urls : str
        Addresses of the list, one for each of its pages.
    link : str
        Pattern of the addresses of its posts; other links are left out.
    cantons : tuple of str
        Codes of the cantons where it has offices, for the posts that do not name one.
    employer : str
        Its name, for the posts that do not hold it.
    """

    def __init__(self, name: str, *urls: str, link: str, cantons: tuple[str, ...] = (),
                 employer: str = ""):
        super().__init__(urls[0], name)
        self.urls, self.link, self.cantons, self.employer = urls, link, cantons, employer

    def titles(self) -> dict[str, Post]:
        out: dict[str, Post] = {}
        self._robots.clear()  # the window may stay open for days
        for n, url in enumerate(self.urls):
            if n:
                time.sleep(self.pause())
            self.url = url
            # A page past the last one is empty. Any other failure must be reported, or else
            # the posts of that page would seem to be closed.
            with contextlib.suppress(webpage.NothingFound):
                out.update({u: p for u, p in super().titles().items()
                            if re.search(self.link, u) and u not in out})
        if not out:
            raise webpage.NothingFound(tr("aucune annonce trouvée sur cette page"))
        for post in out.values():
            place = next(iter(post.versions.values())).location
            post.country = abroad_in(place)
            post.abroad = bool(post.country)
            # An employer with several offices names the one of the post in its list.
            post.cantons = [] if post.abroad else sorted(cantons_in(place)) or list(self.cantons)
            for version in post.versions.values():
                version.company = self.employer
                version.title = re.sub(r"\s*\(\d+\s*[kM]B\)$", "", version.title)
        return out

    def refresh(self, post: Post, listed: Post) -> Post:
        place = next(iter(listed.versions.values())).location
        if not place:
            return post
        versions = {code: dataclasses.replace(v, location=v.location or place)
                    for code, v in post.versions.items()}
        return dataclasses.replace(post, versions=versions, cantons=listed.cantons,
                                   abroad=listed.abroad, country=listed.country or post.country)

    def complete(self, post: Post, page: str) -> None:
        place = next(iter(post.versions.values())).location
        super().complete(post, page)
        for version in post.versions.values():
            version.location = version.location or place
            version.company = version.company or self.employer


def _refline(name: str, number: int, employer: str, cantons: tuple[str, ...] = (),
             lang: str = "en") -> Listing:
    """An employer whose posts are on the service Refline."""
    return Listing(name, f"https://apply.refline.ch/{number}/search.html"
                         f"?form.buttons.listAll=1&lang={lang}",
                   link=rf"/{number}/\d+/", cantons=cantons, employer=employer)


_GENEVA = ("https://jobs.unige.ch/www/wd_portal.search_results?p_web_site_id=1&p_category_id=1"
           "&p_show_results=Y&p_form_type=CHECKBOX&p1=51&p1_val=Any&p2=46&p2_val={kind}"
           "&p_text=&p_save_search=N&p_start={start}&p_order_by=")

#: Fields of the sites, for the user, with the readers by the key kept in the settings.
FIELDS: dict[str, dict[str, Prospective | JobBoard | DevJobs | Listing]] = {
    mark("Environnement"): {
        "naturschutz.ch": JobBoard(mark("Nature et environnement (naturschutz.ch)"),
                                   "https://naturschutz.ch"),
        "pronatura.ch": Listing("Pro Natura (pronatura.ch)", "https://www.pronatura.ch/de/stellen",
                                link=r"/files/.+\.pdf$", employer="Pro Natura"),
        "vogelwarte.ch": Listing(mark("Station ornithologique suisse (vogelwarte.ch)"),
                                 "https://www.vogelwarte.ch/de/wir/mitarbeit/",
                                 link=r"/uploads/.+\.pdf$", cantons=("LU",),
                                 employer="Schweizerische Vogelwarte"),
        "kampajobs.ch": Listing(mark("ONG et associations (kampajobs.ch)"),
                                *("https://www.kampajobs.ch/jobs" + (f"?page={n}" if n else "")
                                  for n in range(9)), link=r"kampajobs\.ch/job/"),
    },
    mark("Recherche"): {
        "wsl.ch": _refline("WSL (wsl.ch)", 273855, "WSL", ("ZH", "GR", "VD", "VS", "TI")),
        "eawag.ch": _refline("Eawag (eawag.ch)", 673277, "Eawag", ("ZH", "LU")),
        "empa.ch": _refline("Empa (empa.ch)", 673276, "Empa", ("ZH", "SG", "BE")),
        "psi.ch": Listing("PSI (psi.ch)", "https://www.psi.ch/en/hr/job-opportunities",
                          link=r"/job-opportunities/\d+", cantons=("AG",),
                          employer="Paul Scherrer Institut"),
        "sib.swiss": Listing(mark("Bio-informatique, SIB (sib.swiss)"),
                             "https://apply.refline.ch/499599/search.html",
                             link=r"/499599/\d+/", employer="SIB"),
    },
    mark("Hautes écoles"): {
        "unibe.ch": Prospective(mark("Université de Berne (unibe.ch)"), 1001892,
                                "Universität Bern", ["BE"]),
        "unibas.ch": Listing(mark("Université de Bâle (unibas.ch)"),
                             "https://jobs.unibas.ch/?lang=de&limit=200&offset=0",
                             link=r"/offene-stellen/.+/", cantons=("BS",),
                             employer="Universität Basel"),
        "uzh.ch": Prospective(mark("Université de Zurich (uzh.ch)"), 1002007,
                              "Universität Zürich", ["ZH"]),
        "ethz.ch": Listing(mark("EPF de Zurich (ethz.ch)"), "https://jobs.ethz.ch/",
                           link=r"/job/view/", cantons=("ZH", "BS"), employer="ETH Zürich"),
        "epfl.ch": Listing("EPFL (epfl.ch)", *(
            f"https://careers.epfl.ch/go/Personnel-Scientifique/504674/{start}"
            for start in ("", "25/", "50/")), link=r"/job/",
            cantons=("VD", "GE", "NE", "VS", "FR"), employer="EPFL"),
        "unige.ch": Listing(mark("Université de Genève (unige.ch)"), *(
            _GENEVA.format(kind=kind, start=start) for kind in (50, 51) for start in (1, 11)),
            link=r"show_job", cantons=("GE",), employer="Université de Genève"),
        "unilu.ch": Listing(mark("Université de Lucerne (unilu.ch)"),
                            "https://www.unilu.ch/universitaet/personal/personaldienst/"
                            "offene-stellen/", link=r"/offene-stellen/.+-\d{5,}/?$",
                            cantons=("LU",), employer="Universität Luzern"),
        "unisg.ch": Listing(mark("Université de Saint-Gall (unisg.ch)"), *(
            f"https://career.hrsuite.unisg.ch/stelle/stellenliste.aspx?page={n}&LCID=1031"
            for n in range(1, 8)), link=r"/stelle/stelle-", cantons=("SG",),
            employer="Universität St. Gallen"),
        "bfh.ch": Listing(mark("Haute école spécialisée bernoise (bfh.ch)"),
                          "https://www.bfh.ch/de/ueber-die-bfh/karriere/jobs/",
                          link=r"jobs\.bfh\.ch/offene-stellen/", cantons=("BE",),
                          employer="Berner Fachhochschule"),
        "fhnw.ch": _refline("FHNW (fhnw.ch)", 655298, "Fachhochschule Nordwestschweiz",
                            ("AG", "BL", "BS", "SO"), "de"),
        "zhaw.ch": Prospective("ZHAW (zhaw.ch)", 1002929, "ZHAW", ["ZH"]),
    },
    mark("Informatique"): {"swissdevjobs.ch": DevJobs()},
    mark("Pharma"): {
        "jobrxiv.org": Listing(mark("Sciences de la vie (jobrxiv.org)"),
                               "https://jobrxiv.org/jobs/life-sciences-jobs-switzerland/",
                               link=r"jobrxiv\.org/job/"),
    },
}

#: The same readers by key alone, in the order of :data:`FIELDS`.
MORE: dict[str, Prospective | JobBoard | DevJobs | Listing] = {
    key: site for sites in FIELDS.values() for key, site in sites.items()}


def chosen(search: Search) -> set[str]:
    """The keys of all sites that are read with these criteria."""
    own = {site["url"] for site in search.sites}
    return ((sources.SOURCES.keys() | own) - set(search.off)) | (MORE.keys() & set(search.on))


def tick(search: Search, keys: set[str]) -> Search:
    """The same criteria, with only the sites *keys* read.

    Sites of :data:`MORE` that are not read are named in neither list, so that a site
    proposed by a later version is not read before the user has ticked it.
    """
    own = {site["url"] for site in search.sites}
    return dataclasses.replace(search, on=sorted(MORE.keys() & keys),
                               off=sorted((sources.SOURCES.keys() | own) - keys))
