"""The sites proposed by field are read correctly, and only when they are ticked.

The answers hold invented posts. Their form was taken from the sites on 26 December 2026.
"""

import json
import urllib.robotparser

import pytest

from jobmarmot import moresites, sources, webpage
from jobmarmot.posts import Search

ROBOTS = "User-agent: *\nDisallow: /admin/\n"


@pytest.fixture
def web(monkeypatch):
    """Answers by address; robots.txt allows everything unless a test says otherwise."""
    answers, asked = {}, []

    def fetch(url):
        asked.append(url)
        if url.endswith("/robots.txt"):
            return answers.get(url, ROBOTS).encode()
        if url not in answers:
            raise sources.SourceError(f"404 {url}")
        answer = answers[url]
        return (answer if isinstance(answer, str) else json.dumps(answer)).encode()
    for module in (sources, webpage):
        monkeypatch.setattr(module, "fetch", fetch)
    monkeypatch.setattr(webpage, "follow", lambda url: (fetch(url), url))
    monkeypatch.setattr(sources, "PAUSE", 0)
    answers["asked"] = asked
    return answers


def read(key, known=None, words=("RFID",)):
    """Read one site only."""
    lines = []
    search = moresites.tick(Search(words=list(words)), {key})
    return sources.read_all(known or {}, search, lines.append), lines


def test_no_site_is_read_before_it_is_ticked(web):
    # Settings of version 1.5, which did not know these sites.
    search = Search.from_config({"search": {"words": ["RFID"], "off": list(sources.SOURCES)}})
    assert moresites.chosen(search) == set()
    assert sources.read_all({}, search, print) == {} and not web["asked"]


def test_ticking():
    own = {"url": "https://a.example/jobs", "name": "A", "kind": "page"}
    search = moresites.tick(Search(sites=[own]), {"unibe.ch", "publicjobs.ch"})
    assert search.on == ["unibe.ch"]
    assert "jobs.sbb.ch" in search.off and own["url"] in search.off
    assert moresites.chosen(search) == {"unibe.ch", "publicjobs.ch"}
    assert not set(search.off) & moresites.MORE.keys()


def test_posts_of_an_unticked_site_are_dropped(web):
    web[moresites.MORE["unibe.ch"].LIST.format(medium=1001892, lang="de", offset=0)] = {
        "total": 1, "jobs": [university("a", "Archiv")]}
    found, _ = read("unibe.ch")
    assert len(found) == 1
    assert sources.read_all(found, moresites.tick(Search(), set()), print) == {}


def test_keys_are_unique():
    assert len(moresites.MORE) == sum(map(len, moresites.FIELDS.values()))
    assert not moresites.MORE.keys() & sources.SOURCES.keys()


def university(viewkey, title, lang="de"):
    return {"viewkey": viewkey, "title": title, "language": lang,
            "start_date": "2026-12-20T10:00:00Z", "end_date": "2027-01-20T22:59:59Z",
            "attributes": {"20": ["Fakultät"], "80": ["befristet"]},
            "links": {"directlink": f"https://jobs.example/{viewkey}"},
            "szas": {"sza_pensum.min": "60", "sza_pensum.max": "80", "sza_location.city": "Bern",
                     "sza_department": "Institut für Beispiele",
                     "sza_introduction": "Das Projekt", "sza_tasks": "<ul><li>RFID</li></ul>",
                     "sza_requirements": "<ul><li>Latein</li></ul>"}}


def test_university(web):
    web[moresites.MORE["unibe.ch"].LIST.format(medium=1001892, lang="de", offset=0)] = {
        "total": 2, "jobs": [university("a", "Archiv"), university("b", "Archive", "en")]}
    found, lines = read("unibe.ch")
    assert set(found) == {"unibe.ch:a", "unibe.ch:b"} and "2 annonces" in lines[0]
    post = found["unibe.ch:a"]
    assert (post.cantons, post.low, post.high, post.closes) == (["BE"], 60, 80, "2027-01-20")
    version = post.versions["de"]
    assert version.company == "Universität Bern, Institut für Beispiele"
    assert version.text == "• RFID\n\n• Latein" and version.description.startswith("Das Projekt")
    assert set(found["unibe.ch:b"].versions) == {"en"}


def board_post(number):
    return {"id": number, "date": "2026-12-20T14:00:00", "link": f"https://n.example/{number}",
            "title": {"rendered": "Leitung &#8211; Moor (60-80%)"},
            "content": {"rendered": "<p>Bild &amp; Ton</p>"},
            "meta": {"_company_name": "Muster &amp; Co", "_job_location": "Zürich"}}


def test_job_board_is_read_to_the_end(web, monkeypatch):
    monkeypatch.setattr(moresites.JobBoard, "BATCH", 2)
    base = "https://naturschutz.ch/wp-json/wp/v2/job-listings?per_page=2&offset="
    web[base + "0"], web[base + "2"] = [board_post(1), board_post(2)], [board_post(3)]
    found, _ = read("naturschutz.ch")
    assert set(found) == {"naturschutz.ch:1", "naturschutz.ch:2", "naturschutz.ch:3"}
    post = found["naturschutz.ch:1"]
    version = post.versions[""]
    assert (version.title, version.company) == ("Leitung – Moor (60-80%)", "Muster & Co")
    assert (version.text, post.cantons, post.published) == ("Bild & Ton", ["ZH"], "2026-12-20")
    assert (post.low, post.high) == (60, 80)


def test_developer_jobs(web):
    web[moresites.DevJobs.LIST] = "<urlset>" + "".join(
        f"<url><loc>https://swissdevjobs.ch/{path}</loc><lastmod>2026-12-2{n}T10:00:00Z</lastmod>"
        "</url>" for n, path in enumerate((
            "jobs/all/Bern", "jobs/Muster-AG-Data-Engineer", "de/jobs/Beispiel-Data--Analyst",
            "blog"))) + "</urlset>"
    web["https://swissdevjobs.ch/jobs/Muster-AG-Data-Engineer"] = (
        '<script type="application/ld+json">' + json.dumps({
            "@type": "JobPosting", "title": "Data Engineer Python 🏆 - Home office",
            "description": "<p>RFID</p>", "hiringOrganization": {"name": "Muster AG"},
            "jobLocation": {"address": {"addressLocality": "Muster",
                                        "addressRegion": "Canton Bern"}}}) + "</script>")
    found, _ = read("swissdevjobs.ch")
    assert len(found) == 2
    post = found["swissdevjobs.ch:Muster-AG-Data-Engineer"]
    assert (post.versions["en"].title, post.cantons) == ("Data Engineer Python", ["BE"])
    assert post.complete and post.versions["en"].company == "Muster AG"
    other = found["swissdevjobs.ch:Beispiel-Data--Analyst"]  # its page did not answer
    assert other.versions["de"].title == "Beispiel Data Analyst" and not other.complete


def listing(*numbers):
    return "<main>" + "".join(
        f'<a href="/job/Musterdorf-Post-{n}/{n}55/">Postdoc {n}</a>' for n in numbers) \
        + '<a href="/content/jobs-newsletter/12345">Nos emplois</a></main>'


def test_pages_of_a_list(web):
    first, second, third = moresites.MORE["epfl.ch"].urls
    web[first], web[second], web[third] = listing(1111, 2222), listing(2222, 3333), "<main></main>"
    web["https://careers.epfl.ch/job/Musterdorf-Post-1111/111155/"] = "<main>RFID</main>"
    found, _ = read("epfl.ch")
    assert sorted(next(iter(p.versions.values())).title for p in found.values()) == [
        "Postdoc 1111", "Postdoc 2222", "Postdoc 3333"]
    assert all(p.versions[""].company == "EPFL" and "VD" in p.cantons for p in found.values())
    # A page that fails does not close its posts.
    del web[second]
    again, lines = read("epfl.ch", found)
    assert again == found and "404" in lines[-1]


def test_files_keep_only_their_title(web):
    page = "https://www.pronatura.ch/de/stellen"
    pdf = "https://www.pronatura.ch/sites/pronatura.ch/files/2026-12/Stelle.pdf"
    web[page] = f'<main><a href="{pdf}">Praktikum Moor (80-100%) (452kB)</a></main>'
    web[pdf] = "%PDF-1.7 RFID"
    (post,) = read("pronatura.ch")[0].values()
    version = post.versions[""]
    assert (version.title, version.text) == ("Praktikum Moor (80-100%)", "")
    assert (version.company, post.low, post.high) == ("Pro Natura", 80, 100)


@pytest.mark.parametrize("key", list(moresites.MORE))
def test_robots_are_followed_everywhere(web, key, monkeypatch):
    monkeypatch.setattr(urllib.robotparser.RobotFileParser, "can_fetch", lambda *_: False)
    found, lines = read(key)
    assert not found and "n'autorise pas" in lines[0]
    assert all(url.endswith("/robots.txt") for url in web["asked"])


def test_long_pauses_are_respected(web, monkeypatch):
    slept = []
    monkeypatch.setattr(sources.time, "sleep", slept.append)
    web["https://jobrxiv.org/robots.txt"] = "User-agent: *\nCrawl-delay: 10\n"
    web[moresites.MORE["jobrxiv.org"].url] = "<main>" + "".join(
        f'<a href="/job/post-{n}/">Scientist {n}</a>' for n in range(20)) + "</main>"
    for n in range(20):
        web[f"https://jobrxiv.org/job/post-{n}/"] = "<main>Text</main>"
    found, _ = read("jobrxiv.org")
    # Two minutes at most; the other posts are known by their title until the next day.
    assert len(found) == 20 and sum(p.complete for p in found.values()) == 12
    assert slept == [10] * 12


def card(number, details):
    return f"""<li><a href="/job/view/JOPG_ethz_{number}"><div><h3>Postdoc {number}</h3>
        <div>{details}</div><div>25.12.2026 | Departement Basel, Pflege</div></div></a></li>"""


def test_the_list_names_the_place_of_each_post(web):
    """ETH Zurich has posts in Basel, Lugano and Singapore."""
    web["https://jobs.ethz.ch/"] = "<ul>" + card(1111, "60%, Zurich, fixed-term") + card(
        2222, "100%, Basel, unbefristet") + card(3333, "100%, Singapore, fixed-term") + "</ul>"
    for number in (1111, 2222, 3333):
        web[f"https://jobs.ethz.ch/job/view/JOPG_ethz_{number}"] = "<main>RFID</main>"
    found, _ = read("ethz.ch")
    by_title = {next(iter(p.versions.values())).title: p for p in found.values()}
    assert [(by_title[f"Postdoc {n}"].cantons, by_title[f"Postdoc {n}"].abroad)
            for n in (1111, 2222, 3333)] == [(["ZH"], False), (["BS"], False), ([], True)]
    # Posts read by an older version get their place without opening their page again.
    for post in found.values():
        post.cantons, post.abroad, post.country = ["ZH", "BS"], False, ""
        next(iter(post.versions.values())).location = ""
    web["asked"].clear()
    again, _ = read("ethz.ch", found)
    assert not any("/job/view/" in url for url in web["asked"])
    assert sorted(p.cantons for p in again.values()) == [[], ["BS"], ["ZH"]]
    assert all(p.cantons == ["ZH", "BS"] for p in found.values())


def test_the_place_is_beside_the_link(web):
    row = """<tr><td><a href="https://apply.refline.ch/673276/{n}/pub/1/index.html">Post {n}</a></td>
        <td>100%</td><td>{place}</td><td>23.12.2026</td></tr>"""
    (url,) = moresites.MORE["empa.ch"].urls
    web[url] = "<table>" + row.format(n=1001, place="Dübendorf") + row.format(
        n=1002, place="Thun") + row.format(n=1003, place="") + "</table>"
    found, _ = read("empa.ch")
    assert {next(iter(p.versions.values())).title: p.cantons for p in found.values()} == {
        "Post 1001": ["ZH"], "Post 1002": ["BE"], "Post 1003": ["ZH", "SG", "BE"]}


def test_the_employer_may_be_between_the_title_and_the_place(web):
    article = """<article><a href="/job/{name}"></a><ul><li><a href="/job-bookmarks-anon/1">Job
        merken</a></li></ul><h2><a href="/job/{name}">{name} 80 %</a></h2><span>28.12.2026,</span>
        <a href="/unternehmen/muster-ag">Muster AG</a><div><span>{place}</span></div>
        <div>Führung | Personalwesen</div></article>"""
    web["https://www.kampajobs.ch/jobs"] = article.format(name="leitung", place="Bern") \
        + article.format(name="mandat", place="Schweiz") + article.format(
            name="vorstand", place="Winterthur")
    for n in range(1, 9):
        web[f"https://www.kampajobs.ch/jobs?page={n}"] = "<main></main>"
    found, _ = read("kampajobs.ch")
    assert {next(iter(p.versions.values())).title: p.cantons for p in found.values()} == {
        "leitung 80 %": ["BE"], "mandat 80 %": [], "vorstand 80 %": ["ZH"]}
