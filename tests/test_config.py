"""Settings folder, and the settings kept from the former name."""

import json
import sys
import types

import pytest

from jobmarmot import config


def test_settings_of_the_former_name_are_read(tmp_path, monkeypatch):
    """The old folder is read until settings are saved, and is left as it was."""
    monkeypatch.delenv("JOBMARMOT_HOME")
    monkeypatch.setattr(config, "config_dir", lambda: tmp_path / "JobMarmot")
    old = tmp_path / config.LEGACY_DIR
    old.mkdir()
    (old / "config.json").write_text(json.dumps({"xlsx": "a.xlsx"}), encoding="utf-8")
    (old / "postulations.sqlite3").touch()

    assert config.load_config() == {"xlsx": "a.xlsx"}
    assert config.store_settings()["sqlite_path"] == str(old / "postulations.sqlite3")

    config.save_config({"xlsx": "b.xlsx"})
    assert config.load_config() == {"xlsx": "b.xlsx"}
    assert json.loads((old / "config.json").read_text(encoding="utf-8")) == {"xlsx": "a.xlsx"}


def test_a_chosen_folder_starts_empty(home):
    """With ``JOBMARMOT_HOME`` set, no earlier settings are looked for."""
    (home.parent / config.LEGACY_DIR).mkdir()
    (home.parent / config.LEGACY_DIR / "config.json").write_text("{\"xlsx\": \"a\"}",
                                                                 encoding="utf-8")
    assert config.load_config() == {}


def keyring_with(monkeypatch, module, stored):
    """A stand-in for the module ``keyring`` whose back end lives in *module*."""
    backend = type("Backend", (), {"__module__": module})()
    fake = types.SimpleNamespace(
        get_keyring=lambda: backend, get_password=lambda _s, account: stored.get(account),
        set_password=lambda _s, account, password: stored.update({account: password}))
    monkeypatch.setitem(sys.modules, "keyring", fake)
    return fake


def test_protected_and_plain_password_stores_are_told_apart(monkeypatch):
    keyring_with(monkeypatch, "keyring.backends.Windows", {})
    assert config.password_store() == ("Gestionnaire d'identification de Windows", True)
    keyring_with(monkeypatch, "keyrings.alt.file", {})
    assert config.password_store()[1] is False
    keyring_with(monkeypatch, "keyring.backends.null", {})
    assert config.password_store()[1] is False


def test_password_stays_out_of_the_settings(monkeypatch):
    stored = {}
    keyring_with(monkeypatch, "keyring.backends.Windows", stored)
    settings = {**config.store_settings(), "backend": "postgresql", "user": "u"}
    config.set_password(settings, "topsecret")
    config.save_config({"store": settings})
    assert config.get_password(settings) == "topsecret"
    for file in config.config_dir().iterdir():
        assert b"topsecret" not in file.read_bytes()


def test_store_that_forgets_the_password_is_an_error(monkeypatch):
    fake = keyring_with(monkeypatch, "keyring.backends.null", {})
    fake.set_password = lambda *_args: None
    with pytest.raises(RuntimeError):
        config.set_password(config.store_settings(), "x")
