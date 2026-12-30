"""Saved posts are completed from the employers' sites, never from the job sites."""

import json

import pytest

from jobmarmot import completion, sources
from jobmarmot.storage import open_store

LINKEDIN = "https://www.linkedin.com/jobs/view/{}/"
HR_TOOL = "https://example.wd3.myworkdayjobs.com/ext/job/Bern/Texter_R-12345"
BERN = {"streetAddress": "Marktgasse 1", "postalCode": "3011", "addressLocality": "Bern",
        "addressCountry": "CH"}
BASEL = {**BERN, "streetAddress": "Rheingasse 2", "postalCode": "4058", "addressLocality": "Basel"}


def page(**posting):
    return "<script type='application/ld+json'>" + json.dumps(
        {"@type": "JobPosting", "title": "Texter", **posting}) + "</script>"


@pytest.fixture
def web(monkeypatch):
    """Stand-in for the network: pages by address; every address asked for is noted."""
    pages, asked = {}, []

    def follow(url, accept=""):
        asked.append(url)
        if url not in pages:
            raise sources.SourceError("404")
        return pages[url].encode(), url
    monkeypatch.setattr(sources, "follow", follow)
    monkeypatch.setattr(sources, "PAUSE", 0)
    return pages, asked


def saved(**record):
    with open_store() as store:
        return store.upsert({"title": "Texter", "company": "Muster AG", **record})["uid"]


def run():
    lines = []
    with open_store() as store:
        n, waiting = completion.complete(store, lines.append)
        return {r["uid"]: r for r in store.list()}, n, waiting, lines


def test_place_of_the_post_chooses_the_address(web):
    pages, _ = web
    pages[HR_TOOL] = page(jobLocation=[{"address": BASEL}, {"address": BERN}],
                          applicationContact={"name": "Anna Muster", "email": "a@muster.example"})
    uid = saved(url=LINKEDIN.format(4100000001), location="Bern, Schweiz",
                description=f"Mehr unter {HR_TOOL}.")
    records, n, waiting, _ = run()
    new = records[uid]
    assert n == 1 and not waiting
    assert (new["post_url"], new["ref"]) == (HR_TOOL, "R-12345")
    assert new["location"] == "Marktgasse 1, 3011 Bern"
    assert (new["street"], new["house_number"], new["postcode"]) == ("Marktgasse", "1", "3011")
    assert (new["contact"], new["contact_info"]) == ("Anna Muster", "a@muster.example")


def test_no_address_of_another_town(web):
    pages, _ = web
    pages[HR_TOOL] = page(jobLocation={"address": BASEL})
    uid = saved(url=HR_TOOL, location="Bern")
    assert run()[0][uid]["location"] == "Bern"


def test_job_sites_are_not_read(web):
    _, asked = web
    uid = saved(url=LINKEDIN.format(4100000001), location="Bern")
    records, n, waiting, _ = run()
    assert not asked and not n
    assert [r["uid"] for r in waiting] == [uid]


def test_site_that_refuses_programs_is_left_alone(web):
    pages, asked = web
    pages["https://jobs.example.org/robots.txt"] = "User-agent: *\nDisallow: /"
    url = "https://jobs.example.org/job/48213"
    pages[url] = page(jobLocation={"address": BERN})
    saved(url=url, location="Bern")
    assert url not in asked
    assert "n'autorise pas" in run()[3][0]
    assert url not in asked


def test_address_of_another_application_to_the_same_employer(web):
    saved(url="https://muster.example/1", location="Marktgasse 1, 3011 Bern")
    here = saved(url=LINKEDIN.format(4100000001), location="Bern, Schweiz")
    there = saved(url=LINKEDIN.format(4100000002), location="Basel, Schweiz")
    other = saved(url=LINKEDIN.format(4100000003), location="Bern, Schweiz", company="Exemple SA")
    records, *_ = run()
    assert records[here]["street"] == "Marktgasse"
    assert not records[there]["street"] and not records[other]["street"]


def test_what_is_there_stays(web):
    pages, _ = web
    pages[HR_TOOL] = page(jobLocation={"address": BERN}, identifier="77777",
                          applicationContact={"name": "Anna Muster"})
    uid = saved(url=HR_TOOL, location="Spitalgasse 9, 3011 Bern", ref="MY-1")
    new = run()[0][uid]
    assert (new["location"], new["ref"], new["contact"]) == (
        "Spitalgasse 9, 3011 Bern", "MY-1", "Anna Muster")


def test_page_of_the_employer_completes_a_post_being_saved(web):
    pages, asked = web
    pages[HR_TOOL] = page(jobLocation=[{"address": BASEL}, {"address": BERN}], identifier="REQ-778",
                          description="<p>Texte schreiben</p>")
    post = {"url": LINKEDIN.format(1), "post_url": HR_TOOL, "town": "Berne", "location": "Berne, Suisse"}
    found, error = completion.from_employer(post)
    assert not error
    assert found == {"ref": "REQ-778", "location": "Marktgasse 1, 3011 Bern",
                     "description": "Texte schreiben"}
    assert completion.from_employer({**post, "post_url": HR_TOOL + "0"}) == ({}, "404")
    asked.clear()
    assert completion.from_employer({**post, "post_url": LINKEDIN.format(2)}) == ({}, "")
    assert not asked


def test_no_address_of_the_own_network_is_read(web):
    _, asked = web
    assert completion.from_employer({"post_url": "http://127.0.0.1/admin"})[1]
    assert not asked


def test_posting_inside_a_graph():
    text = json.dumps({"@graph": [{"@type": "WebSite"}, {"@type": ["JobPosting"], "title": "Texter"}]})
    assert sources.job_posting(f'<script type="application/ld+json">{text}</script>')["title"] == "Texter"
