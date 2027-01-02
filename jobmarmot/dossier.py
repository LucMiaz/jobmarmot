"""
The texts sent with an application: cover letter, e-mail, answers to a form.

Files get moved, changed for the next post or deleted. Here the application keeps a copy of their
text, in the same storage as the applications. Only the main text is kept: :func:`main_text`
leaves out the addresses, the date and the signature.

A text comes from a file (Word, PDF, LaTeX or plain text), from an AI that leaves ``texts.json``
in the folder :func:`jobmarmot.coverletters.letters_folder`, or from the user.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import re
import uuid
from collections.abc import Iterable
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path

from . import latex
from .i18n import mark, tr
from .letters import _ATTENTION, _POSTCODE, _REFERENCE, _SUBJECT, docx_paragraphs, parse_long_date, pdf_paragraphs
from .models import Application, canonical_uid
from .posts import Post
from .profiles import _json_in

#: Types of texts, with their name.
KINDS: dict[str, str] = {"letter": mark("Lettre de motivation"), "email": mark("E-mail"),
                         "answers": mark("Réponses au formulaire"), "cv": mark("CV"),
                         "other": mark("Autre texte")}

#: Files that can be read. The first ones are preferred to a PDF made from them.
SUFFIXES = (".docx", ".tex", ".pdf", ".txt", ".md")

#: Longest text, in characters. A letter has about 3000.
LONGEST = 100_000

#: Name of the answer of an AI, and its format.
ANSWER, ANSWER_FORMAT = "texts.json", "jobmarmot-texts"


@dataclass(frozen=True)
class StoredText:
    """One text of an application.

    Parameters
    ----------
    uid : str
        Its identity in the storage.
    application_uid : str
        The application or the post, see :func:`references`.
    kind : str
        One of :data:`KINDS`.
    text : str
        The text. It is empty if the user has deleted the text of a file, which is then not read
        again.
    source : str
        Name of the file, or "".
    origin : str
        ``"file"``, ``"ai"``, or ``"user"`` for what the user has written or corrected, which
        nothing else replaces.
    saved : str
        Day of the last change, as an ISO date.
    """

    uid: str
    application_uid: str
    kind: str
    text: str
    source: str = ""
    origin: str = "user"
    saved: str = ""


def new_document(application_uid: str, kind: str, text: str, source: str = "",
                 origin: str = "user") -> StoredText:
    """A text saved today.

    The same file of the same application always has the same ``uid``, so that two computers
    with one database do not store it twice.
    """
    uid = hashlib.sha256(f"{application_uid}|{source}".encode()).hexdigest()[:32] if source \
        else uuid.uuid4().hex
    return StoredText(uid, application_uid, kind if kind in KINDS else "other",
                    text.strip()[:LONGEST], source, origin, dt.date.today().isoformat())


# ── To which application a text belongs ───────────────────────────────

@lru_cache(20_000)
def _address(url: str) -> str:
    """The identity of an address. Thousands of posts are compared at each click."""
    return canonical_uid(url)


def references(item: Application | Post) -> set[str]:
    """Every name under which a text of an application or of a post may be stored.

    An application gets another identity when it is synchronised, and a post has one on its site
    and another one in the browser.

    Examples
    --------
    >>> sorted(references(Application(company="A", title="B", url="https://a.example/1")))
    ['a|b|', 'url:a.example/1']
    """
    if isinstance(item, Post):
        return {item.key} | {_address(v.url) for v in item.versions.values() if v.url}
    links = {_address(link) for link in (item.url, item.post_url) if link}
    return {item.key(), replace(item, uid="", url="").key()} | links


class Dossier:
    """The texts of all applications.

    Parameters
    ----------
    documents : iterable of StoredText
        Those of the storage.
    """

    def __init__(self, documents: Iterable[StoredText] = ()):
        self.documents = {d.uid: d for d in documents}

    def of(self, names: set[str], deleted: bool = False) -> list[StoredText]:
        """The texts stored under one of these names, letters first.

        Parameters
        ----------
        names : set of str
            From :func:`references`.
        deleted : bool, default False
            Also those that the user has deleted.
        """
        order = list(KINDS)
        return sorted((d for d in self.documents.values()
                       if d.application_uid in names and (d.text or deleted)),
                      key=lambda d: (order.index(d.kind), d.saved, d.source))

    def put(self, document: StoredText, names: set[str]) -> bool:
        """Store a text, unless the user has corrected or deleted this one.

        A letter read from a file also takes the place of the one that an AI has given, as the
        file is what was sent.

        Returns
        -------
        bool
            Whether something has changed.
        """
        present = self.of(names, deleted=True)
        same = [d for d in present if d.uid == document.uid
                or document.source and d.source == document.source]
        if document.origin != "user":
            if any(d.origin == "user" or d.text == document.text and d.origin == document.origin
                   for d in same):
                return False
            if document.origin == "file":
                same += [d for d in present if d.origin == "ai" and d.kind == document.kind]
            elif document.kind == "letter" and any(
                    d.kind == "letter" and d.origin == "file" for d in present):
                return False
            elif document.kind == "letter":
                same += [d for d in present if d.origin == "ai" and d.kind == document.kind]
        for old in same:
            self.documents.pop(old.uid, None)
        self.documents[document.uid] = document
        return True

    def remove(self, document: StoredText) -> None:
        """Delete a text. The name of its file is kept, so that it is not read again."""
        if document.source:
            self.documents[document.uid] = replace(document, text="", origin="user")
        else:
            self.documents.pop(document.uid, None)

    def move(self, names: set[str], to: str) -> bool:
        """Give the texts stored under these names to another one. Returns whether there were any."""
        found = [d for d in self.of(names, deleted=True) if d.application_uid != to]
        for d in found:
            self.documents[d.uid] = replace(d, application_uid=to)
        return bool(found)


# ── The main text of a letter ─────────────────────────────────────────

#: How a letter begins. French ones need the comma, as an address may start with "Madame".
_SALUTATION = re.compile(
    r"^(?:(?:(?:très )?ch[eè]re?s? )?(?:madame|monsieur|mesdames|messieurs|mademoiselle|"
    r"bonjour|spettabile|gentil[ei]|egregi[oa]?|buongiorno|hello|guten tag|grüezi|"
    r"liebe[rs]?\b).{0,80}[,!:]"
    r"|sehr geehrte.{0,100}|liebe[rs]? (?:frau|herr) .{0,60}|guten tag.{0,60}|dear .{0,80}|to whom it may concern.?)$", re.I)

#: How it ends: a short line, or the end of a French sentence.
_CLOSING = re.compile(
    r"^(?:avec mes |mes |nos )?(?:meilleures|cordiales|sincères)? ?salutations\b.{0,40}$"
    r"|^(?:bien )?cordialement\b.{0,20}$|^bien à vous\b.{0,10}$"
    r"|^(?:mit )?(?:freundliche[nr]?|beste[nr]?|herzliche[nr]?|liebe[nr]?) gr(?:ü|ue)(?:ss|ß)en?\b.{0,40}$"
    r"|^(?:yours |kind |best |warm )?(?:sincerely|faithfully|regards|wishes)\b.{0,20}$"
    r"|^(?:cordiali|distinti|i miei (?:più )?cordiali|con i migliori) saluti\b.{0,20}$", re.I)
_CLOSING_SENTENCE = re.compile(
    r"(?:agréer|recevoir|croire|accepter|adresse|présente)\b.{0,160}\b(?:salutations|sentiments|considération)\b"
    r"[^.]{0,60}\.?$", re.I | re.S)

#: Most lines after the closing: signature, enclosures, footer. More is a text that goes on.
_TAIL = 12


def _unwrap(lines: list[str]) -> list[str]:
    """Paragraphs of a PDF, whose text comes in the lines of the page."""
    lines = [" ".join(line.split()) for line in lines]
    lines = [l for l in lines if not re.fullmatch(r"(?:page |seite |pagina )?\d+(?: ?(?:/|von|sur|of|di) ?\d+)?", l, re.I)]
    filled = [l for l in lines if l]
    width = max(map(len, filled), default=0)
    # Some programs put an empty line after each one, which then means nothing.
    empty_counts = len(lines) - len(filled) < 0.4 * len(lines)
    out: list[str] = []
    new = True
    for line in lines:
        if not line:
            new = new or empty_counts
            continue
        alone = bool(_SALUTATION.match(line) or _CLOSING.match(line) or _SUBJECT.match(line))
        if new or alone or re.match(r"[-–•▪●‣*] ?\S", line):
            out.append(line)
        elif out[-1].endswith("-") and line[0].islower():
            out[-1] = out[-1][:-1] + line
        else:
            out[-1] += " " + line
        new = alone or len(line) < 0.85 * width and line.endswith((".", "!", "?", ":", ";"))
    return out


def main_text(paragraphs: list[str]) -> str:
    """The text of a letter without addresses, date, subject and signature.

    It goes from the salutation to the closing. Without a salutation, it starts after the subject
    or after the last line of an address. If nothing of it is found, all is kept.

    Examples
    --------
    >>> main_text(["Lina Muster", "3003 Berne", "Concerne: Poste", "Madame,", "Bonjour à vous.",
    ...            "Meilleures salutations", "Lina Muster"])
    'Madame,\\n\\nBonjour à vous.\\n\\nMeilleures salutations'
    """
    parts = [" ".join(l.split()) for p in paragraphs for l in p.split("\n")]
    parts = [p for p in parts if p]
    top = range(min(len(parts), 45))
    start = next((i for i in top if _SALUTATION.match(parts[i])), None)
    if start is None:
        # Only short lines can be a header; a long one belongs to the text.
        header = []
        for i in top[:25]:
            if len(parts[i]) > 160:
                break
            if _SUBJECT.match(parts[i]) or _REFERENCE.match(parts[i]) or _ATTENTION.search(parts[i]) \
                    or _POSTCODE.match(parts[i]) or len(parts[i]) < 50 and parse_long_date(parts[i]):
                header.append(i)
        start = header[-1] + 1 if header else 0
        # A date or a postcode at the very end is the one of the signature.
        if start >= len(parts) or sum(map(len, parts[start:])) < sum(map(len, parts[:start])):
            start = 0
    end = len(parts)
    for i in range(len(parts) - 1, start, -1):
        if _CLOSING.match(parts[i]) or _CLOSING_SENTENCE.search(parts[i]):
            tail = parts[i + 1:]
            if len(tail) <= _TAIL and not any(len(p) > 200 for p in tail):
                end = i + 1
            break
    return "\n\n".join(parts[start:end])


def split_salutation(text: str) -> tuple[str, str]:
    """Separate the salutation from the rest of a letter.

    Parameters
    ----------
    text : str
        A text of :func:`main_text`.

    Returns
    -------
    salutation, body : str
        The salutation is "" if the text does not begin with one.

    Examples
    --------
    >>> split_salutation("Madame,\\n\\nBonjour à vous.")
    ('Madame,', 'Bonjour à vous.')
    """
    first, _, rest = text.strip().partition("\n")
    return (first.strip(), rest.strip()) if _SALUTATION.match(first.strip()) else ("", text.strip())


def _plain_paragraphs(path: Path) -> list[str]:
    data = path.read_bytes()
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1252", "replace")
    return text.splitlines()


def read_file(path: Path, kind: str = "letter") -> str:
    """The text of a file.

    Parameters
    ----------
    path : pathlib.Path
        A file with one of :data:`SUFFIXES`.
    kind : str, default "letter"
        One of :data:`KINDS`. Only a letter and an e-mail have a beginning and an end to cut.

    Raises
    ------
    ValueError
        If nothing can be read; the message is for the user.
    """
    suffix = path.suffix.lower()
    if suffix not in SUFFIXES:
        raise ValueError(tr("{name}: JobMarmot lit les fichiers Word (.docx), PDF, LaTeX (.tex) et "
                            "texte.").format(name=path.name))
    try:
        if suffix == ".docx":
            paragraphs = docx_paragraphs(path)
        elif suffix == ".pdf":
            paragraphs = _unwrap(pdf_paragraphs(path))
        elif suffix == ".tex":
            paragraphs = latex.to_text(latex.read_source(path)).split("\n")
        else:
            paragraphs = _plain_paragraphs(path)
    except Exception as exc:  # noqa: BLE001 - damaged, locked or protected: the user is told
        raise ValueError(tr("{name}: lecture impossible. {error}").format(
            name=path.name, error=exc)) from exc
    text = main_text(paragraphs) if kind in ("letter", "email") else "\n\n".join(
        p.strip() for p in paragraphs if p.strip())
    if not text:
        raise ValueError(tr("{name}: aucun texte trouvé. Un PDF scanné ne contient que des "
                            "images.").format(name=path.name))
    return text


def best_file(path: Path) -> Path:
    """The Word or LaTeX file from which a PDF was made, if it lies beside it."""
    if path.suffix.lower() == ".pdf":
        for suffix in (".docx", ".tex"):
            if (source := path.with_suffix(suffix)).is_file():
                return source
    return path


def read_letters(apps: Iterable[Application], folder: Path, dossier: Dossier
                 ) -> list[tuple[StoredText, set[str]]]:
    """The letters named in the workbook whose text is not stored yet, or has changed since.

    Nothing is changed in *dossier*, so that a thread can do this work.

    Parameters
    ----------
    apps : iterable of Application
        The applications; the file is :attr:`~jobmarmot.models.Application.letter`.
    folder : pathlib.Path
        The folder with the letters.
    dossier : Dossier
        What is stored.

    Returns
    -------
    list of (StoredText, set of str)
        What :meth:`Dossier.put` needs.
    """
    found = []
    for a in apps:
        name = Path(a.letter.strip()).name
        if not name or not (path := folder / name).is_file():
            continue
        path, names = best_file(path), references(a)
        day = dt.date.fromtimestamp(path.stat().st_mtime).isoformat()
        known = [d for d in dossier.of(names, deleted=True) if d.source == path.name]
        if any(d.origin == "user" or d.origin == "file" and d.saved > day for d in known):
            continue
        try:
            text = read_file(path)
        except ValueError:
            continue  # the letter stays where it is; the user can add another file
        if not any(d.text == text and d.origin == "file" for d in known):
            found.append((new_document(a.key(), "letter", text, path.name, "file"), names))
    return found


# ── The answer of an AI ───────────────────────────────────────────────

def read_answer(text: str) -> list[StoredText]:
    """The texts that an AI has written for several posts.

    Parameters
    ----------
    text : str
        The content of ``texts.json``, perhaps with other words around it.

    Returns
    -------
    list of StoredText
        ``application_uid`` is the ``id`` of the post in ``kept_posts.json``. The caller checks
        that it is known.

    Raises
    ------
    ValueError
        If it holds no such text; the message is for the user.
    """
    entries = _json_in(text, ANSWER_FORMAT).get("texts")
    found = []
    for entry in entries if isinstance(entries, list) else []:
        if not isinstance(entry, dict):
            continue
        name, body = entry.get("id"), entry.get("text")
        if not isinstance(name, str) or not isinstance(body, str) or not name or not body.strip():
            continue
        kind, file = entry.get("kind"), entry.get("file")
        paragraphs = body.replace("\r\n", "\n").split("\n")
        kind = kind if kind in KINDS else "letter"
        found.append(new_document(
            name, kind, main_text(paragraphs) if kind in ("letter", "email") else body,
            Path(file.replace("\\", "/")).name[:150] if isinstance(file, str) else "", "ai"))
    if not found:
        raise ValueError(tr("Ce fichier ne contient aucun texte de candidature."))
    return found
