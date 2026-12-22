"""Names and versions repeated in several files must agree."""

import json
import re
from pathlib import Path

from jobmarmot import __version__, firefox, form, native_host

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = json.loads((ROOT / "extension" / "manifest.json").read_text(encoding="utf-8"))


def test_one_version_everywhere():
    """The release workflow also compares it with the tag."""
    assert MANIFEST["version"] == __version__
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert re.search(r"^## (\S+)", changelog, re.M).group(1) == __version__


def test_extension_and_application_find_each_other():
    bridge = (ROOT / "extension" / "lib" / "bridge.js").read_text(encoding="utf-8")
    assert MANIFEST["browser_specific_settings"]["gecko"]["id"] == firefox.EXTENSION_ID
    assert f'"{firefox.HOST_NAME}"' in bridge
    assert f"PROTOCOL = {native_host.PROTOCOL};" in bridge


def test_translations_have_the_same_keys():
    texts = {p.parent.name: json.loads(p.read_text(encoding="utf-8"))
             for p in (ROOT / "extension" / "_locales").glob("*/messages.json")}
    assert texts["fr"].keys() == texts["en"].keys()


def test_the_form_and_the_icon_are_shipped():
    """Both are read from the installed package, not from the repository."""
    assert form.find_template().stat().st_size > 100_000
    assert (Path(form.__file__).parent / "data" / "icon.png").exists()
