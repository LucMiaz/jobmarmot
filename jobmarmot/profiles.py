"""
What the user can do, and how well a post fits it.

The profile is a JSON file with occupations, fields, skills, languages and a degree. An AI
writes it from a CV and cover letters, with the instructions of ``data/ai/cv_to_profile.md``;
it holds neither a name nor an employer. It is then used in two ways:

- :meth:`Profile.fit` compares it with a post on this computer, without any AI. It only
  counts words, so it is quick and can be explained, but does not understand a text.
- :func:`export` writes a folder that the user can give to an AI of their choice, with the
  instructions of ``data/ai/match_jobs.md``. Its answer is read by :func:`read_notes`.

Nothing is sent anywhere by JobMarmot itself. Everything is in the settings folder:
``profile.json``, ``ai_notes.json`` with the remarks of the AI, and the folder ``ai`` with
the files for it.

The points of a post are added up as follows. An occupation only counts in the title:

    points = sum(weight * kind * place) - 2 * gaps
    kind   = 2 for an occupation, 1.5 for a field, 1 for a skill, -1.5 for what to avoid
    place  = 3 in the title, 1 in the text
    score  = 100 * points / (points + 10)

so that the first things found count most, and a long text does not win by its length alone.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import json
import os
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from .config import config_dir
from .i18n import mark, tr
from .models import Application
from .posts import Match, Post, Version, fold, found_in, pattern

#: Folder of the instructions that come with JobMarmot.
AI_DIR = Path(__file__).parent / "data" / "ai"

#: What the files name themselves, so that a wrong file is noticed.
PROFILE_FORMAT, NOTES_FORMAT = "jobmarmot-profile", "jobmarmot-matches"

#: Score from which a post without any word of the user is proposed.
GOOD = 50

#: Score from which a post without any word of the user is given to an AI, and how many
#: posts it is given at most: more do not fit in one answer.
RELATED, MOST = 25, 60

#: Points at which the score is 50.
HALF = 10

#: Lists of a profile, with what one of its entries counts.
KINDS: dict[str, float] = {"roles": 2, "fields": 1.5, "skills": 1, "avoid": -1.5}

#: Degrees in ascending order, with what names them in a post.
DEGREES: dict[str, tuple[str, ...]] = {
    "vocational": ("EFZ", "CFC", "AFC", "Berufslehre", "Lehrabschluss", "apprentissage"),
    "bachelor": ("Bachelor*", "BSc", "FH", "HES", "Hochschulabschluss", "Hochschulstudium",
                 "haute école", "scuola universitaria"),
    "master": ("Master", "MSc", "Masterabschluss", "Universitätsabschluss",
               "universitäres Hochschulstudium", "diplôme universitaire",
               "formation universitaire", "diploma universitario"),
    "phd": ("PhD", "Ph.D", "Doktorat", "Doktortitel", "doctorat", "dottorato",
            "doctoral degree", "doctorate"),
}
DEGREE_NAMES: dict[str, str] = {
    "vocational": mark("formation professionnelle"), "bachelor": mark("bachelor"),
    "master": mark("master"), "phd": mark("doctorat")}

#: Languages looked for in the requirements, as they are written there.
LANGUAGES: dict[str, tuple[str, str]] = {
    "fr": (mark("français"), r"franzosisch\w*|francais\w*|french|francese"),
    "de": (mark("allemand"), r"deutsch\w*|allemande?|german|tedesco|tedesca"),
    "en": (mark("anglais"), r"englisch\w*|anglaise?|english|inglese"),
    "it": (mark("italien"), r"italienisch\w*|italienn?e?|italian|italiano|italiana"),
}
_ANY_LANGUAGE = re.compile(r"\b(?:" + "|".join(
    f"(?P<{code}>{names})" for code, (_, names) in LANGUAGES.items()) + r")\b")

#: The levels of the European framework; a mother tongue is above them.
LEVELS: dict[str, int] = {"A1": 1, "A2": 2, "B1": 3, "B2": 4, "C1": 5, "C2": 6, "NATIVE": 7}

#: Levels described with words, the highest first.
_LEVEL_WORDS = (
    (6, re.compile(r"muttersprach|langue maternelle|mother tongue|\bnative|madrelingua")),
    (5, re.compile(r"verhandlungssicher|stilsicher|fliessend|fluent|\bcourant|parfaite? maitrise"
                   r"|excellent|sehr gute|tres bonne|very good|ottim[ao]")),
    (4, re.compile(r"\bgute|\bbonnes?\b|\bgood\b|\bbuon[ae]")))

#: What makes a requirement a wish.
_ONLY_A_WISH = re.compile(r"von vorteil|wunschenswert|idealerweise|\batout\b|souhaite|"
                          r"advantage|\basset\b|desirable|vantaggio")


@dataclass
class Item:
    """An occupation, field or skill.

    Attributes
    ----------
    name : str
        For the user.
    terms : list of str
        How posts write it, in several languages; as the words of a search.
    weight : int
        3 for what matters most, 1 for the rest.
    """

    name: str
    terms: list[str]
    weight: int = 2


@dataclass
class Fit:
    """How well a post fits a profile, and why.

    Attributes
    ----------
    score : int
        From 0 to 100.
    found : dict of str to list of str
        Names of the entries found, by the list of :data:`KINDS` that holds them.
    gaps : list of str
        What the post asks for and the profile lacks, for the user.
    """

    score: int = 0
    found: dict[str, list[str]] = field(default_factory=dict)
    gaps: list[str] = field(default_factory=list)


@dataclass
class Note:
    """What an AI has said about a post.

    Attributes
    ----------
    score : int
        From 0 to 100.
    reasons, gaps : list of str
        What speaks for the post, and what is missing.
    advice : str
        What to stress in an application.
    day : str
        ISO date of the answer.
    """

    score: int
    reasons: list[str] = field(default_factory=list)
    gaps: list[str] = field(default_factory=list)
    advice: str = ""
    day: str = ""


@dataclass
class Profile:
    """The qualifications of the user.

    Attributes
    ----------
    roles, fields, skills, avoid : list of Item
        Occupations looked for, fields of work, skills, and what is not wanted.
    languages : dict of str to str
        Code of the language → key of :data:`LEVELS`.
    degree : str
        Key of :data:`DEGREES`, or "" when unknown.
    summary : str
        A few sentences, only for an AI.
    updated : str
        ISO date.
    """

    roles: list[Item] = field(default_factory=list)
    fields: list[Item] = field(default_factory=list)
    skills: list[Item] = field(default_factory=list)
    avoid: list[Item] = field(default_factory=list)
    languages: dict[str, str] = field(default_factory=dict)
    degree: str = ""
    summary: str = ""
    updated: str = ""

    def __post_init__(self):
        self._known: dict[tuple, Fit] = {}  # thousands of posts are compared again and again

    @classmethod
    def from_text(cls, text: str) -> Profile:
        """Read a profile written by an AI or by hand.

        Parameters
        ----------
        text : str
            JSON, which may stand in the middle of an answer.

        Raises
        ------
        ValueError
            If it cannot be used; the message is for the user.
        """
        data = _json_in(text, PROFILE_FORMAT)
        lists = {}
        for key in KINDS:
            entries = data.get(key) or []
            if not isinstance(entries, list):
                raise ValueError(tr("« {key} » doit être une liste.").format(key=key))
            lists[key] = [item for entry in entries if (item := _item(entry))]
        if not any(lists[key] for key in ("roles", "fields", "skills")):
            raise ValueError(tr("Le profil ne contient ni métier, ni domaine, ni compétence."))
        languages = data.get("languages") or {}
        languages = languages if isinstance(languages, dict) else {}
        degree = str(data.get("degree") or "").lower()
        return cls(**lists, languages={
            str(code).lower()[:2]: str(level).upper() for code, level in languages.items()
            if str(level).upper() in LEVELS},
            degree=degree if degree in DEGREES else "", summary=str(data.get("summary") or ""),
            updated=str(data.get("updated") or "")[:10])

    def as_data(self) -> dict:
        """The content of the file."""
        return {"format": PROFILE_FORMAT, "version": 1, "updated": self.updated,
                "summary": self.summary, "degree": self.degree, "languages": self.languages,
                **{key: [dataclasses.asdict(item) for item in getattr(self, key)]
                   for key in KINDS}}

    def fit(self, post: Post) -> Fit:
        """Compare a post, in the language in which it fits best."""
        key = (post.key, *((code, v.title, len(v.text)) for code, v in post.versions.items()))
        if key not in self._known:
            self._known[key] = max((self._compare(v) for v in post.versions.values()),
                                   key=lambda fit: fit.score, default=Fit())
        return self._known[key]

    def _compare(self, version: Version) -> Fit:
        # All at once: each search has to treat the whole text first.
        terms = [t for kind in KINDS for item in getattr(self, kind) for t in item.terms]
        title, text = (set(found_in(terms, t)) for t in (version.title, version.text))
        points, found = 0.0, {}
        for kind, value in KINDS.items():
            for item in getattr(self, kind):
                if title.intersection(item.terms):
                    place = 3
                elif kind != "roles" and text.intersection(item.terms):
                    place = 1
                else:
                    continue
                points += item.weight * value * place
                found.setdefault(kind, []).append(item.name)
        gaps = self._gaps(version.text)
        points = max(0.0, points - 2 * len(gaps))
        return Fit(round(100 * points / (points + HALF)), found, gaps)

    def _gaps(self, text: str) -> list[str]:
        gaps = []
        if self.languages:
            for code, level in languages_asked(text).items():
                own = self.languages.get(code, "")
                if LEVELS.get(own, 0) < level:
                    asked = next(name for name, n in LEVELS.items() if n == level)
                    gaps.append(tr("{language}: {asked} demandé, {own} dans votre profil").format(
                        language=tr(LANGUAGES[code][0]), asked=asked, own=own or "–"))
        asked = degree_asked(text)
        order = list(DEGREES)
        if self.degree and asked and order.index(asked) > order.index(self.degree):
            gaps.append(tr("Diplôme demandé: {degree}").format(degree=tr(DEGREE_NAMES[asked])))
        return gaps


def languages_asked(text: str) -> dict[str, int]:
    """The languages a post requires, with their level where it can be told.

    Examples
    --------
    >>> languages_asked("Deutsch C1, Englisch B2")
    {'de': 5, 'en': 4}
    >>> languages_asked("Sehr gute Deutsch- und Französischkenntnisse")
    {'de': 5, 'fr': 5}
    >>> languages_asked("Italienisch C1 von Vorteil; bon niveau d'anglais")
    {}
    """
    asked: dict[str, int] = {}
    for line in re.split(r"[\n;]|\.\s", fold(text)):
        names = list(_ANY_LANGUAGE.finditer(line))
        if not names or _ONLY_A_WISH.search(line):
            continue
        words = next((level for level, words in _LEVEL_WORDS if words.search(line)), 0)
        for name, following in zip(names, [*names[1:], None]):
            after = line[name.end():following.start() if following else None]
            code = re.search(r"\b([abc][12])\b", after)
            level = LEVELS[code[1].upper()] if code else words
            if level:
                asked[name.lastgroup] = max(level, asked.get(name.lastgroup, 0))
    return asked


def degree_asked(text: str) -> str:
    """The lowest degree a post names, since the higher ones are then alternatives.

    Examples
    --------
    >>> degree_asked("Bachelor oder Master in Chemie"), degree_asked("PhD in ecology")
    ('bachelor', 'phd')
    """
    return next((degree for degree, names in DEGREES.items() if found_in(list(names), text)), "")


def _json_in(text: str, form: str) -> dict:
    """The JSON object in the answer of an AI, which often writes around it."""
    start, end = text.find("{"), text.rfind("}")
    if not 0 <= start < end:  # a question of the AI, for example, or half of its answer
        raise ValueError(tr("Il n'y a pas de réponse complète dans ce texte. Copiez tout le bloc que "
                            "l'IA vous donne, de la première à la dernière accolade."))
    try:
        data = json.loads(text[start:end + 1])
    except ValueError as exc:
        raise ValueError(tr("Ce texte n'est pas du JSON valable: {error}").format(
            error=exc)) from exc
    if not isinstance(data, dict) or data.get("format") != form:
        raise ValueError(tr("Ce n'est pas le bon fichier: « format » doit être « {form} ».").format(
            form=form))
    return data


def _number(value, low: int, high: int, default: int) -> int:
    try:
        return min(high, max(low, round(float(value))))
    except (TypeError, ValueError, OverflowError):
        return default


def _texts(value) -> list[str]:
    value = [value] if isinstance(value, str) else value if isinstance(value, list) else []
    return [" ".join(v.split())[:300] for v in value if isinstance(v, str) and v.strip()][:12]


def _item(entry) -> Item | None:
    """An entry of the file; None if nothing could be found with it."""
    entry = {"name": entry} if isinstance(entry, str) else entry
    if not isinstance(entry, dict) or not isinstance(entry.get("name"), str):
        return None
    # A term of one letter, such as the languages C and R, is found in every second post.
    terms = [t for t in _texts(entry.get("terms")) or _texts(entry["name"])
             if pattern(t) and len(re.sub(r"[\W_]", "", t)) > 1]
    return Item(" ".join(entry["name"].split()), terms,
                _number(entry.get("weight"), 1, 3, 2)) if terms else None


# ── Files ─────────────────────────────────────────────────────────────

def profile_path() -> Path:
    """Where the profile is kept."""
    return config_dir() / "profile.json"


#: What :func:`export` writes for an AI.
AI_FILES: tuple[str, ...] = ("INSTRUCTIONS.md", "profile.json", "jobs.json", "applications.json")


def ai_folder() -> Path:
    """The folder with the files for an AI."""
    return config_dir() / "ai"


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def load() -> Profile | None:
    """The profile of the user; None without one, or if it was damaged by hand."""
    try:
        return Profile.from_text(profile_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def save(profile: Profile) -> None:
    """Keep a profile."""
    profile.updated = profile.updated or dt.date.today().isoformat()
    _write(profile_path(), profile.as_data())


def instructions(name: str) -> str:
    """The instructions for an AI, ``"cv_to_profile"`` or ``"match_jobs"``."""
    return (AI_DIR / f"{name}.md").read_text(encoding="utf-8")


def export(profile: Profile, found: Iterable[Match], apps: Iterable[Application],
           language: str, read: int, folder: Path | None = None) -> Path:
    """Write the files that the user can give to an AI.

    Parameters
    ----------
    profile : Profile
        The profile.
    found : iterable of Match
        The posts to judge, the most promising first.
    apps : iterable of Application
        The applications. Only the post, the day and the result are written, no contact.
    language : str
        Language of the user, for the answer.
    read : int
        Number of posts that were read altogether.
    folder : pathlib.Path, optional
        Where to write; :func:`ai_folder` by default.

    Returns
    -------
    pathlib.Path
        The folder.
    """
    folder = folder or ai_folder()
    today = dt.date.today().isoformat()
    jobs = []
    for hit in found:
        version, fit = hit.version, profile.fit(hit.post)
        jobs.append({
            "key": hit.post.key, "title": version.title, "company": version.company,
            "location": version.location, "cantons": hit.post.cantons,
            "workload": [hit.post.low, hit.post.high] if hit.post.high else None,
            "closes": hit.post.closes or None, "url": version.url,
            "words_found": [*hit.in_title, *hit.in_text], "basic_score": fit.score,
            "text_complete": hit.post.complete and bool(version.text or version.description),
            "text": (version.description or version.text)[:6000]})
    _write(folder / "profile.json", profile.as_data())
    _write(folder / "jobs.json", {
        "format": "jobmarmot-jobs", "version": 1, "date": today, "answer_language": language,
        "posts_read": read, "jobs": jobs})
    _write(folder / "applications.json", {
        "format": "jobmarmot-applications", "version": 1, "date": today, "applications": [
            {"date": a.date.isoformat() if a.date else None, "title": a.title,
             "company": a.company, "result": a.result} for a in apps]})
    (folder / "INSTRUCTIONS.md").write_text(instructions("match_jobs"), encoding="utf-8")
    return folder


def _notes_path() -> Path:
    return config_dir() / "ai_notes.json"


def read_notes(text: str) -> dict[str, Note]:
    """The answer of an AI, by the key of the post.

    Raises
    ------
    ValueError
        If it cannot be used; the message is for the user.
    """
    entries = _json_in(text, NOTES_FORMAT).get("matches")
    notes = {}
    for entry in entries if isinstance(entries, list) else []:
        if isinstance(entry, dict) and isinstance(entry.get("key"), str) \
                and (score := _number(entry.get("score"), 0, 100, -1)) >= 0:
            notes[entry["key"]] = Note(
                score, _texts(entry.get("reasons")), _texts(entry.get("gaps")),
                " ".join(_texts(entry.get("advice"))), dt.date.today().isoformat())
    if not notes:
        raise ValueError(tr("La réponse ne juge aucune annonce."))
    return notes


def load_notes() -> dict[str, Note]:
    """The remarks kept; empty if there are none."""
    try:
        data = json.loads(_notes_path().read_text(encoding="utf-8"))
        return {key: Note(**note) for key, note in data.items()}
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def save_notes(notes: dict[str, Note]) -> None:
    """Keep the remarks."""
    _write(_notes_path(), {key: dataclasses.asdict(note) for key, note in notes.items()})


def new_answer(since: float) -> tuple[str, float] | None:
    """The answer an AI has written into the folder itself, if it is new.

    Parameters
    ----------
    since : float
        Time of the last answer read.

    Returns
    -------
    (str, float) or None
        Its text and its time.
    """
    path = ai_folder() / "matches.json"
    try:
        time = path.stat().st_mtime
        return (path.read_text(encoding="utf-8"), time) if time > since else None
    except (OSError, ValueError):
        return None
