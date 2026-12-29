"""
Colours of the application and of the extension.

``data/palettes.json`` gives a few colours for each palette: paper, ink and accent, light and
dark, and one hue for each kind of section. All the others are computed here, so that a text
always stays readable: its contrast is at least 4.5:1, as the WCAG ask.

The palette "simple" keeps the colours JobMarmot always had. "budapest", "zissou" and "moonrise"
take their hues from films of Wes Anderson, as listed by the R package ``wesanderson`` of
Karthik Ram. "astro" has those of ChemCogitopia, from "Palettes of the Deep Sky" (Sky &
Telescope); that site is always dark, so the light version was made here.

The extension cannot read the files of the application. ``packaging/build_shared.py`` writes
these colours in ``extension/ui/palettes.css``.
"""

from __future__ import annotations

import functools
import json
from pathlib import Path

#: The palettes as they are in the file, by the value kept in the settings.
PALETTES: dict[str, dict] = json.loads(
    (Path(__file__).resolve().parent / "data" / "palettes.json").read_text(encoding="utf-8"))

DEFAULT = "simple"

#: Kinds of sections with a hue of their own; see :data:`jobmarmot.headings.KINDS`.
SECTIONS = ("tasks", "profile", "offer", "company", "apply")

#: Colours with a meaning, the same in every palette: (light, dark).
MEANINGS: dict[str, tuple[str, str]] = {
    "good": ("#2e8b57", "#5fc28a"), "warn": ("#c77700", "#ffb84d"), "bad": ("#cf3b34", "#f0706a")}

#: Least contrast between a text and what is behind it.
CONTRAST = 4.5


def _parts(colour: str) -> tuple[int, int, int]:
    return int(colour[1:3], 16), int(colour[3:5], 16), int(colour[5:7], 16)


def mix(first: str, second: str, share: float) -> str:
    """A colour between two others.

    Parameters
    ----------
    first, second : str
        Colours as ``#rrggbb``.
    share : float
        How much of the second one, from 0 to 1.

    Examples
    --------
    >>> mix("#000000", "#ffffff", 0.2)
    '#333333'
    """
    return "#" + "".join(f"{round(a + (b - a) * share):02x}"
                         for a, b in zip(_parts(first), _parts(second)))


def contrast(first: str, second: str) -> float:
    """Contrast of two colours as the WCAG define it, from 1 to 21.

    Examples
    --------
    >>> round(contrast("#000000", "#ffffff"))
    21
    """
    def light(colour):
        linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
                  for c in (part / 255 for part in _parts(colour))]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]
    low, high = sorted((light(first), light(second)))
    return (high + 0.05) / (low + 0.05)


def readable(colour: str, ink: str, *papers: str) -> str:
    """The colour, moved towards the ink until it can be read on all the papers."""
    for step in range(21):
        moved = mix(colour, ink, step / 20)
        if all(contrast(moved, paper) >= CONTRAST for paper in papers):
            return moved
    return ink


@functools.lru_cache(maxsize=None)
def look(palette: str, dark: bool) -> dict[str, str]:
    """All colours of one palette, light or dark.

    Parameters
    ----------
    palette : str
        Key of :data:`PALETTES`; anything else counts as :data:`DEFAULT`.
    dark : bool
        Whether to give the dark version.

    Returns
    -------
    dict of str to str
        Colours by name. For each of :data:`SECTIONS`, *name* is the hue itself, for bars and
        dots; *name*-text can be read on *name*-head, behind a heading, and on *name*-body,
        behind the lines below it. Those of :data:`MEANINGS`, accent and
        muted have the same three.
    """
    given = PALETTES.get(palette, PALETTES[DEFAULT])
    base = given["dark" if dark else "light"]
    paper, field, ink, accent = base["paper"], base["field"], base["ink"], base["accent"]
    # In the dark, white or black on the accent: whichever is easier to read.
    on_accent = max(("#ffffff", mix(paper, "#000000", 0.4) if dark else ink),
                    key=lambda c: contrast(c, accent))
    out = {
        "bg": paper, "field": field, "fg": ink, "accent": accent, "on-accent": on_accent,
        "muted": readable(mix(ink, paper, 0.4), ink, paper, field, mix(paper, accent, 0.07)),
        "line": mix(paper, ink, 0.2), "rule": mix(paper, ink, 0.15),
        "soft": mix(paper, accent, 0.07), "stripe": mix(paper, accent, 0.05),
        "selection": mix(paper, accent, 0.36 if dark else 0.2),
        "found": mix(field, "#ffd000", 0.32 if dark else 0.45),
        "link": readable(accent, ink, paper, field, mix(paper, accent, 0.07)),
    }
    hues = {**given["hues"], "accent": accent, "muted": out["muted"], **{name: pair[dark] for name, pair in MEANINGS.items()}}
    for name, hue in hues.items():
        head, body = mix(field, hue, 0.3 if dark else 0.22), mix(field, hue, 0.12 if dark else 0.09)
        out |= {name: hue, f"{name}-head": head, f"{name}-body": body,
                f"{name}-text": readable(hue, ink, head, body, paper, field)}
    return out


def css() -> str:
    """The style sheet of the extension with the colours of every palette."""
    def block(selector: str, palette: str, dark: bool, indent: str = "") -> str:
        lines = [f"{indent}  --{name}: {value};" for name, value in look(palette, dark).items()]
        scheme = f"{indent}  color-scheme: {'dark' if dark else 'light'};"
        return "\n".join([f"{indent}{selector} {{", scheme, *lines, indent + "}"])
    parts = ["/* Written by packaging/build_shared.py from jobmarmot/data/palettes.json. */",
             block(":root", DEFAULT, False),
             "@media (prefers-color-scheme: dark) {\n" + block(":root", DEFAULT, True, "  ") + "\n}"]
    for key in PALETTES:
        for dark in (False, True):
            mode = "dark" if dark else "light"
            parts.append(block(f':root[data-palette="{key}"][data-mode="{mode}"]', key, dark))
        # For the dots next to the name of a palette, whichever is shown.
        hues = "".join(f" --{name}: {hue};" for name, hue in PALETTES[key]["hues"].items())
        parts.append(f'.dots[data-palette="{key}"] {{{hues} }}')
    return "\n".join(parts) + "\n"
