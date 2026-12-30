"""
Postal addresses in separate fields, as the Job-Room asks for them.

An application has one line with its address, which the forms print, and the same address in the
fields of :data:`PARTS`. :func:`split` makes the fields from the line, :func:`compose` the line
from the fields, and :func:`settle` keeps both in step when one of them changes. Entries saved
before version 1.16 only have the line; their fields are made from it when they are read.

The extension does the same in ``extension/lib/address.js``. ``tests/address_cases.json`` checks
both.
"""

from __future__ import annotations

import functools
import json
import re
from pathlib import Path

from .cantons import CANTONS
from .places import COUNTRIES, plain

#: The fields: keys of a record, and attributes of :class:`~jobmarmot.models.Application`.
PARTS: tuple[str, ...] = ("street", "house_number", "po_box", "postcode", "town", "country")

#: Letters written before a postcode ("D-79100") that are not the ISO code of the country.
POST_PREFIXES: dict[str, str] = {"D": "DE", "A": "AT", "F": "FR", "I": "IT", "FL": "LI", "L": "LU",
                                 "B": "BE", "S": "SE"}

# The patterns below are written for Python and JavaScript alike.
_TOWN = re.compile(r"^(?:([A-Z]{1,2})[- ])?(\d{4,5})\s+([^\d\s].*?)(?:\s*\([A-Z]{2}\))?$")
_DUTCH = re.compile(r"^(?:NL[- ])?(\d{4}\s?[A-Z]{2})\s+([^\d\s].*)$")
_BOX = re.compile(r"^(.*?)\s*\b(?:case postale|postfach|casella postale|bo[iî]te postale|p\.?\s?o\.?\s?box|"
                  r"c\.?p\.?|b\.?p\.?)\s*(\d[\d ]*)$", re.I)
_BOX_ALONE = re.compile(r"^(?:case postale|postfach|casella postale|p\.?\s?o\.?\s?box)$", re.I)
_NUMBER_LAST = re.compile(r"^(.*[^\d\s])\s+(\d+\s?[a-z]?(?:\s?[-/–+]\s?\d+\s?[a-z]?)?)$", re.I)
_NUMBER_FIRST = re.compile(r"^(\d+\s?(?:bis|ter|[a-z])?)\s+((?:rue|avenue|av\.|chemin|ch\.|route|place|quai|"
                           r"boulevard|bd|all[ée]e|impasse|passage|cours)\s.*)$", re.I)


@functools.lru_cache(maxsize=1)
def names() -> dict[str, tuple[str, ...]]:
    """ISO code → name of the country in French, German, Italian and English, then others."""
    file = Path(__file__).parent / "data" / "countries.json"
    known = json.loads(file.read_text(encoding="utf-8"))
    return {code: (*own, *(name for name in COUNTRIES.get(code, ()) if name not in own))
            for code, own in known.items()}


@functools.lru_cache(maxsize=1)
def _codes() -> dict[str, str]:
    return {plain(name): code for code, own in names().items() for name in own}


def country_code(text: str) -> str:
    """The ISO code of a country from its name in four languages, or from the code; else "".

    Examples
    --------
    >>> country_code("Allemagne"), country_code("at"), country_code("Alsace")
    ('DE', 'AT', '')
    """
    code = text.strip().upper()
    return code if code in names() else _codes().get(plain(text), "")


def country_name(code: str, language: str = "fr") -> str:
    """The name of a country; what is not a known code is given back."""
    known = names().get(code)
    return known[("fr", "de", "it", "en").index(language)] if known else code


def _analyse(text: str) -> tuple[dict[str, str], list[str]]:
    """The fields of an address, and the lines before the street that have no field."""
    out = dict.fromkeys(PARTS, "")
    lines = [" ".join(p.split()) for p in re.split(r"[,;\n]", text or "")]
    lines = [p for p in lines if p]
    if lines:
        last = lines[-1]
        if re.fullmatch(r"[A-Z]{2}", last):
            # "BE" and "FR" are cantons too; only a longer postcode tells that it is a country.
            canton = last in CANTONS and not re.search(r"(?<!\d)\d{5}(?!\d)", text)
            code = "" if canton else country_code(last)
            if code or canton:
                lines.pop()
        else:
            code = _codes().get(plain(last), "")
            # These are towns as well.
            if code and (len(lines) > 1 or code not in ("LU", "MC", "SG")):
                lines.pop()
        out["country"] = code
    at = len(lines)
    for i, line in enumerate(lines):
        dutch = _DUTCH.match(line) if out["country"] == "NL" or line.startswith("NL") else None
        if dutch:
            out["postcode"], out["town"] = dutch.groups()
            out["country"] = "NL"
        else:
            found = _TOWN.match(line)
            if not found:
                continue
            prefix, out["postcode"], out["town"] = found.groups()
            prefix = POST_PREFIXES.get(prefix or "", prefix or "")
            out["country"] = out["country"] or (prefix if prefix in names() else "") or (
                "CH" if len(out["postcode"]) == 4 else "")
        at = i
        break
    before = lines[:at]
    if at == len(lines):
        # "Chur, Graubünden", "Greater Zurich Area", or "Rue du Marché 1, Fribourg".
        named = next((i for i, line in enumerate(lines) if not re.search(r"\d", line)
                      and not _BOX_ALONE.match(line)), None)
        if named is None:
            return out, before
        out["town"] = re.sub(r"\s*\([A-Z]{2}\)$", "", lines[named])
        before = lines[:named]
    rest = []
    for line in before:
        box = _BOX.match(line)
        if box and not out["po_box"]:
            out["po_box"] = box[2].strip()
            line = box[1].strip()
        if line:
            rest.append(line)
    # The street stands next to the town. Another line only counts if it alone has a number.
    at = next((i for i in range(len(rest) - 1, -1, -1) if re.search(r"\d", rest[i])), len(rest) - 1)
    if rest:
        line = rest.pop(at)
        if re.fullmatch(r"\d+\s?[a-zA-Z]?", line) and at < len(rest):
            out["street"], out["house_number"] = rest.pop(at), line  # "12, rue de la Gare"
        elif found := _NUMBER_FIRST.match(line):
            out["house_number"], out["street"] = found.groups()
        elif found := _NUMBER_LAST.match(line):
            out["street"], out["house_number"] = found.groups()
        elif not (_BOX_ALONE.match(line) and out["po_box"]):
            out["street"] = line
    return out, rest


def split(text: str) -> dict[str, str]:
    """The fields of an address written in one line; "" for what is not recognised.

    Parameters
    ----------
    text : str
        For example a line of a cover letter, or the place LinkedIn shows.

    Returns
    -------
    dict of str to str
        Every key of :data:`PARTS`. The country is an ISO code. A postcode of four digits is
        taken for a Swiss one unless the address names another country.

    Examples
    --------
    >>> list(split("Rue du Marché 1, Case postale 12, 1700 Fribourg").values())
    ['Rue du Marché', '1', '12', '1700', 'Fribourg', 'CH']
    >>> list(split("Chur, Graubünden, Switzerland").values())
    ['', '', '', '', 'Chur', 'CH']
    """
    return _analyse(text)[0]


def compose(parts: dict[str, str], former: str = "") -> str:
    """The address in one line.

    Parameters
    ----------
    parts : dict
        Values by the keys of :data:`PARTS`.
    former : str, optional
        The line until now. What it has before the street, such as a building, is kept.

    Examples
    --------
    >>> compose({"street": "Hauptstr.", "house_number": "5", "postcode": "79100",
    ...          "town": "Freiburg", "country": "DE"})
    'Hauptstr. 5, 79100 Freiburg, Allemagne'
    """
    get = lambda key: (parts.get(key) or "").strip()  # noqa: E731 - local shorthand
    country = get("country")
    return ", ".join(filter(None, (
        *_analyse(former)[1], f"{get('street')} {get('house_number')}".strip(),
        f"Case postale {get('po_box')}" if get("po_box") else "",
        f"{get('postcode')} {get('town')}".strip(),
        country_name(country) if country not in ("", "CH") else "")))


def completed(row: dict[str, str], line: str = "location") -> dict[str, str]:
    """*row* with the fields made from its line, if it has none of them."""
    if row.get(line) and not any(row.get(key) for key in PARTS):
        return {**row, **split(row[line])}
    return row


def settle(old: dict[str, str], new: dict[str, str], line: str = "location") -> dict[str, str]:
    """Bring the line and the fields of an address in step after a change.

    Parameters
    ----------
    old : dict
        The record until now; may be empty.
    new : dict
        The changed values, which may hold the line, some of the fields, or both.
    line : str, default "location"
        Key of the line.

    Returns
    -------
    dict of str to str
        *new*, with the values that follow from it. Changed fields win over a changed line.
    """
    former = old.get(line) or ""
    if any(key in new and new[key] != (old.get(key) or "") for key in PARTS):
        parts = {key: new.get(key, old.get(key)) or "" for key in PARTS}
        text = new.get(line, former)
        # A line that says the same, perhaps with the canton or a building, stays.
        return {**new, line: text if text and split(text) == parts else compose(parts, text)}
    if line in new and new[line] != former:
        return {**new, **split(new[line])}
    return new
