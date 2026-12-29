#!/usr/bin/env python3
"""
build_shared.py
===============
Write what the extension shares with the application: its colours and the words by which the
sections of a job post are recognised.

The extension is a package of its own and cannot read the files of the application. The tests
fail if its copies are not up to date.

Usage
-----
  python packaging/build_shared.py

Inputs
------
  jobmarmot/data/palettes.json   the palettes
  jobmarmot/headings.py          the patterns of the headings

Outputs
-------
  extension/ui/palettes.css
  extension/lib/headings.js
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from jobmarmot import headings, models, palettes  # noqa: E402 - needs the path above


def shared() -> dict[Path, str]:
    """The files of the extension with their content."""
    names = {key: value["name"] for key, value in palettes.PALETTES.items()}
    return {
        ROOT / "extension" / "ui" / "palettes.css": palettes.css(),
        ROOT / "extension" / "lib" / "headings.js":
            "/** Written by packaging/build_shared.py from the files of the application. */\n\n"
            "/** Patterns for a folded heading, by kind of section; the first that fits counts. */\n"
            f"export const KINDS = {json.dumps(headings.KINDS, indent=2)};\n\n"
            "/** Names of icons that a page leaves in its text. */\n"
            f"export const ICONS = {json.dumps(models.ICONS)};\n\n"
            "/** Headings that JobMarmot writes itself. */\n"
            f"export const OWN = {json.dumps(headings.OWN, ensure_ascii=False)};\n\n"
            "/** Names of the palettes, by the value kept in the settings. */\n"
            f"export const PALETTES = {json.dumps(names, indent=2)};\n"}


if __name__ == "__main__":
    for path, text in shared().items():
        path.write_text(text, encoding="utf-8", newline="\n")
        print(path.relative_to(ROOT))
