"""
What is written into a cover letter around its text: addresses, subject, reference and date.

A template holds **fields** such as ``{{company}}``, the same in Word and in LaTeX
(:mod:`jobmarmot.lettertemplates`). Their values come from a :class:`Letter`, which starts with what
the post says and which the user can change. :data:`PARTS` lists what the user can leave out,
for one letter or, in the settings, for all of them. A part that is left out is empty, and the
template then drops its line.

Besides the simple fields there are ready-made ones, which do not leave holes when a part is
missing:

- ``{{recipient}}`` and ``{{sender}}`` are whole address blocks; ``{{recipient1}}``,
  ``{{recipient2}}``, ... are their lines, for a template with two columns;
- ``{{reference}}``, ``{{subject}}`` and ``{{place_date}}`` are whole lines in the language of
  the letter.

:data:`FIELDS` explains each of them to the user.
"""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Collection
from dataclasses import dataclass, field

from .addresses import country_name
from .i18n import mark
from .models import Application
from .texts import MONTHS

#: Languages of a letter, by their code.
LANGUAGES: tuple[str, ...] = ("fr", "de", "it", "en")

#: What can be left out → its name for the user.
PARTS: dict[str, str] = {
    "contact": mark("Personne de contact"), "role": mark("Fonction ou service"),
    "company": mark("Entreprise"), "street": mark("Rue et numéro"),
    "po_box": mark("Case postale"), "town": mark("NPA et localité"), "country": mark("Pays"),
    "ref": mark("Référence annonce"), "title": mark("Titre du poste"), "rate": mark("Taux (%)"),
    "url": mark("Lien de l'annonce"), "place_date": mark("Lieu et date"),
    "sender_address": mark("Votre adresse"), "sender_email": mark("Votre e-mail"),
    "sender_phone": mark("Votre téléphone")}

#: Parts inserted until the user decides otherwise. A link is of little use on paper.
DEFAULT_PARTS: tuple[str, ...] = tuple(key for key in PARTS if key != "url")

#: What is known about the sender → its name for the user.
SENDER: dict[str, str] = {
    "name": mark("Prénom et nom"), "street": mark("Rue et numéro"), "town": mark("NPA et localité"),
    "email": mark("E-mail"), "phone": mark("Téléphone"), "place": mark("Lieu de la signature")}

#: Most lines of an address block that a template can hold.
MOST_LINES = 9

#: Fields of a template → explanation for the user.
FIELDS: dict[str, str] = {
    "recipient": mark("Destinataire, toutes les lignes"),
    "recipient1": mark("Destinataire, une ligne (1 à 9)"),
    "sender": mark("Expéditeur, toutes les lignes"),
    "sender1": mark("Expéditeur, une ligne (1 à 9)"),
    "attention": mark("« À l'attention de: » dans la langue de la lettre"),
    "reference": mark("« Référence: » et la référence de l'annonce"),
    "subject": mark("« Concerne: » et l'objet de la lettre"),
    "post_link": mark("« Annonce: » et son lien"),
    "salutation": mark("Formule d'appel"), "body": mark("Texte de la lettre"),
    "place_date": mark("Lieu et date"), "place": mark("Lieu de la signature"),
    "date": mark("Date"), "contact": mark("Personne de contact"),
    "role": mark("Fonction ou service"), "company": mark("Entreprise"),
    "street": mark("Rue et numéro"), "po_box": mark("Case postale"),
    "town": mark("NPA et localité"), "country": mark("Pays"), "title": mark("Titre du poste"),
    "rate": mark("Taux (%)"), "ref": mark("Référence annonce"), "url": mark("Lien de l'annonce"),
    "sender_name": mark("Prénom et nom"), "sender_street": mark("Votre rue et numéro"),
    "sender_town": mark("Vos NPA et localité"), "sender_email": mark("Votre e-mail"),
    "sender_phone": mark("Votre téléphone"), "babel": mark("Langue pour LaTeX (babel)")}

#: Words of a letter by language. French puts a no-break space before a colon.
WORDS: dict[str, dict[str, str]] = {
    "fr": {"attention": "À l’attention de\u00a0:", "reference": "Référence\u00a0: {}",
           "subject": "Concerne\u00a0: {}", "post": "Annonce\u00a0: {}",
           "application": "Postulation au poste de {}", "bare": "Postulation",
           "po_box": "Case postale {}", "place_date": "{}, le {}", "babel": "french",
           "anybody": "Madame, Monsieur,", "woman": "Madame {},", "man": "Monsieur {},"},
    "de": {"attention": "Zuhanden von:", "reference": "Referenz: {}", "subject": "Betreff: {}",
           "post": "Inserat: {}", "application": "Bewerbung als {}", "bare": "Bewerbung",
           "po_box": "Postfach {}", "place_date": "{}, {}", "babel": "ngerman",
           "anybody": "Sehr geehrte Damen und Herren", "woman": "Sehr geehrte Frau {}",
           "man": "Sehr geehrter Herr {}"},
    "it": {"attention": "All’attenzione di:", "reference": "Riferimento: {}",
           "subject": "Oggetto: {}", "post": "Annuncio: {}",
           "application": "Candidatura per il posto di {}", "bare": "Candidatura",
           "po_box": "Casella postale {}", "place_date": "{}, {}", "babel": "italian",
           "anybody": "Gentili Signore, egregi Signori,", "woman": "Gentile Signora {},",
           "man": "Egregio Signor {},"},
    "en": {"attention": "To the attention of:", "reference": "Reference: {}",
           "subject": "Subject: {}", "post": "Job post: {}",
           "application": "Application for the position of {}", "bare": "Application",
           "po_box": "P.O. Box {}", "place_date": "{}, {}", "babel": "english",
           "anybody": "Dear Sir or Madam,", "woman": "Dear Ms {},", "man": "Dear Mr {},"},
}

_WOMAN = re.compile(r"^(?:mme|madame|mlle|frau|mrs\.?|ms\.?|sig\.ra|signora|gentile signora)\s+", re.I)
_MAN = re.compile(r"^(?:m\.|mr\.?|monsieur|herrn?|sig\.|signore?|egregio signore?)\s+", re.I)
_DEGREE = re.compile(r"^(?:prof(?:essor|\.)?|dr\.?|dre|dott\.?(?:ssa)?|ph\.?\s?d\.?)\s+", re.I)

#: Frequent short words that only one of the languages has, or nearly so.
_FREQUENT = {
    "fr": "le les des une est pour dans avec vous nous votre sur et du au aux",
    "de": "der die das und mit für sie wir ihre ein eine einen ist im zu von den",
    "it": "il gli della delle che per con una sono nel di lo nostro e alla",
    "en": "the and of to with for you we your our is are in on will as"}


@dataclass
class Letter:
    """A cover letter: the parts around the text, and the text.

    Attributes
    ----------
    language : str
        One of :data:`LANGUAGES`.
    contact, role, company, street, po_box, town, country : str
        The recipient. ``town`` includes the postcode, and ``country`` is a name, "" for
        Switzerland.
    ref, title, rate, url : str
        The post. ``rate`` has no percent sign.
    subject, salutation : str
        As written in the letter, the subject without "Concerne:". See :func:`subject`
        and :func:`salutation` for what is proposed.
    body : str
        The text from after the salutation to the closing, with an empty line between
        paragraphs. It may hold fields too.
    day : datetime.date
        Its date.
    """

    language: str = "fr"
    contact: str = ""
    role: str = ""
    company: str = ""
    street: str = ""
    po_box: str = ""
    town: str = ""
    country: str = ""
    ref: str = ""
    title: str = ""
    rate: str = ""
    url: str = ""
    subject: str = ""
    salutation: str = ""
    body: str = ""
    day: dt.date = field(default_factory=dt.date.today)


def guess_language(text: str, default: str = "fr") -> str:
    """The language of a text, from its most frequent short words.

    Examples
    --------
    >>> guess_language("Wir suchen für das Labor eine Person mit Erfahrung")
    'de'
    >>> guess_language("", "en")
    'en'
    """
    words = re.findall(r"[^\W\d_]+", text.lower())
    points = {code: sum(w in known for w in words)
              for code, known in ((c, set(f.split())) for c, f in _FREQUENT.items())}
    best = max(points, key=points.get)
    return best if points[best] else default


def salutation(contact: str, language: str) -> str:
    """How the letter addresses the contact person.

    The first of several names is taken for a first name, and a degree replaces "Ms" and "Mr" in
    English. Without "Mme", "Herr" and the like, nothing is guessed from the first name.

    Parameters
    ----------
    contact : str
        For example "Mme Claire Dupont Favre"; may be empty.
    language : str
        One of :data:`LANGUAGES`.

    Examples
    --------
    >>> salutation("Mme Claire Dupont Favre", "fr")
    'Madame Dupont Favre,'
    >>> salutation("Prof. Dr. Hans K. Muster", "en")
    'Dear Professor Muster,'
    >>> salutation("Claire Dupont", "fr"), salutation("Claire Dupont", "en")
    ('Madame, Monsieur,', 'Dear Claire Dupont,')
    """
    words = WORDS[language]
    name = re.split(r"[,(/;\n]", contact)[0].strip()
    kind, degree = "", ""
    while True:
        if m := _WOMAN.match(name):
            kind = "woman"
        elif m := _MAN.match(name):
            kind = "man"
        elif m := _DEGREE.match(name):
            if not degree:
                degree = "Professor" if m[0].lower().startswith("prof") else "Dr"
        else:
            break
        name = name[m.end():].strip()
    if not name or re.search(r"\d|@", name):
        return words["anybody"]
    parts = name.split()
    last = parts[1:] if len(parts) > 1 else parts
    while len(last) > 1 and re.fullmatch(r"[^\W\d_]\.?", last[0]):
        last = last[1:]  # initials of other first names
    family = " ".join(last)
    if language == "en" and degree:
        return f"Dear {degree} {family},"
    if kind:
        return words[kind].format(f"{degree} {family}" if degree == "Dr" and language == "de" else family)
    return f"Dear {name}," if language == "en" else words["anybody"]


def _in_sentence(title: str) -> str:
    """A title inside a French or Italian sentence, where a common noun has no capital.

    "Data Scientist" and "PFAS" keep theirs: the first word only loses it if it is an
    ordinary one and the others show that the title is not written in capitals.
    """
    words = title.split()
    others = [w for w in words[1:] if w[:1].isupper() and not w[1:2].isupper()]
    if others or title[:2].isupper() or len(words) < 2:
        return title
    return title[:1].lower() + title[1:]


def subject(title: str, rate: str, language: str) -> str:
    """The subject of the letter, without the word before it.

    Parameters
    ----------
    title, rate : str
        Of the post; either may be empty. A rate is left out if the title already has one.
    language : str
        One of :data:`LANGUAGES`.

    Examples
    --------
    >>> subject("Ingénieur en environnement", "80", "fr")
    'Postulation au poste d’ingénieur en environnement (80\\xa0%)'
    >>> subject("Data Engineer 50-80%", "50-80", "en")
    'Application for the position of Data Engineer 50-80%'
    """
    words = WORDS[language]
    title = " ".join(title.split())
    if not title:
        return words["bare"]
    if language in ("fr", "it"):
        title = _in_sentence(title)
    text = words["application"].format(title)
    if language == "fr" and re.match("[aeiouyàâéèêëîïôûœ]", title, re.I):
        text = text.replace(f"de {title}", f"d’{title}")
    rate = rate.strip(" %")
    if rate and not re.search(r"\d\s*%", title):
        text += f" ({rate.replace('-', '–')}{chr(160) if language == 'fr' else ''}%)"
    return text


def long_date(day: dt.date, language: str) -> str:
    """A date written out.

    Examples
    --------
    >>> long_date(dt.date(2026, 12, 1), "fr"), long_date(dt.date(2026, 12, 1), "de")
    ('1er décembre 2026', '1. Dezember 2026')
    """
    number = f"{day.day}." if language == "de" else \
        {"fr": "1er", "it": "1°"}.get(language, "1") if day.day == 1 else str(day.day)
    return f"{number} {MONTHS[language][day.month - 1]} {day.year}"


def from_application(a: Application, language: str, day: dt.date | None = None) -> Letter:
    """What an application, or a post made into one, says for its letter.

    Parameters
    ----------
    a : Application
        See :func:`jobmarmot.posts.as_application` for a post.
    language : str
        One of :data:`LANGUAGES`.
    day : datetime.date, optional
        Date of the letter; today by default.
    """
    # Some posts name the employer and the town only, and the town then has no postcode.
    letter = Letter(
        language=language, contact=a.contact, company=a.company,
        street=f"{a.street} {a.house_number}".strip(), po_box=a.po_box,
        town=f"{a.postcode} {a.town}".strip(),
        country="" if a.country in ("", "CH") else country_name(a.country, language),
        ref=a.ref, title=a.title, rate=a.rate, url=a.post_url or a.url, day=day or dt.date.today())
    letter.subject = subject(a.title, a.rate, language)
    letter.salutation = salutation(a.contact, language)
    return letter


def values(letter: Letter, sender: dict[str, str], parts: Collection[str]) -> dict[str, str]:
    """The value of every field of a template.

    Parameters
    ----------
    letter : Letter
        The letter.
    sender : dict of str to str
        Values by the keys of :data:`SENDER`; a missing one is empty.
    parts : collection of str
        Keys of :data:`PARTS` that are inserted.

    Returns
    -------
    dict of str to str
        By the names of :data:`FIELDS`, with the lines up to :data:`MOST_LINES`. A line break
        is ``"\\n"``, and an empty line separates the paragraphs of ``body``.
    """
    words = WORDS[letter.language]
    me = {key: sender.get(key, "").strip() for key in SENDER}
    out = {key: getattr(letter, key).strip() if key in parts else ""
           for key in ("contact", "role", "company", "street", "po_box", "town", "country", "ref",
                       "title", "rate", "url")}
    if out["po_box"] and out["po_box"].replace(" ", "").isdigit():
        out["po_box"] = words["po_box"].format(out["po_box"])
    if out["rate"] and not out["rate"].endswith("%"):
        out["rate"] += "%"
    out["sender_name"] = me["name"]
    for key in ("street", "town"):
        out[f"sender_{key}"] = me[key] if "sender_address" in parts else ""
    for key in ("email", "phone"):
        out[f"sender_{key}"] = me[key] if f"sender_{key}" in parts else ""
    dated = "place_date" in parts
    # "1700 Fribourg" is an address; a letter is written in "Fribourg".
    place = me["place"] or re.sub(r"^(?:[A-Z]{1,2}-)?\d{4,5}\s+", "", me["town"])
    out["place"] = place if dated else ""
    out["date"] = long_date(letter.day, letter.language) if dated else ""
    out["place_date"] = words["place_date"].format(place, out["date"]) if dated and place \
        else out["date"]
    blocks = {"recipient": [out[k] for k in ("contact", "role", "company", "street", "po_box", "town",
                                            "country")],
              "sender": [out[f"sender_{k}"] for k in ("name", "street", "town", "email", "phone")]}
    for name, block in blocks.items():
        lines = [line for text in block for line in text.split("\n") if line.strip()][:MOST_LINES]
        out[name] = "\n".join(lines)
        out.update({f"{name}{n}": lines[n - 1] if n <= len(lines) else ""
                    for n in range(1, MOST_LINES + 1)})
    out["attention"] = words["attention"] if out["recipient"] else ""
    out["reference"] = words["reference"].format(out["ref"]) if out["ref"] else ""
    out["subject"] = words["subject"].format(letter.subject.strip()) if letter.subject.strip() else ""
    out["post_link"] = words["post"].format(out["url"]) if out["url"] else ""
    out["salutation"] = letter.salutation.strip()
    out["babel"] = words["babel"]
    # The text may use the other fields, but not itself.
    out["body"] = fill_text(letter.body.strip(), out)
    return out


#: A field in a template or in a text.
FIELD = re.compile(r"\{\{[ \u00a0]*([a-z][a-z_]*\d?)[ \u00a0]*\}\}")


def fill_text(text: str, known: dict[str, str]) -> str:
    """Replace the fields of a plain text; unknown ones stay, so that they are seen.

    Examples
    --------
    >>> fill_text("Chez {{company}} {{x}}", {"company": "Exemple SA"})
    'Chez Exemple SA {{x}}'
    """
    return FIELD.sub(lambda m: known.get(m[1], m[0]), text)

