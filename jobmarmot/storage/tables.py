"""
The tables of a store, the same in every back end.

Each table has a column ``uid`` that identifies the row. All values are given and received
as texts, "" for none, so that a CSV file and a database hold the same. A database gets real
``DATE`` and ``INTEGER`` columns, for whoever wants to query it.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

from ..addresses import PARTS
from ..models import DATE_FIELDS, RECORD_FIELDS


@dataclass(frozen=True)
class Table:
    """A table.

    Parameters
    ----------
    name : str
        Its name; the CSV file of the table ends with it.
    fields : tuple of str
        Its columns. The first one is ``uid``.
    dates, numbers, longs : frozenset of str
        Those that hold ISO dates, integers, and long texts. The others are ordinary texts.
    """

    name: str
    fields: tuple[str, ...]
    dates: frozenset[str] = frozenset()
    numbers: frozenset[str] = frozenset()
    longs: frozenset[str] = frozenset()

    def clean(self, row: dict) -> dict[str, str]:
        """A row as every back end gives it back.

        Parameters
        ----------
        row : dict
            Values by column; what is missing or None becomes "".

        Examples
        --------
        >>> t = Table("x", ("uid", "day", "n"), frozenset({"day"}), frozenset({"n"}))
        >>> t.clean({"uid": "a", "day": "soon", "n": 3})
        {'uid': 'a', 'day': '', 'n': '3'}
        """
        out = {}
        for field in self.fields:
            value = row.get(field)
            # PostgreSQL refuses NUL, and a CSV file does not keep the kind of line break.
            text = "" if value is None else str(value).replace("\x00", "").replace(
                "\r\n", "\n").replace("\r", "\n")
            if field in self.dates:
                text = _date(text)
            elif field in self.numbers:
                text = text if text.lstrip("-").isdecimal() else ""
            out[field] = text
        return out


def _date(text: str) -> str:
    """An ISO date, or "" for anything else that a site has written there."""
    try:
        return dt.date.fromisoformat(text[:10]).isoformat()
    except ValueError:
        return ""


#: The applications, and the posts saved in the browser.
APPLICATIONS = Table("applications", tuple(RECORD_FIELDS), frozenset(DATE_FIELDS),
                     longs=frozenset({"description", "notes"}))

#: The posts read from the sites, and those the user has kept. ``listed`` is 0 once a site has
#: removed a post that was kept.
POSTS = Table("posts", (
    "uid", "post_key", "source", "cantons", "abroad", "country", "low", "high", "published",
    "closes", "ref", "contact", "contact_info", "complete", "listed"),
    frozenset({"published", "closes"}),
    frozenset({"abroad", "low", "high", "complete", "listed"}))

#: Their texts, one row for each language. ``post_uid`` is the ``uid`` of the post.
POST_TEXTS = Table("post_texts", (
    "uid", "post_uid", "language", "title", "company", "location", "url", "text", "description"),
    longs=frozenset({"text", "description"}))

#: What the user has decided about a post, and when it was first shown.
DECISIONS = Table("post_decisions", ("uid", "post_key", "decision", "decided", "seen"),
                  frozenset({"decided", "seen"}))

#: The opinion of an AI on a post; ``reasons`` and ``gaps`` hold one per line.
NOTES = Table("ai_notes", ("uid", "post_key", "score", "reasons", "gaps", "advice", "judged"),
              frozenset({"judged"}), frozenset({"score"}), frozenset({"reasons", "gaps", "advice"}))

#: The texts sent with the applications. ``application_uid`` is the ``uid`` of the application, or
#: the one it will have while it is being prepared. See :class:`jobmarmot.dossier.Document`.
DOCUMENTS = Table("documents", ("uid", "application_uid", "kind", "text", "source", "origin",
                                "saved"), frozenset({"saved"}), longs=frozenset({"text"}))

#: The profile, one row for each occupation, skill, language and so on.
PROFILE = Table("profile", ("uid", "kind", "position", "name", "weight", "content"),
                numbers=frozenset({"position", "weight"}), longs=frozenset({"content"}))

#: The month prepared for the Job-Room.
JOBROOM = Table("jobroom", (
    "uid", "month", "application_uid", "date_applied", "title", "company", "location",
    *PARTS, "contact", "contact_info", "activity", "rate", "mode", "assigned", "result", "reason",
    "url", "post_url"),
    frozenset({"date_applied"}))

#: Settings that belong to the data and not to the computer; ``content`` is JSON.
SETTINGS = Table("settings", ("uid", "content"), longs=frozenset({"content"}))

#: All of them.
TABLES: tuple[Table, ...] = (
    APPLICATIONS, POSTS, POST_TEXTS, DECISIONS, NOTES, DOCUMENTS, PROFILE, JOBROOM,
    SETTINGS)
