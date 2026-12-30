"""The month prepared for the Job-Room, up to the answer of the bridge."""

import datetime as dt
import json
from pathlib import Path

import pytest

from jobmarmot import i18n, jobroom, native_host
from jobmarmot.models import Application
from jobmarmot.storage import open_store
from jobmarmot.storage.tables import SETTINGS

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


def test_nothing_is_prepared_at_first():
    assert jobroom.prepared() == {"month": "", "entries": [], "options": {
        "workload": "max", "percent": 80, "contact": ""}}


CASES = json.loads((Path(__file__).parent / "rate_cases.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize(("title", "description", "expected"), CASES)
def test_rate_of_a_post(title, description, expected):
    assert jobroom.guess_rate(title, description) == expected


def test_choices_of_the_user_reach_the_extension():
    with open_store() as store:
        store.put(SETTINGS, [{"uid": jobroom.SETTING, "content": json.dumps(
            {"workload": "preferred", "percent": 60, "contact": True})}])
    i18n.use("de")
    assert jobroom.prepared()["options"] == {
        "workload": "preferred", "percent": 60, "contact": "Keine Kontaktperson angegeben"}


def test_what_the_job_room_would_ask_for():
    full = Application(dt.date(2026, 12, 4), "Exemple SA", "Rue du Marché 1, 1700 Fribourg",
                       "Mme Dupont", title="Graphiste 80 %", url="https://example.org/1")
    choices = jobroom.options()
    assert jobroom.gaps(full, choices) == ([], [])
    # An application sent online needs no street, but the form always asks for the town.
    bare = Application(dt.date(2026, 12, 4), "Exemple SA", title="Graphiste", result="négatif")
    required, advised = jobroom.gaps(bare, choices)
    assert required == ["lien ou e-mail", "localité", "taux d'occupation", "motif du refus"]
    assert advised == ["rue ou case postale", "NPA", "personne de contact"]
    filled = jobroom.options({"workload": "empty", "contact": True})
    assert jobroom.gaps(bare, filled)[0] == ["lien ou e-mail", "localité", "motif du refus"]
    by_phone = Application(dt.date(2026, 12, 4), "Exemple SA", "3003 Bern", title="X", rate="80",
                           mode="téléphone")
    assert jobroom.gaps(by_phone, choices) == (
        ["téléphone", "rue ou case postale", "personne de contact"],
        ["NPA absent de la liste officielle, à choisir dans Job-Room"])
