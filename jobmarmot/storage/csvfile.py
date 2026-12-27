"""
CSV back end: one file for each table.

The file of the applications is the one the user chooses. The others stand beside it, for
example ``postulations_posts.csv``.

Each file has one header line with the names of the columns, in UTF-8 with a byte order mark so
that Excel shows accents correctly. The extension writes the same format when
it works without the application, so a file it exported can be opened here.
"""

from __future__ import annotations

import csv
import io
import os
from collections.abc import Sequence
from pathlib import Path

from ..i18n import tr
from ..models import RECORD_FIELDS
from .base import Store, StoreError
from .tables import APPLICATIONS, Table

#: First characters that make a spreadsheet read a cell as a formula. Job
#: pages are not trusted, so such a text gets a leading apostrophe. "+" and
#: "-" are left alone, because phone numbers start with "+".
_FORMULA_START = ("=", "@")


#: Longest cell that is read. The default of Python, 128 KB, is less than some job posts.
csv.field_size_limit(10_000_000)


def _protect(text: str) -> str:
    return "'" + text if text.startswith(_FORMULA_START) else text


def _unprotect(text: str) -> str:
    return text[1:] if text.startswith("'") and text[1:].startswith(_FORMULA_START) else text


def parse_csv(text: str, fields: Sequence[str] = RECORD_FIELDS) -> list[dict[str, str]]:
    """Parse the text of a file.

    Parameters
    ----------
    text : str
        File content, already decoded. The delimiter ("," ";" or tab) is
        read from the header, because Excel in a Swiss locale saves with ";".
    fields : sequence of str
        The columns; those of the applications by default.

    Returns
    -------
    list of dict
        One dict per line, limited to the known fields.
    """
    text = text.lstrip("\ufeff")
    header = text.split("\n", 1)[0]
    delimiter = max(",;\t", key=header.count)
    rows = csv.DictReader(io.StringIO(text, newline=""), delimiter=delimiter)
    return [{k: _unprotect(r.get(k) or "") for k in fields} for r in rows]


def format_csv(records: list[dict[str, str]], fields: Sequence[str] = RECORD_FIELDS) -> str:
    """The text of a file, without byte order mark."""
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fields, extrasaction="ignore", lineterminator="\r\n")
    writer.writeheader()
    writer.writerows({k: _protect(r.get(k, "")) for k in fields} for r in records)
    return buf.getvalue()


class CSVStore(Store):
    """One CSV file for each table, rewritten in full at every change.

    Parameters
    ----------
    path : pathlib.Path
        The file of the applications. The files are created at the first write; the folder is
        created now.

    Examples
    --------
    >>> CSVStore(Path("postulations.csv")).list()  # doctest: +SKIP
    []
    """

    def __init__(self, path: Path):
        self.path = Path(path)
        self.label = f"CSV — {self.path}"
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise StoreError(
                tr("Dossier inaccessible: {parent} ({error})").format(
                    parent=self.path.parent, error=exc
                )
            ) from exc

    def file(self, table: Table) -> Path:
        """The file of a table."""
        if table is APPLICATIONS:
            return self.path
        return self.path.with_name(f"{self.path.stem}_{table.name}{self.path.suffix or '.csv'}")

    def rows(self, table: Table, uid: str | None = None) -> list[dict[str, str]]:
        path = self.file(table)
        if not path.exists():
            return []
        try:
            text = path.read_text(encoding="utf-8-sig", errors="replace")
        except OSError as exc:
            raise StoreError(
                tr("Lecture impossible: {path} ({error})").format(path=path, error=exc)
            ) from exc
        return [r for r in parse_csv(text, table.fields)
                if r["uid"] and (uid is None or r["uid"] == uid)]

    def _save(self, table: Table, rows: list[dict[str, str]]) -> None:
        # Write next to the file, then swap: a crash never leaves half a file.
        path = self.file(table)
        tmp = path.with_name(path.name + ".tmp")
        try:
            tmp.write_text("\ufeff" + format_csv(rows, table.fields), encoding="utf-8", newline="")
            os.replace(tmp, path)
        except OSError as exc:
            tmp.unlink(missing_ok=True)
            raise StoreError(tr("Écriture impossible: {path}. Le fichier est peut-être ouvert "
                                "dans Excel. ({error})").format(path=path, error=exc)) from exc

    def _put(self, table: Table, rows: list[dict[str, str]], alone: bool = False) -> None:
        # A dict keeps the place of a row that is replaced.
        merged = {} if alone else {r["uid"]: r for r in self.rows(table)}
        merged.update({r["uid"]: r for r in rows})
        self._save(table, list(merged.values()))

    def _remove(self, table: Table, uids: list[str]) -> int:
        rows, gone = self.rows(table), set(uids)
        kept = [r for r in rows if r["uid"] not in gone]
        if len(kept) < len(rows):
            self._save(table, kept)
        return len(rows) - len(kept)
