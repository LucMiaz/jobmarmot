"""The identity of a job post and the validation of records.

``uid_cases.json`` is also read by ``tests/js/model.test.mjs``: the extension
and the application must recognise the same post.
"""

import datetime as dt
import json
from pathlib import Path

import pytest

from jobmarmot.models import (MAX_UID, canonical_uid, clean_record, parse_date,
                                record_to_application)

CASES = json.loads((Path(__file__).parent / "uid_cases.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("url, uid", CASES)
def test_canonical_uid(url, uid):
    """Tracking parameters, order and trailing slash do not change the uid."""
    got = canonical_uid(url)
    assert got == uid if uid else len(got) == MAX_UID


def test_clean_record_drops_unknown_keys_and_keeps_missing_ones_out():
    rec = clean_record({"url": "https://a.ch/1", "title": "  X  ", "evil": "1; DROP TABLE"})
    assert rec == {"url": "https://a.ch/1", "title": "X", "uid": "url:a.ch/1"}


def test_clean_record_needs_an_identity():
    with pytest.raises(ValueError, match="identifiant"):
        clean_record({"title": "X"})


def test_clean_record_refuses_an_impossible_date():
    with pytest.raises(ValueError, match="date_applied"):
        clean_record({"uid": "x", "date_applied": "31.02.2026 ?"})


@pytest.mark.parametrize("status, result, reason", [
    ("applied", "en suspens", ""), ("interview", "entretien", ""), ("hired", "engagement", ""),
    ("rejected", "négatif", ""), ("withdrawn", "négatif", "Candidature retirée"),
])
def test_status_ticks_the_right_box(record, status, result, reason):
    app = record_to_application({**record, "status": status})
    assert (app.result, app.reason) == (result, reason)


@pytest.mark.parametrize("rate, activity, number", [
    ("80-100%", "plein temps", "80-100"), ("60 %", "temps partiel", "60"),
    ("100", "plein temps", "100"),
])
def test_workload(record, rate, activity, number):
    """A range that reaches 100 % counts as full time on the form."""
    app = record_to_application({**record, "title": "Graphic Designer", "rate": rate})
    assert (app.activity, app.rate) == (activity, number)


def test_saved_post_has_no_application_date(record):
    assert record_to_application({**record, "date_applied": ""}).date is None


def test_parse_date_formats():
    assert parse_date("4.12.2026") == parse_date("2026-12-04T10:00:00Z") == dt.date(2026, 12, 4)
