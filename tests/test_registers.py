"""Missing addresses are asked of Zefix and OpenStreetMap, only if the user wants it."""

import json
import urllib.parse

import pytest

from jobmarmot import completion, config, registers, sources
from jobmarmot.storage import open_store


def zefix(*rows):
    return {"results": {"bindings": [
        {key: {"type": "literal", "value": value} for key, value in
         zip(("name", "street", "postcode", "town"), row)} for row in rows]}}


def place(name, road, number, postcode, town, **more):
    return {"name": name, "category": "office", "address": {
        "road": road, "house_number": number, "postcode": postcode, "city": town,
        "country_code": "ch"}, **more}


@pytest.fixture
def web(monkeypatch):
    """Stand-in for both services; what they are asked is noted."""
    answers, asked = {"zefix": zefix(), "osm": []}, []

    def follow(url, accept=""):
        service = "zefix" if url.startswith(registers.ZEFIX) else "osm"
        asked.append((service, urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)))
        if isinstance(answers[service], Exception):
            raise answers[service]
        return json.dumps(answers[service]).encode(), url
    monkeypatch.setattr(sources, "follow", follow)
    monkeypatch.setattr(registers, "PAUSE", 0)
    return answers, asked


def complete(lookup, **record):
    lines = []
    with open_store() as store:
        uid = store.upsert({"title": "Texter", "company": "Muster AG", "location": "Bern", "ref": "1",
                            "date_applied": "2026-12-03", "url": "https://www.linkedin.com/jobs/view/4100000001/",
                            **record})["uid"]
        completion.complete(store, lines.append, lookup)
        return next(r for r in store.list() if r["uid"] == uid), lines


def test_nobody_is_asked_unless_the_user_wants_it(web):
    web[0]["zefix"] = zefix(("Muster AG", "Marktgasse 1", "3011", "Bern"))
    assert complete("none")[0]["location"] == "Bern"
    # A post that was only saved is nobody's business either.
    assert complete("both", date_applied="")[0]["location"] == "Bern"
    assert not web[1]


def test_zefix_gives_the_branch_in_the_town_of_the_post(web):
    web[0]["zefix"] = zefix(("Muster AG, Zweigniederlassung Bern", "Marktgasse 1", "3011", "Bern"),
                            ("Musterhaus AG", "Spitalgasse 2", "3011", "Bern"),
                            ("Muster GmbH", "c/o Treuhand X\nHirschengraben 3", "3011", "Bern"))
    record, lines = complete("both")
    assert record["location"] == "Marktgasse 1, 3011 Bern"
    assert (record["street"], record["house_number"], record["postcode"]) == ("Marktgasse", "1", "3011")
    assert "Zefix" in lines[0]
    [(service, query)] = web[1]  # OpenStreetMap was not needed
    assert service == "zefix" and '"Bern"' in query["query"][0] and '"muster"' in query["query"][0]


def test_two_addresses_are_left_to_the_user(web):
    web[0]["zefix"] = zefix(("Muster AG", "Marktgasse 1", "3011", "Bern"),
                            ("Muster SA", "Spitalgasse 2", "3011", "Bern"))
    assert complete("zefix")[0]["location"] == "Bern"


def test_openstreetmap_follows_only_if_chosen(web):
    web[0]["osm"] = [place("Muster", "Marktgasse", "1", "3011", "Bern"),
                     place("Musterweg", "Musterweg", "4", "3011", "Bern", category="highway"),
                     place("Muster", "Rheingasse", "2", "4058", "Basel")]
    assert complete("zefix")[0]["location"] == "Bern"
    assert [service for service, _ in web[1]] == ["zefix"]
    record, lines = complete("both")
    assert record["location"] == "Marktgasse 1, 3011 Bern"
    assert "OpenStreetMap" in lines[0]
    # The answer of Zefix was kept, so it was not asked again.
    assert [service for service, _ in web[1]] == ["zefix", "osm"]
    assert web[1][1][1]["q"] == ["Muster AG, Bern"]


def test_only_openstreetmap_is_asked_abroad(web):
    web[0]["osm"] = [place("Muster", "Marktgasse", "1", "79100", "Freiburg im Breisgau")]
    web[0]["osm"][0]["address"]["country_code"] = "de"
    record, _ = complete("both", location="79100 Freiburg im Breisgau, Deutschland")
    assert [service for service, _ in web[1]] == ["osm"]
    assert (record["street"], record["country"]) == ("Marktgasse", "DE")


def test_service_that_fails_is_asked_once(web):
    web[0]["zefix"] = sources.SourceError("503")
    lines = []
    asked = registers.Registers("zefix", lines.append)
    record = {"company": "Muster AG", "town": "Bern", "street": "", "po_box": "", "postcode": "",
              "country": "CH"}
    assert asked.address(record) == asked.address({**record, "company": "Beispiel AG"}) == ("", "")
    assert len(web[1]) == 1 and lines == ["Zefix: 503"]


def test_not_more_than_the_services_allow(web, monkeypatch):
    monkeypatch.setattr(registers, "MOST", 2)
    asked = registers.Registers("zefix", print)
    for n in "abcd":
        asked.address({"company": f"Muster{n}", "town": "Bern", "street": "", "po_box": "",
                       "postcode": "", "country": ""})
    assert len(web[1]) == 2


def test_address_of_the_service_can_be_changed(web):
    config.save_config({**config.load_config(), "nominatim_url": "https://osm.example/search"})
    record = {"company": "Muster", "town": "Bern", "postcode": "3011", "country": ""}
    assert registers._osm_url(record).startswith("https://osm.example/search?q=Muster%2C+3011+Bern")
