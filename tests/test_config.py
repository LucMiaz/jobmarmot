"""Settings folder, and the settings kept from the former name."""

import json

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
