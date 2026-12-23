"""Every text of the code has a translation that fits."""

import ast
import json
import string
import sys
from pathlib import Path

import pytest

from jobmarmot import config, i18n, models, pdfforms, texts, theme

PACKAGE = Path(i18n.__file__).parent


def french_texts() -> set[str]:
    """The texts given to tr() and mark(), and those of the tables that are shown."""
    found = set()
    for path in PACKAGE.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") in ("tr", "mark"):
                if isinstance(node.args[0], ast.Constant):
                    found.add(node.args[0].value)
    tables = [models.KEY_TO_HEADER, theme.CHOICES, config.BACKENDS, pdfforms.GLOBALS,
              pdfforms.ROW_TEXT, texts.LANGUAGES]
    found.update(text for table in tables for text in table.values())
    found.update(row[0] for table in (models.STATUSES, pdfforms.ROW_CHECK)
                 for row in table.values())
    found.update([*models.ACTIVITIES, *models.MODES, *models.YESNO, *models.RESULTS])
    return found - {""}


def fields(text: str) -> list[tuple[str, str]]:
    """The placeholders of a text, with their format."""
    return sorted((name, spec) for _, name, spec, _ in string.Formatter().parse(text)
                  if name is not None)


@pytest.mark.parametrize("language", [x for x in i18n.LANGUAGES if x != "fr"])
def test_catalogue_is_complete(language):
    catalogue = i18n.catalogue(language)
    assert set(catalogue) == french_texts()
    for french, text in catalogue.items():
        assert fields(text) == fields(french), french
        # Some texts are joined with others.
        assert text[:1].isspace() == french[:1].isspace(), french
        assert text[-1:].isspace() == french[-1:].isspace(), french


@pytest.mark.parametrize("language", list(i18n.LANGUAGES))
def test_choices_of_a_list_are_different(language):
    """The value behind a choice is found again by its text."""
    i18n.use(language)
    for table in (models.ACTIVITIES, models.MODES, models.YESNO, models.RESULTS,
                  list(config.BACKENDS.values()), list(texts.LANGUAGES.values()),
                  list(pdfforms.ROW_TEXT.values()) + list(pdfforms.GLOBALS.values())):
        shown = [i18n.tr(text) for text in table]
        assert len(set(shown)) == len(shown), shown


def test_language_of_the_first_start(tmp_path, monkeypatch):
    monkeypatch.setattr(i18n, "_system", lambda: "it")
    assert i18n.preferred({}) == "it"
    assert i18n.preferred({"xlsx": "x"}) == "fr"  # from before there was a choice
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "JobMarmot.exe"))
    assert i18n.preferred({}) == "it"  # the portable version has no such file
    (tmp_path / i18n.INSTALLED).write_text("de")
    assert i18n.preferred({"xlsx": "x"}) == "de"
    assert i18n.preferred({"language": "en"}) == "en"


def test_installer_offers_the_same_languages():
    script = PACKAGE.parent / "packaging" / "installer.nsi"
    codes = [line.split('"')[1] for line in script.read_text(encoding="utf-8").splitlines()
             if line.startswith("LangString Code ")]
    assert sorted(codes) == sorted(i18n.LANGUAGES)


def test_catalogues_are_readable_files():
    """Plain UTF-8, one text per line, so that a change is easy to review."""
    for path in (PACKAGE / "data" / "locale").glob("*.json"):
        text = path.read_text(encoding="utf-8")
        assert text == json.dumps(json.loads(text), ensure_ascii=False, indent=1) + "\n"
