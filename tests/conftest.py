"""Shared fixtures: every test gets its own settings folder."""

import os
import re

import pytest

from jobmarmot import i18n
from jobmarmot.storage import open_store
from jobmarmot.storage.sql import OLD_PREFIX, PREFIX
from jobmarmot.storage.tables import TABLES


def server(kind):
    """Settings and password of the test server *kind*; skips without one."""
    dsn = os.environ.get(f"TEST_{kind.upper()}")
    if not dsn:
        pytest.skip(f"TEST_{kind.upper()} is not set")
    user, password, host, port, database = re.fullmatch(r"(.+?):(.+)@(.+):(\d+)/(.+)", dsn).groups()
    return {"backend": kind, "tls": False, "user": user, "host": host, "port": port,
            "database": database}, password


@pytest.fixture(params=["sqlite", "csv", "mariadb", "postgresql"])
def opener(request, tmp_path):
    """A function opening the same, initially empty, store again and again."""
    kind = request.param
    settings = {"backend": kind, "sqlite_path": tmp_path / "a" / "db.sqlite3",
                "csv_path": tmp_path / "b" / "é.csv", "tls": False}
    password = None
    if kind in ("mariadb", "postgresql"):
        settings, password = server(kind)
        with open_store(settings, password) as store:
            for table in TABLES:
                for prefix in (PREFIX, OLD_PREFIX):
                    store._run(f"DROP TABLE IF EXISTS {prefix}{table.name}")
            store._commit()
    return lambda: open_store(settings, password)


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
