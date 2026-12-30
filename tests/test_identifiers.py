"""The link to the employer and the number of a post, with the cases the extension shares."""

import json
from pathlib import Path

import pytest

from jobmarmot import identifiers

CASES = json.loads((Path(__file__).parent / "link_cases.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize(("url", "expected"), CASES["links"])
def test_link_to_the_employer(url, expected):
    assert identifiers.employer_link(url) == expected


@pytest.mark.parametrize(("url", "expected"), CASES["urls"])
def test_number_in_an_address(url, expected):
    assert identifiers.ref_from_url(url)[0] == expected


@pytest.mark.parametrize(("text", "expected"), CASES["texts"])
def test_number_in_a_text(text, expected):
    assert identifiers.ref_from_text(text) == expected
