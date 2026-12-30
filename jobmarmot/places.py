"""
Names of cantons and countries, to filter posts by place.

The user types cantons, towns, regions and countries in one field (:func:`split`). A canton is
recognised by its code or name and a country by its name in four languages or its ISO code.
Everything else is searched in the place that a post names, so "Alsace" does not find a post
that only says "Strasbourg".

Posts often name a town but no canton, or a region of several cantons. :func:`cantons_in` finds
the canton of a Swiss town with ``data/towns.txt``, made from the official index of localities
of swisstopo (https://www.swisstopo.admin.ch/en/official-directory-of-towns-and-cities).
"""

from __future__ import annotations

import csv
import functools
import re
import unicodedata
from pathlib import Path

from .cantons import CANTONS

#: Cantons in the four languages, in the form of :func:`plain`. The addresses of
#: publicjobs.ch hold them in German and French.
CANTON_NAMES: dict[str, str] = {
    "aargau": "AG", "argovie": "AG", "argovia": "AG", "appenzell-innerrhoden": "AI",
    "appenzell-rhodes-interieures": "AI", "appenzello-interno": "AI",
    "appenzell-ausserrhoden": "AR", "appenzell-rhodes-exterieures": "AR",
    "appenzello-esterno": "AR", "bern": "BE", "berne": "BE", "berna": "BE",
    "basel-landschaft": "BL", "bale-campagne": "BL", "basilea-campagna": "BL",
    "basel-stadt": "BS", "bale-ville": "BS", "basilea-citta": "BS", "freiburg": "FR",
    "fribourg": "FR", "friburgo": "FR", "genf": "GE", "geneve": "GE", "geneva": "GE",
    "ginevra": "GE", "glarus": "GL", "glaris": "GL", "glarona": "GL", "graubuenden": "GR",
    "grisons": "GR", "grigioni": "GR", "jura": "JU", "giura": "JU", "luzern": "LU",
    "lucerne": "LU", "lucerna": "LU", "neuenburg": "NE", "neuchatel": "NE", "nidwalden": "NW",
    "nidwald": "NW", "nidvaldo": "NW", "obwalden": "OW", "obwald": "OW", "obvaldo": "OW",
    "st-gallen": "SG", "saint-gall": "SG", "st-gall": "SG", "san-gallo": "SG",
    "schaffhausen": "SH", "schaffhouse": "SH", "sciaffusa": "SH", "solothurn": "SO",
    "soleure": "SO", "soletta": "SO", "schwyz": "SZ", "svitto": "SZ", "thurgau": "TG",
    "thurgovie": "TG", "turgovia": "TG", "tessin": "TI", "ticino": "TI", "uri": "UR",
    "waadt": "VD", "vaud": "VD", "wallis": "VS", "valais": "VS", "vallese": "VS", "zug": "ZG",
    "zoug": "ZG", "zugo": "ZG", "zuerich": "ZH", "zurich": "ZH", "zurigo": "ZH",
}

#: Names that the index of localities does not have: towns in another language, and what
#: German puts before a region ("Zürcher Oberland").
OTHER_NAMES: dict[str, str] = {
    "bale": "BS", "basilea": "BS", "basle": "BS", "bienne": "BE", "berner": "BE",
    "berthoud": "BE", "thoune": "BE", "delsberg": "JU", "pruntrut": "JU", "sitten": "VS",
    "siders": "VS", "viege": "VS", "biel": "BE", "epfl": "VD", "morat": "FR", "winterthour": "ZH", "zuercher": "ZH",
}

#: Names of villages that are also usual words of an address or a sentence ("Alle Standorte").
#: They only count when nothing else is written.
USUAL_WORDS: frozenset[str] = frozenset(
    ("alle", "chemin", "mon", "pont", "port", "rue", "sur", "villa"))

#: ISO code → names in French, German, Italian and English, then other usual ones.
COUNTRIES: dict[str, tuple[str, ...]] = {
    "AT": ("Autriche", "Österreich", "Austria"),
    "AU": ("Australie", "Australien", "Australia"),
    "BE": ("Belgique", "Belgien", "Belgio", "Belgium", "België"),
    "BG": ("Bulgarie", "Bulgarien", "Bulgaria"),
    "BR": ("Brésil", "Brasilien", "Brasile", "Brazil", "Brasil"),
    "CA": ("Canada", "Kanada"),
    "CH": ("Suisse", "Schweiz", "Svizzera", "Switzerland"),
    "CN": ("Chine", "China", "Cina"),
    "CY": ("Chypre", "Zypern", "Cipro", "Cyprus"),
    "CZ": ("Tchéquie", "Tschechien", "Cechia", "Czechia", "République tchèque",
           "Czech Republic"),
    "DE": ("Allemagne", "Deutschland", "Germania", "Germany"),
    "DK": ("Danemark", "Dänemark", "Danimarca", "Denmark", "Danmark"),
    "EE": ("Estonie", "Estland", "Estonia"),
    "ES": ("Espagne", "Spanien", "Spagna", "Spain", "España"),
    "FI": ("Finlande", "Finnland", "Finlandia", "Finland", "Suomi"),
    "FR": ("France", "Frankreich", "Francia"),
    "GB": ("Royaume-Uni", "Vereinigtes Königreich", "Regno Unito", "United Kingdom", "UK",
           "Grande-Bretagne", "Grossbritannien", "Great Britain", "England", "Scotland", "Wales"),
    "GR": ("Grèce", "Griechenland", "Grecia", "Greece"),
    "HR": ("Croatie", "Kroatien", "Croazia", "Croatia"),
    "HU": ("Hongrie", "Ungarn", "Ungheria", "Hungary"),
    "IE": ("Irlande", "Irland", "Irlanda", "Ireland"),
    "IN": ("Inde", "Indien", "India"),
    "IS": ("Islande", "Island", "Islanda", "Iceland"),
    "IT": ("Italie", "Italien", "Italia", "Italy"),
    "JP": ("Japon", "Japan", "Giappone"),
    "LI": ("Liechtenstein",),
    "LT": ("Lituanie", "Litauen", "Lituania", "Lithuania"),
    "LU": ("Luxembourg", "Luxemburg", "Lussemburgo"),
    "LV": ("Lettonie", "Lettland", "Lettonia", "Latvia"),
    "MC": ("Monaco",),
    "MT": ("Malte", "Malta"),
    "MX": ("Mexique", "Mexiko", "Messico", "Mexico"),
    "NL": ("Pays-Bas", "Niederlande", "Paesi Bassi", "Netherlands", "Nederland"),
    "NO": ("Norvège", "Norwegen", "Norvegia", "Norway", "Norge"),
    "NZ": ("Nouvelle-Zélande", "Neuseeland", "Nuova Zelanda", "New Zealand"),
    "PL": ("Pologne", "Polen", "Polonia", "Poland", "Polska"),
    "PT": ("Portugal", "Portogallo"),
    "RO": ("Roumanie", "Rumänien", "Romania"),
    "RS": ("Serbie", "Serbien", "Serbia"),
    "SE": ("Suède", "Schweden", "Svezia", "Sweden", "Sverige"),
    "SG": ("Singapour", "Singapur", "Singapore"),
    "SI": ("Slovénie", "Slowenien", "Slovenia"),
    "SK": ("Slovaquie", "Slowakei", "Slovacchia", "Slovakia"),
    "US": ("États-Unis", "Vereinigte Staaten", "Stati Uniti", "United States", "USA",
           "United States of America"),
}


def plain(text: str) -> str:
    """A name in small letters without accents, its words joined by hyphens.

    Examples
    --------
    >>> plain("Zürich"), plain("St. Gallen")
    ('zuerich', 'st-gallen')
    """
    text = text.strip().lower()
    for letter, pair in (("ä", "ae"), ("ö", "oe"), ("ü", "ue")):
        text = text.replace(letter, pair)
    text = unicodedata.normalize("NFD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z]+", "-", text).strip("-")


#: Towns whose name changes with the language, in the form of :func:`plain`. LinkedIn writes
#: "Berne" for a French reader, and the employer "Bern".
_NAMES = tuple(frozenset(group.split()) for group in (
    "bern berne berna", "basel bale basilea basle", "zuerich zurich zurigo", "geneve genf geneva ginevra",
    "luzern lucerne lucerna", "solothurn soleure soletta", "st-gallen saint-gall san-gallo sankt-gallen",
    "chur coire coira cuira", "fribourg freiburg friburgo freiburg-im-uechtland",
    "biel bienne biel-bienne", "neuchatel neuenburg", "sion sitten", "sierre siders", "winterthur winterthour",
    "schaffhausen schaffhouse sciaffusa", "thun thoune", "murten morat", "delemont delsberg",
    "lausanne losanna", "bellinzona bellinzone", "burgdorf berthoud", "visp viege"))


def same_town(a: str, b: str) -> bool:
    """Whether two names are of the same town, also in two languages.

    Examples
    --------
    >>> same_town("Bâle", "Basel"), same_town("Zurich", "Zürich"), same_town("Bern", "Biel/Bienne")
    (True, True, False)
    """
    a, b = plain(a), plain(b)
    return bool(a) and (a == b or any(a in group and b in group for group in _NAMES))


_COUNTRY_CODES = {plain(name): code for code, names in COUNTRIES.items() for name in names}


def cantons_of(place: str) -> list[str]:
    """The canton a place is named after, if there is one.

    Towns that do not bear the name of their canton are not known.

    Examples
    --------
    >>> cantons_of("Zürich"), cantons_of("Canton Basel-Stadt"), cantons_of("Olten")
    (['ZH'], ['BS'], [])
    """
    code = CANTON_NAMES.get(re.sub(r"^(?:canton|kanton)-(?:of-|de-|du-)?", "", plain(place)))
    return [code] if code else []


@functools.lru_cache(maxsize=1)
def _towns() -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    """The cantons by name of a town in the form of :func:`plain`, and by postcode."""
    names: dict[str, set[str]] = {}
    postcodes: dict[str, set[str]] = {}
    with open(Path(__file__).parent / "data" / "towns.txt", encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file, delimiter=";"):
            postcodes.setdefault(row["postcode"], set()).add(row["canton"])
            # "Biel/Bienne" has two names, and "Villette (Lavaux)" is mostly written without
            # what is in brackets.
            for name in row["town"].partition(" (")[0].split("/"):
                names.setdefault(plain(name), set()).add(row["canton"])
    # "Zürich" is the town and the canton, but some small towns are named like another canton.
    names.update({name: {code} for name, code in {**OTHER_NAMES, **CANTON_NAMES}.items()})
    return names, postcodes


def is_postcode(text: str) -> bool:
    """Whether the official index of the Swiss localities has a postcode.

    It has none that only serve boxes or a single company, such as 3003 Bern.
    """
    return text in _towns()[1]


def _named(text: str) -> list[set[str]]:
    """The cantons of each town or canton named in a text; the longest names come first."""
    names, words, out, i = _towns()[0], plain(text).split("-"), [], 0
    while i < len(words):
        for n in range(min(5, len(words) - i), 0, -1):
            name = "-".join(words[i:i + n])
            if name in names and (name not in USUAL_WORDS or n == len(words)):
                # The German town, not the canton.
                if words[i:i + 3] != ["freiburg", "im", "breisgau"]:
                    out.append(names[name])
                i += n
                break
        else:
            i += 1
    return out


@functools.lru_cache(maxsize=10_000)
def cantons_in(text: str, swiss: bool = True) -> frozenset[str]:
    """The cantons of the towns named in a place of work.

    Parameters
    ----------
    text : str
        The place as the post names it. Only its first line is read.
    swiss : bool, default True
        Whether the place is known to be in Switzerland, so that a postcode counts even if
        its town is not known. Austria has postcodes of four digits too.

    Returns
    -------
    frozenset of str
        Codes of the cantons; empty if no Swiss town is recognised. A town whose name
        exists in several cantons has all of them, unless the text tells which one it is.

    Examples
    --------
    >>> sorted(cantons_in("Winterthur")), sorted(cantons_in("Luzern oder Meiringen"))
    (['ZH'], ['BE', 'LU'])
    >>> sorted(cantons_in("Rue de Berne 5, 2000 Neuchâtel")), sorted(cantons_in("Singapore"))
    (['NE'], [])
    """
    text = text.strip().partition("\n")[0]
    postcodes = _towns()[1]
    found: set[str] = set()
    alone: set[str] = set()
    for match in re.finditer(r"(?<!\d)([1-9]\d{3})\s+(?=[^\W\d_])", text):
        here = postcodes.get(match[1], set())
        after = _named(re.split(r"[,;/]", text[match.end():])[0])
        # The number may also be a year: "Lehrbeginn August 2027".
        found.update(*(here & cantons for cantons in after))
        if not after:
            alone |= here
    if found:
        return frozenset(found)  # without the street, which may bear the name of a town
    written = set(re.findall(r"\b[A-Z]{2}\b", text)) & CANTONS.keys()
    for cantons in _named(text):
        found |= cantons & written or cantons
    return frozenset(found or (alone if swiss else ()))


def abroad_in(text: str) -> str:
    """The ISO code of the foreign country a place of work names; "" if it names none.

    Examples
    --------
    >>> abroad_in("Wien, Österreich"), abroad_in("Singapore"), abroad_in("Bern, Schweiz")
    ('AT', 'SG', '')
    """
    codes = (_COUNTRY_CODES.get(plain(part), "") for part in re.split(r"[,;/()\n]", text))
    return next((code for code in codes if code not in ("", "CH")), "")


def place_among(lines: list[str]) -> str:
    """The place of work among the short texts beside a post in a list.

    Only what is nothing but a name counts, since a department may hold one too
    ("Kantonsspital Basel, Pflege").

    Examples
    --------
    >>> place_among(["28.12.2026", "60%, Zurich, fixed-term"]), place_among(["Bern, Switzerland"])
    ('Zurich', 'Bern')
    >>> place_among(["100%, Singapore, fixed-term"]), place_among(["Dübendorf und Thun"])
    ('Singapore', 'Dübendorf, Thun')
    """
    for line in lines:
        parts = [part.strip() for part in re.split(
            r"[,;/|&]|\s(?:und|oder|et|ou|e|o|and|or)\s", line)]
        places = [part for part in parts if abroad_in(part) or (
            plain(part) in _towns()[0] and plain(part) not in USUAL_WORDS)]
        if places:
            return ", ".join(places)
    return ""


def country_of(name: str) -> str:
    """The ISO code of a country, from its name or its code; "" if it is not known.

    Examples
    --------
    >>> country_of("Schweden"), country_of("fr"), country_of("Alsace")
    ('SE', 'FR', '')
    """
    code = name.strip().upper()
    return code if code in COUNTRIES else _COUNTRY_CODES.get(plain(name), "")


def split(entries: list[str]) -> tuple[list[str], list[str]]:
    """Separate the codes of cantons from the other places typed by the user.

    A code that a canton shares with a country, such as FR or BE, is the canton.

    Examples
    --------
    >>> split(["be", "JU ne", "Lyon", "Suède", "San Gallo"])
    (['BE', 'JU', 'NE'], ['Lyon', 'Suède', 'San Gallo'])
    """
    cantons, places = [], []
    for entry in entries:
        codes = re.findall(r"\w+", entry.upper())
        if codes and all(code in CANTONS for code in codes):
            cantons += codes
        else:
            places.append(entry)
    return list(dict.fromkeys(cantons)), places
