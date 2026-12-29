"""The colours can be read, and the extension has the same ones as the application."""

import importlib.util
import json
from pathlib import Path

import pytest

from jobmarmot import headings, palettes

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("dark", [False, True])
@pytest.mark.parametrize("palette", list(palettes.PALETTES))
def test_every_text_can_be_read(palette, dark):
    look = palettes.look(palette, dark)
    pairs = [("on-accent", "accent"), *((text, paper) for text in ("fg", "muted", "link")
                                        for paper in ("bg", "field", "soft")),
             ("fg", "selection"), ("fg", "found"), ("fg", "stripe")]
    for name in (*palettes.SECTIONS, *palettes.MEANINGS, "accent", "muted"):
        pairs += [(f"{name}-text", f"{name}-head"), (f"{name}-text", f"{name}-body"),
                  (f"{name}-text", "bg"), ("fg", f"{name}-body")]
    for text, paper in pairs:
        assert palettes.contrast(look[text], look[paper]) >= palettes.CONTRAST, (text, paper)


def test_an_unknown_palette_is_the_simple_one():
    assert palettes.look("x", True) == palettes.look(palettes.DEFAULT, True)


def test_the_extension_is_up_to_date():
    """If not: python packaging/build_shared.py"""
    spec = importlib.util.spec_from_file_location("shared", ROOT / "packaging" / "build_shared.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for path, text in module.shared().items():
        assert path.read_text(encoding="utf-8") == text, path.name


def test_sections_are_recognised():
    """``section_cases.json`` is also read by ``tests/js/sections.test.mjs``."""
    for text, expected in json.loads(
            (Path(__file__).parent / "section_cases.json").read_text(encoding="utf-8")):
        got = headings.sections(text)
        assert [[form, kind] for _n, form, kind, _line in got] == expected, text
        lines = text.split("\n")
        assert all(line in lines[number] for number, _f, _k, line in got)
