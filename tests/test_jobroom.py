"""The month prepared for the Job-Room, up to the answer of the bridge."""

import datetime as dt

import pytest

from jobmarmot import jobroom, native_host
from jobmarmot.models import Application

APPS = [Application(dt.date(2026, 12, 4), "Exemple SA", "Rue du Marché 1, 1700 Fribourg",
                    title="Graphiste", activity="temps partiel", rate="80", result="négatif",
                    reason="Poste repourvu"),
        Application(dt.date(2026, 11, 4), "Muster AG", title="Texter")]


def test_bridge_hands_over_the_prepared_month():
    assert native_host.handle({"cmd": "jobroom"})["entries"] == []
    assert jobroom.prepare(APPS, "2026-12") == 1
    answer = native_host.handle({"cmd": "jobroom"})
    assert answer["month"] == "2026-12"
    [entry] = answer["entries"]
    assert entry["company"] == "Exemple SA" and entry["date_applied"] == "2026-12-04"
    assert entry["result"] == "négatif" and entry["mode"] == "électronique"


def test_empty_month_keeps_the_one_prepared_before():
    jobroom.prepare(APPS, "2026-12")
    with pytest.raises(ValueError):
        jobroom.prepare(APPS, "2026-10")
    assert jobroom.prepared()["month"] == "2026-12"


def test_damaged_file_counts_as_nothing_prepared():
    jobroom.month_file().parent.mkdir(parents=True, exist_ok=True)
    jobroom.month_file().write_text("{", encoding="utf-8")
    assert jobroom.prepared() == {"month": "", "entries": []}
