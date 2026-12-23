"""Shared fixtures: every test gets its own settings folder."""

import pytest

from jobmarmot import i18n


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    """Keep the tests away from the user's settings and stored passwords."""
    folder = tmp_path / "config"
    monkeypatch.setenv("JOBMARMOT_HOME", str(folder))
    monkeypatch.delenv("JOBMARMOT_DB_PASSWORD", raising=False)
    # Whatever the language of the machine; subprocesses read the variable.
    monkeypatch.setattr(i18n, "_system", lambda: "fr")
    monkeypatch.setenv("LC_ALL", "fr_CH.UTF-8")
    i18n.use("fr")
    return folder


@pytest.fixture
def record():
    """A complete record, as the extension sends it."""
    return {
        "url": "https://www.linkedin.com/jobs/view/1234567890/?trk=x", "status": "applied",
        "title": "Graphic Designer (80 – 100 %)", "company": "Exemple SA",
        "location": "Rue du Marché 1, 1700 Fribourg", "contact": "Mme Dupont",
        "contact_info": "+41 26 000 00 00", "rate": "80-100%", "mode": "électronique",
        "assigned": "non", "ref": "JRQ$540-12345", "site": "linkedin.com",
        "description": "Ligne 1\nLigne « 2 »; avec, des \"signes\"\n\n• 日本語 🧪",
        "date_saved": "2026-12-01", "date_applied": "2026-12-04",
    }
