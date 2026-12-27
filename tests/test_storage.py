"""The same behaviour is expected of every storage back end.

SQLite and CSV always run. MariaDB and PostgreSQL run when the variables
``TEST_MARIADB`` and ``TEST_POSTGRESQL`` hold ``user:password@host:port/database``,
as in the CI workflow.
"""

import contextlib
import socket
import threading

import pytest
from conftest import server

from jobmarmot.models import RECORD_FIELDS
from jobmarmot.storage import StoreError, open_store, sql
from jobmarmot.storage.csvfile import CSVStore, format_csv, parse_csv
from jobmarmot.storage.sql import OLD_PREFIX, PREFIX
from jobmarmot.storage.tables import (APPLICATIONS, DECISIONS, JOBROOM, POST_TEXTS, PROFILE,
                                      SETTINGS, TABLES)

TABLE = PREFIX + APPLICATIONS.name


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
    title = "x'); DROP TABLE jobmarmot_applications; --"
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


def names(store):
    """The tables of JobMarmot in a database."""
    query = ("SELECT name FROM sqlite_master WHERE type = 'table'" if "SQLite" in store.label
             else "SELECT table_name FROM information_schema.tables")
    return {n for n, in store._run(query).fetchall() if n.startswith((PREFIX, OLD_PREFIX))}


def test_old_names_are_kept(opener, record, monkeypatch):
    """A database made up to version 1.9 keeps its tables, a new one gets the new names."""
    with opener() as store:
        if isinstance(store, CSVStore):
            pytest.skip("a CSV file has no such name")
        assert names(store) == {TABLE}
        store._run(f"DROP TABLE {TABLE}")
        store._commit()
    with monkeypatch.context() as patch:
        patch.setattr(sql, "PREFIX", OLD_PREFIX)  # as version 1.9 did
        with opener() as store:
            store.upsert(record)
    with opener() as store:
        assert len(store.list()) == 1
        store.replace(SETTINGS, [{"uid": "x", "content": "1"}])
        assert names(store) == {"orp_applications", "orp_settings"}


def test_an_older_version_does_not_hide_the_data(opener, record, monkeypatch):
    """Version 1.9 opens a new database and adds its own empty table."""
    with opener() as store:
        if isinstance(store, CSVStore):
            pytest.skip("a CSV file has no such name")
        store.upsert(record)
    with monkeypatch.context() as patch:
        patch.setattr(sql, "PREFIX", OLD_PREFIX)
        with opener() as store:
            assert store.list() == []
    with opener() as store:
        assert len(store.list()) == 1


def test_every_table_keeps_its_rows(opener):
    rows = {t: [{f: "2026-12-04" if f in t.dates else "7" if f in t.numbers else f"é'{f}\n%s"
                 for f in t.fields} | {"uid": f"{t.name}#{n}"} for n in range(120)] for t in TABLES}
    with opener() as store:
        for table in TABLES:
            store.put(table, rows[table])
    with opener() as store:
        for table in TABLES:
            assert sorted(store.rows(table), key=lambda r: r["uid"]) == sorted(
                rows[table], key=lambda r: r["uid"])
            assert store.remove(table, [f"{table.name}#{n}" for n in range(1, 130)]) == 119
            assert store.rows(table) == rows[table][:1]
        store.replace(JOBROOM, [{"uid": "x", "date_applied": "bientôt"}])
        row, = store.rows(JOBROOM)
        assert row["uid"] == "x" and row["date_applied"] == ""  # no date
        store.replace(JOBROOM, [])
        assert store.rows(JOBROOM) == []


def test_texts_of_a_whole_search_fit_into_statements(opener):
    """More than one statement may hold."""
    with opener() as store:
        store.put(POST_TEXTS, [{"uid": str(n), "description": "é" * 200_000} for n in range(12)])
        assert {len(r["description"]) for r in store.rows(POST_TEXTS)} == {200_000}


def test_copy_completes_the_other_storage(opener, record, tmp_path):
    other = CSVStore(tmp_path / "other.csv")
    with opener() as store:
        old = store.upsert(record)
        store.upsert({**record, "url": "https://a.ch/2"})
        store.put(DECISIONS, [{"uid": "a", "decision": "kept"}, {"uid": "b"}, {"uid": "c"}])
        store.put(PROFILE, [{"uid": "1", "name": "ancien"}, {"uid": "2"}])
        store.put(SETTINGS, [{"uid": "search", "content": "1"}, {"uid": "x"}])
        other.upsert(old)
        newer = {**old, "status": "hired", "updated_at": "2099-01-01T00:00:00+00:00"}
        other.put(APPLICATIONS, [newer])
        other.put(DECISIONS, [{"uid": "a", "decision": "dismissed"},
                              {"uid": "b", "decision": "dismissed"}, {"uid": "c"}, {"uid": "d"}])
        other.put(PROFILE, [{"uid": "1", "name": "nouveau"}])
        other.put(SETTINGS, [{"uid": "search", "content": "2"}])
        assert store.add(DECISIONS, [{"uid": "a", "decision": "dismissed"}]) == 0
        assert store.add(PROFILE, [{"uid": "3"}]) == 0  # not asked for: what is there wins
        copied = store.copy_from(other)
        assert copied["applications"] == 1 and copied["post_decisions"] == 3
        assert store.get(old["uid"]) == newer and len(store.list()) == 2  # with its time
        assert {r["uid"]: r["decision"] for r in store.rows(DECISIONS)} == {
            "a": "dismissed", "b": "dismissed", "c": "", "d": ""}
        assert [r["name"] for r in store.rows(PROFILE)] == ["nouveau"]
        assert {r["uid"]: r["content"] for r in store.rows(SETTINGS)} == {"search": "2", "x": ""}
        assert not any(store.copy_from(other).values())  # nothing left to do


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
