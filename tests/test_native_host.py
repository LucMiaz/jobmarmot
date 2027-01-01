"""The bridge, run as Firefox runs it: a process with binary streams."""

import dataclasses
import json
import os
import struct
import subprocess
import sys

import pytest

from jobmarmot import browsers, chromium, config, firefox


def talk(command, *messages):
    """Send messages to the program and return its answers."""
    data = b""
    for m in messages:
        raw = m if isinstance(m, bytes) else json.dumps(m).encode()
        data += struct.pack("=I", len(raw)) + raw
    out = subprocess.run([*command, "manifest.json", firefox.EXTENSION_ID], input=data,
                         capture_output=True, timeout=60, check=False)
    answers, pos = [], 0
    while pos < len(out.stdout):
        size = struct.unpack("=I", out.stdout[pos:pos + 4])[0]
        answers.append(json.loads(out.stdout[pos + 4:pos + 4 + size]))
        pos += 4 + size
    return out.returncode, answers


HOST = [sys.executable, "-m", "jobmarmot.native_host"]


def test_session(record):
    code, (hello, saved, got, listed, bad, gone) = talk(
        HOST, {"id": 1, "cmd": "hello"}, {"id": 2, "cmd": "upsert", "record": record},
        {"id": 3, "cmd": "get", "uid": "li:1234567890"}, {"id": 4, "cmd": "list"},
        {"id": 5, "cmd": "upsert", "record": {"title": "x"}},
        {"id": 6, "cmd": "delete", "uid": "li:1234567890"})
    assert code == 0
    assert hello["protocol"] == 1 and "SQLite" in hello["backend"]
    assert saved["record"]["uid"] == "li:1234567890"
    assert got["record"]["description"] == record["description"]
    assert "description" not in listed["records"][0]
    assert bad["ok"] is False and bad["id"] == 5  # and the session goes on
    assert gone["deleted"] is True


def test_only_a_change_tells_the_window(record):
    """Otherwise an open window would read the storage for nothing."""
    assert config.last_signal() == 0
    talk(HOST, {"id": 1, "cmd": "hello"}, {"id": 2, "cmd": "list"},
         {"id": 3, "cmd": "upsert", "record": {"title": "x"}})  # refused
    assert config.last_signal() == 0
    talk(HOST, {"id": 1, "cmd": "upsert", "record": record})
    first = config.last_signal()
    assert first
    talk(HOST, {"id": 1, "cmd": "delete", "uid": "li:1234567890"})
    assert config.last_signal() > first


def test_list_stays_below_the_limit_of_firefox(monkeypatch, record):
    """Firefox drops the connection above 1 MB."""
    from jobmarmot import native_host
    from jobmarmot.storage.csvfile import CSVStore
    rows = [{**record, "uid": f"u{i}", "url": "https://a.ch/" + "x" * 900,
             "updated_at": f"{i:05}"} for i in range(2000)]
    monkeypatch.setattr(CSVStore, "rows", lambda self, table: rows)
    monkeypatch.setattr(native_host, "open_store", lambda: CSVStore(__import__("pathlib").Path("x.csv")))
    answer = native_host.handle({"cmd": "list"})
    assert answer["total"] == 2000
    assert len(json.dumps(answer, ensure_ascii=False).encode()) < 1_000_000
    assert answer["records"][0]["uid"] == "u1999"  # the latest are kept


def test_garbage_ends_the_program():
    assert talk(HOST, b"not json")[0] == 1


@pytest.mark.skipif(sys.platform.startswith("win"), reason="would write to the user's registry")
def test_registered_program_answers(tmp_path, monkeypatch):
    """The manifest names a program that runs from any folder."""
    monkeypatch.setenv("HOME", str(tmp_path))
    assert not firefox.is_registered()
    manifest = json.loads(firefox.register().read_text(encoding="utf-8"))
    assert manifest["name"] == firefox.HOST_NAME
    assert firefox.is_registered()
    monkeypatch.chdir(tmp_path)
    assert os.access(manifest["path"], os.X_OK)
    assert talk([manifest["path"]], {"id": 1, "cmd": "hello"})[1][0]["ok"] is True
    firefox.unregister()
    assert not firefox.is_registered()


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="the folders are those of Linux")
def test_every_browser_found_is_linked(tmp_path, monkeypatch):
    """Chrome is there, Edge is not and gets no stray folder."""
    monkeypatch.setenv("HOME", str(tmp_path))
    (tmp_path / ".config" / "google-chrome").mkdir(parents=True)
    browsers.register()
    (path,) = chromium.manifest_paths()
    manifest = json.loads(path.read_text(encoding="utf-8"))
    assert manifest["allowed_origins"] == chromium.allowed_origins()
    assert manifest["allowed_origins"][0] == f"chrome-extension://{chromium.TEST_ID}/"
    assert firefox.is_registered()
    assert not (tmp_path / ".config" / "microsoft-edge").exists()
    # Chromium passes the origin of the extension as an argument.
    assert talk([manifest["path"], manifest["allowed_origins"][0]], {"id": 1, "cmd": "hello"})[1][0]["ok"]
    browsers.unregister()
    assert not path.exists() and not browsers.is_registered()


@pytest.mark.skipif(sys.platform.startswith("win"), reason="would write to the user's registry")
def test_link_at_start_respects_the_user(tmp_path, monkeypatch):
    """The packaged application links itself, unless the user removed the link."""
    monkeypatch.setenv("HOME", str(tmp_path))
    browsers.link_at_start()
    assert not browsers.is_registered()  # not from sources
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(firefox, "host_command", lambda: tmp_path)
    monkeypatch.setattr(chromium, "host_command", lambda: tmp_path)
    browsers.link_at_start()
    assert browsers.is_registered()
    browsers.unregister()
    browsers.link_at_start()
    assert not browsers.is_registered()
    assert config.load_config()[browsers.UNLINKED] is True


def test_store_page_only_exists_once_published():
    browser = next(b for b in chromium.BROWSERS if b.name == "Edge")
    assert dataclasses.replace(browser, extension_id="").page == ""
    assert dataclasses.replace(browser, extension_id="abc").page.endswith("/detail/abc")
