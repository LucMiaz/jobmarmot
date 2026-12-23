"""Names and versions repeated in several files must agree."""

import base64
import hashlib
import importlib.util
import json
import re
import zipfile
from xml.etree import ElementTree
from pathlib import Path

from jobmarmot import __version__, chromium, firefox, form, i18n, native_host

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
    assert texts.keys() == i18n.LANGUAGES.keys()  # the languages of the application
    for messages in texts.values():
        assert messages.keys() == texts["fr"].keys()
        for key, message in messages.items():
            # $NAME$ stands for a value.
            assert sorted(re.findall(r"\$\w+\$", message["message"])) == \
                sorted(re.findall(r"\$\w+\$", texts["fr"][key]["message"])), key


def test_the_form_and_the_icon_are_shipped():
    """Both are read from the installed package, not from the repository."""
    assert form.find_template().stat().st_size > 100_000
    assert (Path(form.__file__).parent / "data" / "icon.png").exists()


def load_builder():
    """The module packaging/build_chromium.py, which is not in a package."""
    spec = importlib.util.spec_from_file_location("build", ROOT / "packaging" / "build_chromium.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_file_for_the_store_of_edge(tmp_path):
    """Neither key nor Firefox settings, and every file the manifest names."""
    with zipfile.ZipFile(load_builder().build(tmp_path)) as z:
        names = z.namelist()
        manifest = json.loads(z.read("manifest.json"))
    assert "key" not in manifest and "browser_specific_settings" not in manifest
    for name in (manifest["background"]["service_worker"], *manifest["icons"].values(),
                 manifest["action"]["default_popup"], manifest["options_ui"]["page"]):
        assert name in names
    assert manifest["version"] == __version__


def test_id_of_the_test_copy_belongs_to_its_key():
    """Chromium derives the id from the key: its hash, with a to p as digits."""
    digest = hashlib.sha256(base64.b64decode(load_builder().TEST_KEY)).hexdigest()[:32]
    assert "".join(chr(ord("a") + int(c, 16)) for c in digest) == chromium.TEST_ID


def test_signing_covers_what_the_release_holds():
    """A renamed file would otherwise be published without signature."""
    release = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    for name in ("programs", "installers"):
        text = (ROOT / "packaging" / "signpath" / f"{name}.xml").read_text(encoding="utf-8")
        paths = [e.get("path") for e in ElementTree.fromstring(text).iter()
                 if e.tag.endswith("include")]
        assert f"artifact-configuration-slug: {name}\n" in release
        for system in re.search(r"SYSTEMS: (.+)", release)[1].split():
            assert any(system in path for path in paths)
