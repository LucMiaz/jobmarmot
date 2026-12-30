"""The address in one line and in fields, and what keeps them in step."""

import json
from pathlib import Path

import pytest

from jobmarmot import addresses
from jobmarmot.addresses import PARTS

CASES = json.loads((Path(__file__).parent / "address_cases.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("text, parts", CASES)
def test_split(text, parts):
    assert list(addresses.split(text).values()) == parts


@pytest.mark.parametrize("text, parts", CASES)
def test_the_line_made_from_the_fields_gives_them_again(text, parts):
    if parts[3] and parts[5]:
        line = addresses.compose(dict(zip(PARTS, parts)), text)
        assert list(addresses.split(line).values()) == parts


def test_the_side_that_changed_wins():
    old = {"location": "Bâtiment B, Rue du Marché 1, 1700 Fribourg"}
    old |= addresses.split(old["location"])
    new = addresses.settle(old, {"street": "Rue Neuve"})
    assert new == {"street": "Rue Neuve", "location": "Bâtiment B, Rue Neuve 1, 1700 Fribourg"}
    new = addresses.settle(old, {"location": "8001 Zürich"})
    assert (new["street"], new["postcode"], new["town"]) == ("", "8001", "Zürich")
    # A record sent whole, in which nothing of the address has changed.
    assert addresses.settle(old, dict(old)) == old
    # The canton that LinkedIn shows is not lost.
    first = {"location": "Chur, Graubünden, Switzerland", **addresses.split("Chur, Switzerland")}
    assert addresses.settle({}, first) == first
