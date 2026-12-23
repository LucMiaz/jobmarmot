"""
Cantons, and the language of the ORP form each of them uses.

The form 716.007 is federal: the unemployment insurance publishes the same
form in German (716.007 d), French (f) and Italian (i). The canton therefore
only decides which language is proposed first. In bilingual cantons it is the language of
the application, else the one of the majority; the user can choose the other.
"""

from __future__ import annotations

from .i18n import mark, tr

#: Code → (name, languages of the form, the most common first).
CANTONS: dict[str, tuple[str, tuple[str, ...]]] = {
    "AG": ("Aargau", ("de",)),
    "AI": ("Appenzell Innerrhoden", ("de",)),
    "AR": ("Appenzell Ausserrhoden", ("de",)),
    "BE": ("Bern / Berne", ("de", "fr")),
    "BL": ("Basel-Landschaft", ("de",)),
    "BS": ("Basel-Stadt", ("de",)),
    "FR": ("Fribourg / Freiburg", ("fr", "de")),
    "GE": ("Genève", ("fr",)),
    "GL": ("Glarus", ("de",)),
    "GR": ("Graubünden / Grigioni", ("de", "it")),
    "JU": ("Jura", ("fr",)),
    "LU": ("Luzern", ("de",)),
    "NE": ("Neuchâtel", ("fr",)),
    "NW": ("Nidwalden", ("de",)),
    "OW": ("Obwalden", ("de",)),
    "SG": ("St. Gallen", ("de",)),
    "SH": ("Schaffhausen", ("de",)),
    "SO": ("Solothurn", ("de",)),
    "SZ": ("Schwyz", ("de",)),
    "TG": ("Thurgau", ("de",)),
    "TI": ("Ticino", ("it",)),
    "UR": ("Uri", ("de",)),
    "VD": ("Vaud", ("fr",)),
    "VS": ("Valais / Wallis", ("fr", "de")),
    "ZG": ("Zug", ("de",)),
    "ZH": ("Zürich", ("de",)),
}

#: Choice for people who do not depend on a Swiss placement office.
ABROAD = mark("Hors de Suisse")


def labels() -> list[str]:
    """The entries of the list shown in the window, by name.

    Examples
    --------
    >>> labels()[0], labels()[-1]
    ('Aargau (AG)', 'Hors de Suisse')
    """
    return [f"{name} ({code})" for code, (name, _) in
            sorted(CANTONS.items(), key=lambda c: c[1][0])] + [tr(ABROAD)]


def label(code: str) -> str:
    """The list entry of a stored code; "" when none was chosen.

    Examples
    --------
    >>> label("JU"), label("")
    ('Jura (JU)', '')
    """
    if code == ABROAD:
        return tr(ABROAD)
    return f"{CANTONS[code][0]} ({code})" if code in CANTONS else ""


def code_of(text: str) -> str:
    """The code of a list entry, the reverse of :func:`label`.

    Examples
    --------
    >>> code_of("Valais / Wallis (VS)")
    'VS'
    """
    return ABROAD if text == tr(ABROAD) else text[-3:-1]


def language(code: str, preferred: str = "") -> str | None:
    """Language of the form proposed for a canton; None abroad or if unknown.

    In a canton with two languages, *preferred* decides if it is one of them.

    Examples
    --------
    >>> language("TI"), language("BE"), language("BE", "fr")
    ('it', 'de', 'fr')
    """
    if code not in CANTONS:
        return None
    spoken = CANTONS[code][1]
    return preferred if preferred in spoken else spoken[0]
