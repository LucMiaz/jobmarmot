"""The same behaviour is expected of every storage back end.

SQLite and CSV always run. MariaDB and PostgreSQL run when the variables
``TEST_MARIADB`` and ``TEST_POSTGRESQL`` hold ``user:password@host:port/database``,
as in the CI workflow.
"""

import contextlib
import os
import re
import socket
import threading

import pytest

from jobmarmot.models import RECORD_FIELDS
from jobmarmot.storage import StoreError, open_store, sql
from jobmarmot.storage.csvfile import CSVStore, format_csv, parse_csv
from jobmarmot.storage.sql import TABLE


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


@pytest.mark.parametrize("kind, lock", [
    ("mariadb", f"LOCK TABLES {TABLE} WRITE"),
    ("postgresql", f"LOCK TABLE {TABLE} IN ACCESS EXCLUSIVE MODE")])
def test_locked_table_is_named(kind, lock, monkeypatch):
    """Another program holds the table: an explanation, not an endless wait."""
    monkeypatch.setattr(sql, "LOCK_TIMEOUT", 1)
    settings, password = server(kind)
    with open_store(settings, password) as other:
        other._run(lock)
        with pytest.raises(StoreError, match="verrouillée"):
            open_store(settings, password)
    with open_store(settings, password) as store:
        store.list()


@pytest.mark.parametrize("kind", ["mariadb", "postgresql"])
def test_silent_server_gives_a_store_error(kind, monkeypatch):
    """It accepts the connection and then says nothing."""
    monkeypatch.setattr(sql, "CONNECT_TIMEOUT", 1)
    with contextlib.closing(socket.create_server(("127.0.0.1", 0))) as listener:
        with pytest.raises(StoreError, match="127.0.0.1"):
            open_store({"backend": kind, "host": "127.0.0.1", "tls": False, "database": "x",
                        "port": listener.getsockname()[1], "user": "u"}, "secret")


@pytest.mark.parametrize("answers", range(1, 12))
def test_connection_lost_at_any_moment(answers):
    """The server vanishes after some answers: always a StoreError, or success."""
    settings, password = server("postgresql")
    with contextlib.closing(socket.create_server(("127.0.0.1", 0))) as listener:
        threading.Thread(target=relay, args=(listener, settings, answers), daemon=True).start()
        with contextlib.suppress(StoreError):
            open_store({**settings, "host": "127.0.0.1", "port": listener.getsockname()[1]},
                       password).close()


def relay(listener, settings, answers):
    """Pass one connection on to the server, and cut it after some answers."""
    client, _ = listener.accept()
    with client, socket.create_connection((settings["host"], int(settings["port"]))) as upstream:
        def forward():
            with contextlib.suppress(OSError):
                while data := client.recv(65536):
                    upstream.sendall(data)
        threading.Thread(target=forward, daemon=True).start()
        for _ in range(answers):
            data = upstream.recv(65536)
            if not data:
                break
            client.sendall(data)
        client.shutdown(socket.SHUT_RDWR)
