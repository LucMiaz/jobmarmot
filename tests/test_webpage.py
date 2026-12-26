"""Pages added by the user: which links are posts, and what sites allow."""

import datetime as dt
import json

import pytest

from jobmarmot import sources, webpage
from jobmarmot.posts import Search

LIST = """<!doctype html><html><head><title>Offene Stellen | Muster AG</title></head><body>
<header><a href="/jobs/ueber-uns">Unsere Jobs</a></header>
<nav><a href="/stellen">Alle Stellen</a></nav>
<main><h1>Offene Stellen</h1>
<a href="/stellen/buchhaendlerin-12"><h3>Buchhändler/in 80%</h3><p>Bern</p><p>1.12.2026</p></a>
<article><h3>Leitung Magazin</h3><p>Olten</p><a href="stellen/leitung-magazin">Mehr erfahren</a>
<a href="stellen/leitung-magazin#top">Details</a></article>
<a href="https://ats.example/673277/1234/pub">Archivar (m/w/d)</a>
<a href="/team">Team</a> <a href="mailto:jobs@muster.example">jobs@muster.example</a>
<a href="https://www.linkedin.com/shareArticle?url=job">Stelle teilen</a>
</main><footer><a href="/jobs/datenschutz">Datenschutz der Stellen</a></footer></body></html>"""

POSTING = """<script type="application/ld+json">""" + json.dumps({
    "@type": "JobPosting", "title": "Buchhändler/in 80%", "description": "<p>RFID im Laden</p>",
    "datePosted": "2026-12-01", "validThrough": "2027-02-01",
    "hiringOrganization": {"name": "Muster AG"},
    "jobLocation": [{"address": {"postalCode": "3000", "addressLocality": "Bern"}}]}) + "</script>"

PLAIN = """<html><body><nav>RFID überall</nav><main><h1>Leitung Magazin</h1>
<p>Sie führen das Magazin.</p></main></body></html>"""


@pytest.fixture
def web(monkeypatch):
    """Answers by address; what is missing gives an error, as robots.txt often does."""
    class Web(dict):
        """The pages; ``moved`` holds the redirections."""
    answers = Web()

    def fetch(url):
        if url not in answers:
            raise sources.SourceError(f"404 {url}")
        answer = answers[url]
        return answer if isinstance(answer, bytes) else answer.encode()
    for module in (sources, webpage):
        monkeypatch.setattr(module, "fetch", fetch)
    monkeypatch.setattr(webpage, "follow", lambda url: (fetch(url), moved.get(url, url)))
    moved = answers.moved = {}
    monkeypatch.setattr(sources, "PAUSE", 0)
    return answers


URL = "https://www.muster.example/stellen"


def test_links_that_look_like_posts():
    found = webpage.links_of(LIST, URL)
    assert {u: next(iter(p.versions.values())).title for u, p in found.items()} == {
        "https://www.muster.example/stellen/buchhaendlerin-12": "Buchhändler/in 80%",
        # "Mehr erfahren" says nothing, so the heading above it is taken.
        "https://www.muster.example/stellen/leitung-magazin": "Leitung Magazin",
        "https://ats.example/673277/1234/pub": "Archivar (m/w/d)"}
    assert found["https://www.muster.example/stellen/buchhaendlerin-12"].high == 80


def titles(page, url):
    return [next(iter(p.versions.values())).title for p in webpage.links_of(page, url).values()]


def test_list_of_an_application_service():
    """Numbers instead of words in the addresses, and links to other lists beside them."""
    base = "https://apply.example/673277/search.html?lang=de"
    page = """<div class="navigation"><a href="/673277/search.html?target=x">Position search</a></div>
        <a href="/673277/search.html?all=1">All positions</a>""" + "".join(
        f'<a href="/673277/{n}/pub/{n % 3}/index.html">{t}</a>' for n, t in
        ((14, "Master thesis on old maps"), (15, "PhD Position: bindings"), (16, "Archivist"),
         (17, "Leitung Magazin 80-100%"))) + """
        <a href="/673277/jobmail.html">Get the jobmail</a>
        <a href="https://apply.example/673276/search.html">Muster AG</a>
        <a href="https://www.other.example/pa/stellenangebote">Other Institute</a>"""
    assert titles(page, base) == ["Master thesis on old maps", "PhD Position: bindings",
                                  "Archivist", "Leitung Magazin 80-100%"]


def test_list_of_an_administration():
    """Menus in ordinary blocks, and the number of the post beside the address."""
    folder = "/fr/Administration/Offres-d-emploi/"
    base = "https://www.canton.example" + folder + "Liste.html"
    page = f"""<div class="span3 subnavigation"><div><ul><li><a href="{folder}Archives.html">
        Archives cantonales</a></li></ul></div></div>
        <div class="nav-open"><a href="/fr/Administration/Offres-d-emploi-Autres/Autres.html">
        Offres d'emploi - Autres</a>
        <a href="/fr/Administration/Formation-continue.html">Formation continue</a>
        <a href="{folder}Offre.html" data-href-suffix="?ID=1">Détails du poste  - Juriste à 60%</a>
        <a href="{folder}Offre.html" data-href-suffix="?ID=2">Détails du poste - Libraire</a></div>"""
    assert titles(page, base) == ["Juriste à 60%", "Libraire"]
    assert list(webpage.links_of(page, base))[1].endswith("/Offre.html?ID=2")


def test_words_of_the_menu_do_not_count(web):
    menu = '<div class="menu"><a href="/rfid">Atelier RFID</a></div>'
    web[URL] = menu + '<a href="/stellen/a-1">Libraire 80%</a>'
    web[URL + "/a-1"] = menu + "<h1>Libraire 80%</h1><p>Vous aimez les livres.</p>"
    (post,) = webpage.WebPage(URL).read(URL, {}, Search(words=["RFID"]), print).values()
    text = next(iter(post.versions.values())).text
    assert "livres" in text and "RFID" not in text


def test_redirections_are_followed(web):
    short = "https://muster.example/jobs"
    web[short] = '<a href="stelle-1">Archivar 80%</a>'
    web.moved[short] = "https://www.muster.example/de/jobs/"
    found = webpage.probe(short)
    assert found.url == "https://www.muster.example/de/jobs/"
    assert "https://www.muster.example/de/jobs/stelle-1" in webpage.WebPage(short).titles()
    web.moved[short] = "https://www.linkedin.com/jobs"
    with pytest.raises(sources.SourceError, match="extension"):
        webpage.probe(short)


def test_posts_of_a_page_are_read(web):
    web[URL] = LIST
    web[URL + "/buchhaendlerin-12"] = POSTING
    web[URL + "/leitung-magazin"] = PLAIN
    search = Search(words=["RFID"], off=list(sources.SOURCES),
                    sites=[{"url": URL, "name": "Muster", "kind": "page"}])
    lines = []
    found = sources.read_all({}, search, lines.append)
    assert lines == ["Muster: 3 annonces."]
    by_title = {next(iter(p.versions.values())).title: p for p in found.values()}
    full = by_title["Buchhändler/in 80%"]
    assert full.versions[""].company == "Muster AG" and full.versions[""].location == "3000 Bern"
    assert (full.published, full.closes) == ("2026-12-01", "2027-02-01")
    plain = by_title["Leitung Magazin"]
    assert "Magazin" in plain.versions[""].text and "überall" not in plain.versions[""].text
    # A page without date is dated by the day it was first seen.
    plain.published = "2026-12-20"
    web.pop(URL + "/leitung-magazin")
    again = sources.read_all(found, search, lines.append)
    assert again[plain.key].published == "2026-12-20"
    assert not by_title["Archivar (m/w/d)"].complete  # its page could not be opened
    assert by_title["Archivar (m/w/d)"].published == dt.date.today().isoformat()


def test_robots_are_followed(web):
    web["https://www.muster.example/robots.txt"] = "User-agent: *\nDisallow: /stellen/leitung"
    web[URL] = LIST
    web[URL + "/leitung-magazin"] = PLAIN
    page = webpage.WebPage(URL)
    found = page.read(URL, {}, Search(words=["Leitung"]), print)
    assert not any(p.complete for p in found.values() if "leitung" in p.key)
    web["https://www.muster.example/robots.txt"] = "User-agent: JobMarmot\nDisallow: /"
    with pytest.raises(sources.SourceError, match="autorise"):
        webpage.probe(URL)


@pytest.mark.parametrize("url", ["https://www.job-room.ch/job-search", "https://ch.linkedin.com/jobs",
                                 "https://ch.indeed.com/jobs?q=x"])
def test_some_sites_are_never_read(web, url):
    web[url] = LIST
    with pytest.raises(sources.SourceError, match="extension"):
        webpage.probe(url)


FEED = """<rss version="2.0"><channel><title>Muster Stellen</title><item><title>Archivar</title>
<link>/stellen/7</link></item></channel></rss>"""


def test_probe_prefers_the_feed_of_the_jobs(web):
    web[URL] = LIST.replace("</head>", """
        <link rel="alternate" type="application/rss+xml" title="News" href="/news.rss">
        <link rel="alternate" type="application/rss+xml" title="Stellen" href="/x.rss"></head>""")
    web["https://www.muster.example/news.rss"] = FEED.replace("Stellen", "News")
    assert webpage.probe(URL).kind == "page"  # the feed of the jobs does not answer
    web["https://www.muster.example/x.rss"] = FEED
    found = webpage.probe(URL)
    assert (found.kind, found.url) == ("feed", "https://www.muster.example/x.rss")
    assert (found.name, found.titles) == ("Muster Stellen", ["Archivar"])
    assert webpage.probe(found.url) == found
    (post,) = sources.Feed(found.url).entries("k", FEED.encode())
    assert post.versions[""].url == "https://www.muster.example/stellen/7"


def test_probe_of_a_page(web):
    web[URL] = LIST
    found = webpage.probe(URL)
    assert (found.kind, found.name, len(found.titles)) == (
        "page", "Offene Stellen | Muster AG", 3)
    web[URL] = '<html><body><div id="app"></div><script src="a.js"></script></body></html>'
    with pytest.raises(sources.SourceError, match="script"):
        webpage.probe(URL)


@pytest.mark.parametrize("data, text", [
    ("<meta charset=iso-8859-1>é".encode("latin-1"), "é"), ("é".encode(), "é"),
    ("é".encode("cp1252"), "é"), (b"<meta charset=unknown>a", "a")])
def test_encodings(data, text):
    assert webpage.decode(data).endswith(text)


@pytest.mark.parametrize("typed", ["", "muster", "ftp://muster.ch/x", "https://muster.ch/a b"])
def test_addresses_that_cannot_be_read(typed):
    with pytest.raises(ValueError, match="complète"):
        webpage.complete_address(typed)
