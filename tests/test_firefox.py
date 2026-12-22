"""Installing the shipped extension; the link itself is in test_native_host.py."""

import sys
import time

import pytest

from jobmarmot import firefox
from jobmarmot.__main__ import main


def test_without_signed_extension_the_command_fails(tmp_path, monkeypatch, capsys):
    """The sources hold no signed extension."""
    monkeypatch.setattr(firefox, "EXTENSION_FILE", tmp_path / "none.xpi")
    assert main(["extension"]) == 1
    assert "extension" in capsys.readouterr().err


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="a shell script plays Firefox")
def test_firefox_receives_the_file(tmp_path, monkeypatch):
    """Firefox is started with the path of the extension as its only argument."""
    xpi, seen = tmp_path / "é b.xpi", tmp_path / "seen"
    xpi.touch()
    browser = tmp_path / "firefox"
    browser.write_text(f'#!/bin/sh\nprintf "%s|" "$@" > "{seen}.tmp"\nmv "{seen}.tmp" "{seen}"\n')
    browser.chmod(0o755)
    monkeypatch.setattr(firefox, "EXTENSION_FILE", xpi)
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    assert main(["extension"]) == 0
    for _ in range(100):  # the browser is not waited for
        if seen.exists():
            break
        time.sleep(0.05)
    assert seen.read_text(encoding="utf-8") == f"{xpi}|"
