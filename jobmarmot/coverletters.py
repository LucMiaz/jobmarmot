"""
The posts the user has kept, for an AI that adapts a cover letter to each.

:func:`export` writes a folder that the user can give to an AI of their choice, with the
instructions of ``data/ai/cover_letters.md``. The letter itself is added by the user: JobMarmot
neither reads nor copies it, and it calls no AI.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterable
from pathlib import Path

from .config import exchange_dir, new_file
from .dossier import ANSWER, ANSWER_FORMAT
from .models import canonical_uid
from .posts import Match, shown_deadline
from .profiles import Note, Profile, instructions, write_json

#: Most characters of a post. Longer ones repeat the presentation of the employer.
LONGEST = 12_000


def letters_folder(desktop: bool = False) -> Path:
    """The folder with the files for the AI; see :func:`jobmarmot.config.exchange_dir`."""
    return exchange_dir(desktop) / "ai-letters"


def new_answer(since: float) -> tuple[str, float] | None:
    """The texts that an AI has written into the folder itself, if they are new.

    Parameters
    ----------
    since : float
        Time of the last answer read.

    Returns
    -------
    (str, float) or None
        The content of the file and its time.
    """
    return new_file(f"ai-letters/{ANSWER}", since)


def by_deadline(found: Iterable[Match]) -> list[Match]:
    """The posts, the first to close at the top; those without a date come last."""
    return sorted(found, key=lambda m: shown_deadline(m.post) or dt.date.max)


def _entry(number: int, hit: Match, profile: Profile | None, note: Note | None) -> dict:
    """What the AI gets to know about a post."""
    post, version = hit.post, hit.version
    fit = profile.fit(post) if profile else None
    closes = shown_deadline(post)
    text = version.description or version.text
    return {
        "number": number, "id": canonical_uid(version.url) if version.url else post.key, "title": version.title, "company": version.company,
        "location": version.location, "workload": [post.low, post.high] if post.high else None,
        "closes": closes.isoformat() if closes else None, "reference": post.ref,
        "contact": post.contact, "contact_info": post.contact_info, "url": version.url,
        "language": hit.language,
        "other_languages": [code for code in post.versions if code != hit.language],
        "strengths": note.reasons if note else
        [name for kind, names in fit.found.items() if kind != "avoid" for name in names]
        if fit else [],
        "to_check": note.gaps if note else fit.gaps if fit else [],
        "advice": note.advice if note else "",
        "text_complete": post.complete and bool(text) and len(text) <= LONGEST,
        "text": text[:LONGEST]}


def export(found: Iterable[Match], profile: Profile | None, notes: dict[str, Note],
           language: str, desktop: bool = False) -> tuple[Path, list[str]]:
    """Write the files that the user can give to an AI.

    Parameters
    ----------
    found : iterable of Match
        The posts to write for.
    profile : Profile or None
        The profile; without one, its file is left out.
    notes : dict of str to Note
        What an AI has already said, by the key of the post.
    language : str
        Language of the user, in which the AI speaks with them. The letters are in the one of
        the post.
    desktop : bool, default False
        See :func:`letters_folder`.

    Returns
    -------
    (pathlib.Path, list of str)
        The folder, and the names of the files.

    Raises
    ------
    OSError
        If they cannot be written.
    """
    folder = letters_folder(desktop)
    write_json(folder / "kept_posts.json", {
        "format": "jobmarmot-kept-posts", "version": 1, "date": dt.date.today().isoformat(),
        "answer_language": language, "answer_file": ANSWER, "answer_format": ANSWER_FORMAT,
        "posts": [_entry(n, hit, profile, notes.get(hit.post.key))
                  for n, hit in enumerate(by_deadline(found), 1)]})
    (folder / "INSTRUCTIONS.md").write_text(instructions("cover_letters"), encoding="utf-8")
    (folder / "DATABASE.md").write_text(instructions("database"), encoding="utf-8")
    files = ["INSTRUCTIONS.md", "kept_posts.json"]
    if profile:
        write_json(folder / "profile.json", profile.as_data())
        files.append("profile.json")
    else:
        # One that was deleted since must not be given away.
        (folder / "profile.json").unlink(missing_ok=True)
    return folder, files
