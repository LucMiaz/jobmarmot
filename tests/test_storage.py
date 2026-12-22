"""The same behaviour is expected of every storage back end.

SQLite and CSV always run. MariaDB and PostgreSQL run when the variables
``TEST_MARIADB`` and ``TEST_POSTGRESQL`` hold ``user:password@host:port/database``,
as in the CI workflow.
"""

import os
import re

import pytest

from jobmarmot.models import RECORD_FIELDS
from jobmarmot.storage import StoreError, open_store
from jobmarmot.storage.csvfile import CSVStore, format_csv, parse_csv
from jobmarmot.storage.sql import TABLE


@pytest.fixture(params=["sqlite", "csv", "mariadb", "postgresql"])
def opener(request, tmp_path):
    """A function opening the same, initially empty, store again and again."""
    kind = request.param
    settings = {"backend": kind, "sqlite_path": tmp_path / "a" / "db.sqlite3",
                "csv_path": tmp_path / "b" / "é.csv", "tls": False}
    password = None
    if kind in ("mariadb", "postgresql"):
        dsn = os.environ.get(f"TEST_{kind.upper()}")
        if not dsn:
            pytest.skip(f"TEST_{kind.upper()} is not set")
        user, password, host, port, database = re.fullmatch(
            r"(.+?):(.+)@(.+):(\d+)/(.+)", dsn).groups()
        settings.update(user=user, host=host, port=port, database=database)
        with open_store(settings, password) as store:
            store._run(f"DROP TABLE {TABLE}")
            store._commit()
    return lambda: open_store(settings, password)


def test_round_trip(opener, record):
    """Accents, line breaks, quotes and emoji come back unchanged."""
    with opener() as store:
        saved = store.upsert(record)
    with opener() as store:
        got = store.get("li:1234567890")
        assert got == saved
        assert {k: got[k] for k in record} == record
        assert set(got) == set(RECORD_FIELDS)
        assert store.get("li:0") is None


def test_update_keeps_the_other_fields(opener, record):
    with opener() as store:
        first = store.upsert(record)
        second = store.upsert({"uid": first["uid"], "status": "rejected",
                               "date_rejected": "2026-12-20", "contact": ""})
        assert second["title"] == record["title"]
        assert second["contact"] == ""  # an empty string clears the field
        assert second["created_at"] == first["created_at"]
        assert len(store.list()) == 1


def test_delete(opener, record):
    with opener() as store:
        uid = store.upsert(record)["uid"]
        assert store.delete(uid) is True
        assert store.delete(uid) is False
        assert store.list() == []


def test_long_description(opener, record):
    """32 000 characters of three bytes each exceed MariaDB's plain TEXT."""
    with opener() as store:
        uid = store.upsert({**record, "description": "語" * 40000})["uid"]
        assert store.get(uid)["description"] == "語" * 32000


def test_uid_is_case_sensitive(opener):
    """Many sites use ids that differ only by case."""
    with opener() as store:
        store.upsert({"url": "https://a.ch/job/AbC"})
        store.upsert({"url": "https://a.ch/job/abc"})
        assert len(store.list()) == 2


def test_quotes_are_data(opener, record):
    title = "x'); DROP TABLE orp_applications; --"
    with opener() as store:
        uid = store.upsert({**record, "title": title})["uid"]
        assert store.get(uid)["title"] == title


def test_missing_column_is_added(tmp_path, record):
    """A database made by an older version gains the new columns."""
    settings = {"backend": "sqlite", "sqlite_path": tmp_path / "old.sqlite3"}
    with open_store(settings) as store:
        store.upsert(record)
        store._run(f"ALTER TABLE {TABLE} DROP COLUMN date_hired")
        store._commit()
    with open_store(settings) as store:
        assert store.list()[0]["date_hired"] == ""


def test_csv_saved_by_excel_with_semicolons(record):
    text = format_csv([{**dict.fromkeys(RECORD_FIELDS, ""), "uid": "a", "title": "X"}])
    assert parse_csv(text.replace(",", ";"))[0]["title"] == "X"


def test_csv_does_not_start_a_formula(tmp_path, record):
    store = CSVStore(tmp_path / "f.csv")
    uid = store.upsert({**record, "title": "=HYPERLINK(1)"})["uid"]
    assert "'=HYPERLINK" in store.path.read_text(encoding="utf-8-sig")
    assert store.get(uid)["title"] == "=HYPERLINK(1)"


def test_unreachable_server_gives_a_store_error():
    for kind in ("mariadb", "postgresql"):
        with pytest.raises(StoreError, match="127.0.0.1"):
            open_store({"backend": kind, "host": "127.0.0.1", "port": 1, "database": "x",
                        "user": "u", "tls": False}, "secret")
