"""The sites are read correctly, from answers with the form of the real ones.

The answers hold invented posts. Their form was taken from the sites on 25 December 2026.
"""

import datetime as dt
import gzip
import json
import urllib.error

import pytest

from jobmarmot import sources
from jobmarmot.posts import Post, Search, Version


def federal(lang: str, title: str, number: str | None = "99999", **changes) -> dict:
    """A post as Prospective returns it."""
    region = {"de": "Espace Mittelland (BE, FR, JU, NE, SO)", "en": "Abroad"}.get(
        lang, "Espace Mittelland (BE, FR, JU, NE, SO)")
    return {
        "id": "1", "hk_id": "10", "viewkey": f"{lang}-{number or title}", "title": title,
        "language": lang, "start_date": "2026-12-20T10:00:00Z", "end_date": "2027-01-20T22:59:59Z",
        "links": {"directlink": f"https://jobs.example/{lang}/{number or title}"},
        "attributes": {"region": [region], "verwaltungseinheit": ["Departement"],
                       "verwaltungseinheit_1083": [f"Amt {lang}"], "arbeitsort": ["Ittigen"]},
        "szas": {"sza_pensum.min": "60", "sza_pensum.max": "80", "sza_location.city": "Ittigen",
                 "sza_tasks": "<ul><li>Prêt &amp; RFID</li></ul>",
                 "sza_requirements": "<ul><li>Latin</li></ul>",
                 "sza_company_profil": "L&#39;office", "sza_contact":
                 "<b>Claire Dupont-Exemple</b><br/>Cheffe<br/>&#43;41 58 000 00 00",
                 **({"sza_apply_link": f"https://x.example/?a=1&career_job_req_id={number}"}
                    if number else {})}, **changes}


@pytest.fixture
def web(monkeypatch):
    """Answers by a part of the address; also records what was asked for."""
    answers, asked = {}, []

    def fetch(url):
        asked.append(url)
        for part, answer in answers.items():
            if part in url:
                if isinstance(answer, Exception):
                    raise answer
                return answer if isinstance(answer, bytes) else json.dumps(answer).encode()
        raise sources.SourceError("inaccessible")
    monkeypatch.setattr(sources, "fetch", fetch)
    monkeypatch.setattr(sources, "PAUSE", 0)
    answers["asked"] = asked
    return answers


def read(key, web, known=None, words=("RFID",)):
    """Read one site only."""
    lines = []
    off = [k for k in sources.SOURCES if k != key]
    found = sources.read_all(known or {}, Search(words=list(words), off=off), lines.append)
    return found, lines


def medium(*items, total=None):
    return {"total": total or len(items), "jobs": list(items)}


def test_versions_of_a_federal_post_are_one_post(web):
    web["1000625"] = medium(federal("fr", "Spécialiste"), federal("fr", "Sans numéro", None))
    web["1000624"] = medium(federal("de", "Fachperson"), federal("de", "Ohne Nummer", None))
    web["1000626"] = medium(federal("it", "Specialista"))
    web["1007546"] = medium()
    found, lines = read("jobs.admin.ch", web)
    assert "2 annonces" in lines[0]
    post = found["jobs.admin.ch:99999"]
    assert set(post.versions) == {"fr", "de", "it"}
    assert (post.low, post.high, post.ref, post.closes) == (60, 80, "JRQ$540-99999", "2027-01-20")
    assert post.cantons == ["BE", "FR", "JU", "NE", "SO"] and not post.abroad
    assert (post.contact, post.contact_info) == ("Claire Dupont-Exemple", "+41 58 000 00 00")
    version = post.versions["de"]
    assert (version.company, version.text) == ("Amt de", "• Prêt & RFID\n\n• Latin")
    assert version.description.startswith("L'office")
    # Without a number, the versions are put together by what they share.
    (other,) = (p for k, p in found.items() if k != post.key)
    assert set(other.versions) == {"fr", "de"} and other.ref == ""


def test_federal_posts_that_cannot_be_told_apart_stay_separate(web):
    web["1000625"] = medium(federal("fr", "A", None), federal("fr", "B", None))
    web["1000624"] = medium(federal("de", "C", None))
    web["100"] = medium()
    assert len(read("jobs.admin.ch", web)[0]) == 3


def test_long_lists_are_read_to_the_end(web):
    web["1000625/jobs?lang=fr&offset=0"] = medium(federal("fr", "A", "11111"), total=2)
    web["1000625/jobs?lang=fr&offset=1"] = medium(federal("fr", "B", "22222"), total=2)
    web["100"] = medium()
    assert set(read("jobs.admin.ch", web)[0]) == {"jobs.admin.ch:11111", "jobs.admin.ch:22222"}


RAIL_PAGE = """<!doctype html><html lang="{lang}"><script type="application/ld+json">
{{"@type":"JobPosting","responsibilities":"<ul><li>Bibliotheken</li></ul>","qualifications":"Latein",
"description":"<p>Alles</p>"}}</script><div id="details"> <b>Zur Stelle</b><br> Job ID 199999<br><br>
Anna Beispiel, Leiterin <br/>Telefon &#43;41 79 000 00 00 <br><br> <a href="x">x</a></div></html>"""


def rail(viewkey, title):
    return {"viewkey": viewkey, "title": title, "start_date": "2026-12-20T10:00:00Z",
            "end_date": "2027-01-20T22:59:59Z",
            "links": {"directlink": f"https://jobs.sbb.ch/{viewkey}"},
            "attributes": {"110": ["Bern Mittelland (BE/SO/AG)"], "100": ["Olten"],
                           "160": ["60-100%"], "65": ["Schweiz"]}}


def test_railways_are_read_once(web):
    web["results.json"] = [rail("a", "Fachperson Archiv"), rail("b", "Spécialiste archives")]
    web["jobs.sbb.ch/a"] = RAIL_PAGE.format(lang="de").encode()
    web["jobs.sbb.ch/b"] = RAIL_PAGE.format(lang="fr").encode()
    found, _ = read("jobs.sbb.ch", web)
    (post,) = found.values()  # the same number: one post in two languages
    assert post.key == "jobs.sbb.ch:199999" and set(post.versions) == {"de", "fr"}
    assert (post.ref, post.contact, post.contact_info) == (
        "199999", "Anna Beispiel", "+41 79 000 00 00")
    assert post.cantons == ["AG", "BE", "SO"] and (post.low, post.high) == (60, 100)
    assert post.versions["de"].text == "• Bibliotheken\n\nLatein" and post.complete
    web["asked"].clear()
    again, _ = read("jobs.sbb.ch", web, found)
    assert again == found and len(web["asked"]) == 1  # only the list
    # A post that is no longer in the list is closed.
    web["results.json"] = [rail("c", "Autre")]
    web["jobs.sbb.ch/c"] = sources.SourceError("x")
    later, _ = read("jobs.sbb.ch", web, found)
    assert set(later) == {"jobs.sbb.ch:c"} and not later["jobs.sbb.ch:c"].complete


def public_page(title):
    return ("""<script type="application/ld+json">""" + json.dumps({
        "@type": "JobPosting", "title": title, "description": "<p>Bild &amp; Ton</p>",
        "datePosted": "2026-12-20T00:00:00Z", "validThrough": "2027-01-20T00:00:00Z",
        "hiringOrganization": {"name": "Kanton Beispiel"}, "jobLocation": {"address": {
            "streetAddress": "Weg 1", "postalCode": "8500", "addressLocality": "Frauenfeld",
            "addressRegion": "TG"}},
        "applicationContact": {"name": "Anna Beispiel", "email": "a@tg.example"}})
        + "</script>").encode()


@pytest.mark.parametrize("country, region, cantons, abroad, place", [
    ("CH", "BE", ["BE"], False, "Exempleville"),
    ({"@type": "Country", "name": "Switzerland"}, "BE", ["BE"], False, "Exempleville"),
    ("Belgium", "BE", [], True, "Exempleville, BE, Belgique"),
    ("FR", "Alsace", [], True, "Exempleville, Alsace, France"),
    ("?", "BE", ["BE"], False, "Exempleville")])
def test_country_of_a_page(country, region, cantons, abroad, place):
    post = Post("x:1", "https://e.example", {"fr": Version("Chimiste")})
    sources.fill_from_posting(post, post.versions["fr"], {"jobLocation": [{"address": {
        "addressLocality": "Exempleville", "addressRegion": region, "addressCountry": country}}]})
    assert (post.cantons, post.abroad, post.versions["fr"].location) == (cantons, abroad, place)


def test_public_jobs_open_promising_pages_first(web, monkeypatch):
    monkeypatch.setattr(sources.PublicJobs, "MOST", 2)
    urls = [f"https://publicjobs.ch/jobs/zuerich/diverse/{n}-{name}" for n, name in (
        (100001, "fachperson-buecher-60-80"), (100002, "koch"), (100003, "lehrperson-50"))]
    web["sitemap.xml"] = "".join(f"<url><loc>{u}</loc></url>" for u in [
        *urls, "https://publicjobs.ch/blog/x", "https://publicjobs.ch/fr/jobs/vaud/divers/9-chef",
    ]).encode()
    web["100001"] = public_page("Fachperson Bücher (60 - 80 %)")
    web["100003"] = public_page("Lehrperson 50%")
    found, _ = read("publicjobs.ch", web, words=["Bücher"])
    assert len(found) == 4 and len(web["asked"]) == 3  # the list, the match and the latest
    first = found["publicjobs.ch:000100001"]
    assert first.complete and first.cantons == ["TG"] and (first.low, first.high) == (60, 80)
    version = first.versions["de"]
    assert (version.title, version.company) == ("Fachperson Bücher (60 - 80 %)", "Kanton Beispiel")
    assert version.location == "Weg 1, 8500 Frauenfeld" and version.text == "Bild & Ton"
    unread = found["publicjobs.ch:000100002"]
    assert not unread.complete and unread.versions["de"].title == "Koch"
    assert unread.cantons == ["ZH"]
    assert found["publicjobs.ch:000000009"].cantons == ["VD"]


RSS = """<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>t</title><item>
<title>{day}  - Postdoc in library science
80 - 100%</title><description>Exemple Institute - Humanities - Information Science</description>
<pubDate>{date} 19:54:41 GMT</pubDate><link>https://www.myscience.ch/jobs/id1-postdoc</link></item>
</channel></rss>"""

ATOM = """<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Documentaliste</title>
<link href="https://jobs.example.org/7"/><summary type="html">&lt;p&gt;RFID&lt;/p&gt;</summary>
<updated>{date}</updated></entry></feed>"""


def test_feeds_keep_what_they_no_longer_name(web):
    today = dt.date.today()
    web["myscience"] = RSS.format(day="22 Dec 2026",
                                  date=today.strftime("%a, %d %b %Y")).encode()
    old = {}
    for n, days in ((1, 10), (2, 200)):
        day = (today - dt.timedelta(days=days)).isoformat()
        old[f"myscience.ch:{n}"] = Post(f"myscience.ch:{n}", "myscience.ch",
                                        {"": Version("Ancien")}, published=day)
    found, _ = read("myscience.ch", web, old)
    assert "myscience.ch:1" in found and "myscience.ch:2" not in found
    (new,) = (p for k, p in found.items() if k not in old)
    version = new.versions[""]
    assert (version.title, version.company) == (
        "Postdoc in library science 80 - 100%", "Exemple Institute")
    assert (new.low, new.high, new.published) == (80, 100, today.isoformat())


def test_a_feed_that_names_the_wrong_encoding(web):
    """myScience says UTF-8 and sends Windows-1252."""
    web["myscience"] = RSS.format(day="22 Dec 2026", date="Tue, 22 Dec 2026").replace(
        "Exemple Institute", "Universität Zürich").encode("cp1252")
    (post,) = read("myscience.ch", web)[0].values()
    assert post.versions[""].company == "Universität Zürich"


def test_a_feed_of_the_user(web):
    web["jobs.example.org"] = ATOM.format(date=dt.date.today().isoformat()).encode()
    url = "https://jobs.example.org/feed"
    found = sources.read_all({}, Search(off=list(sources.SOURCES), sites=[
        {"url": url, "name": "Muster", "kind": "feed"}]), print)
    (post,) = found.values()
    assert post.source == url and post.versions[""].text == "RFID"
    assert post.versions[""].url == "https://jobs.example.org/7"


@pytest.mark.parametrize("answer", [sources.SourceError("panne"), {"jobs": 3}, [1], b"<html>"])
def test_a_broken_site_does_not_stop_the_others(web, answer):
    web["1000625"] = answer
    web["myscience"] = RSS.format(day="", date="Mon, 21 Dec 2026").encode()
    before = Post("jobs.admin.ch:1", "jobs.admin.ch", {"fr": Version("Avant")})
    lines = []
    found = sources.read_all({before.key: before}, Search(
        words=["x"], off=["jobs.sbb.ch", "publicjobs.ch"]), lines.append)
    assert found[before.key] == before and len(found) == 2
    assert len(lines) == 2 and "Confédération" in lines[0]


class Answer:
    """What urlopen returns."""

    def __init__(self, data, headers):
        self.data, self.headers = data, headers

    def read(self, size):
        return self.data[:size]

    def geturl(self):
        return "https://jobs.example/"

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


def test_requests_are_honest_and_refusals_are_explained(monkeypatch):
    requests = []

    def answer(request, timeout):  # noqa: ARG001 - the signature of urlopen
        requests.append(request)
        return Answer(gzip.compress(b"[1]"), {"Content-Encoding": "gzip"})
    monkeypatch.setattr(sources.urllib.request, "urlopen", answer)
    assert sources.fetch("https://jobs.example/") == b"[1]"
    assert requests[0].get_header("User-agent").startswith("JobMarmot/")

    def refuse(request, timeout):  # noqa: ARG001
        raise urllib.error.HTTPError(request.full_url, 403, "no", {}, None)
    monkeypatch.setattr(sources.urllib.request, "urlopen", refuse)
    with pytest.raises(sources.SourceError, match="refuse"):
        sources.fetch("https://jobs.example/")
    with pytest.raises(sources.SourceError, match="refusée"):
        sources.fetch("file:///etc/passwd")


@pytest.mark.parametrize("address, company, cantons, abroad", [
    ("id1-professor-eth_zuerich", "ETH Zürich", ["ZH"], False),
    ("id1-expertin-berner_fachhochschule_bfh-zollikofen", "Berner Fachhochschule, BFH", ["BE"],
     False),
    ("id1-technician-ck-care_ag-davos_wolfgang", "CK-CARE AG", ["GR"], False),
    ("id1-postdoc-eth_zuerich-singapore", "ETH Zürich", [], True),
    ("id1-postdoc-csem", "CSEM", [], False),
])
def test_place_in_the_address_of_myscience(address, company, cantons, abroad):
    post = Post("myscience.ch:1", "myscience.ch", {"": Version(
        "Postdoc", company, url=f"https://www.myscience.ch/jobs/{address}")})
    placed = sources.SOURCES["myscience.ch"]._placed(post)
    assert (placed.cantons, placed.abroad) == (cantons, abroad)
