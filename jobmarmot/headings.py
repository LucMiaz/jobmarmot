"""
What a section of a job post is about, told from its heading.

Posts come in German, French, Italian and English, and each employer has its own words. The
kind of a section only decides its colour, so a wrong guess does no harm, and a heading that is
not recognised stays neutral.

The extension uses the same patterns: ``packaging/build_shared.py`` writes them in
``extension/lib/headings.js``. So only what Python and JavaScript understand alike is used.
"""

from __future__ import annotations

import re

from .posts import HEADINGS, fold, numbered

#: Patterns for a folded heading (small letters without accents), by kind of section. The
#: first kind that fits counts: "À propos de vous" is no company, "Was wir bieten" no task.
KINDS: dict[str, str] = {
    "offer": r"\b(what we offer|we offer|employment conditions|working conditions|our offer|"
             r"benefits?|perks|salary|wir (ihnen |dir )?bieten|bieten wir|"
             r"angebot|das bieten|lohn|gehalt|vorteile|arbeitsbedingungen|"
             r"nous (vous )?(offrons|proposons)|offrons|avantages|salaire|remuneration|"
             r"conditions (de travail|d.engagement|d.emploi)|notre offre|perspectives|offriamo|"
             r"la nostra offerta|vantaggi|stipendio|condizioni)\b",
    "profile": r"\b(about you|who you are|you (bring|have|are|offer)|you.ll bring|"
               r"selection criteria|your (profile|background|skills)|"
               r"a propos de vous|vous (etes|avez|apportez|possedez|disposez)|votre bagage|"
               r"uber (dich|sie)|(sie|du) (bring\w*|hast|haben|bist|sind|verfug\w*)|"
               r"(bringen|bringst) (sie|du)|das bring\w*|chi sei|cosa porti|su di (te|lei))\b"
               r"|profil|anforderung|requirement|qualifi|qualification|competence|kompetenz|"
               r"exigence|voraussetzung|requisit|kenntnis|\bformation|ausbildung|\bskills|"
               r"\bexperience|erfahrung|competenze|esperienza|formazione",
    "company": r"\b(about (us|the (company|team|employer|institut\w*))|who we are|our (company|team)|"
               r"uber uns|wir sind|wer wir sind|unser (team|unternehmen)|qui sommes.nous|"
               r"a propos de (nous|l.entreprise)|notre (entreprise|equipe|societe)|chi siamo|"
               r"su di noi|la nostra (azienda|societa))\b"
               r"|unternehmen|\bentreprise|\bcompany|arbeitgeber|\bemployeur|\bemployer|\bazienda",
    "tasks": r"\b(what you.{0,12} do|you will|your (role|job|mission|impact)|the (role|job|position)|"
             r"about the (role|job|position)|a propos (du poste|de l.(offre|emploi))|(votre|le) poste|"
             r"ihr(e)? (job|rolle)|"
             r"dein(e)? (job|rolle)|das (erwartet|machst|bewegen|tun)|la posizione|il ruolo)\b"
             r"|\btache|mission|aufgabe|\btask|responsib|responsabilit|verantwort|compiti|mansioni|"
             r"activit|attivita|tatigkeit|\bduties|cahier des charges|stellenbeschr|"
             r"job description|description du poste|descrizione",
    "apply": r"\b(apply|how to|next steps?|interested|interesse|interessiert|interessato|contact\w*|"
             r"kontakt\w*|contatt\w*|postul\w*|bewerb\w*|candid\w*|application|questions?|fragen|"
             r"renseignements|auskunfte?|auskunft|informations? complementaires|domande|"
             r"dossier|delai)\b",
}

#: Headings that JobMarmot writes itself, for the extension.
OWN: list[str] = sorted({heading for pair in HEADINGS.values() for heading in pair})

_PATTERNS = {kind: re.compile(pattern) for kind, pattern in KINDS.items()}


def kind_of(heading: str) -> str:
    """The kind of section below a heading; "" if it is not recognised.

    Examples
    --------
    >>> [kind_of(h) for h in ("Ihre Aufgaben", "Votre profil:", "What we offer", "Divers")]
    ['tasks', 'profile', 'offer', '']
    """
    folded = fold(heading)
    return next((kind for kind, pattern in _PATTERNS.items() if pattern.search(folded)), "")


def sections(text: str) -> list[tuple[int, str, str, str]]:
    """The lines of a description, each with the kind of section it is in.

    Returns
    -------
    list of (int, str, str, str)
        Number of the line in the text, from 0; "head", "bullet" or "text" as in
        :func:`jobmarmot.posts.layout`; kind of the section, "" before the first heading or
        below one that is not recognised; and the line without its bullet.

    Examples
    --------
    >>> sections("Votre profil\\n• Latin")
    [(0, 'head', 'profile', 'Votre profil'), (1, 'bullet', 'profile', 'Latin')]
    """
    out, section = [], ""
    for number, form, line in numbered(text):
        if form == "head":
            section = kind_of(line)
        out.append((number, form, section, line))
    return out
