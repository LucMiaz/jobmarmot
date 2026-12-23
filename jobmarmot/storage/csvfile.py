"""
CSV back end.

The file has one header line with the names of
:data:`~jobmarmot.models.RECORD_FIELDS`, in UTF-8 with a byte order mark so
that Excel shows accents correctly. The extension writes the same format when
it works without the application, so a file it exported can be opened here.
"""

from __future__ import annotations

import csv
import io
import os
from pathlib import Path

from ..i18n import tr
from ..models import RECORD_FIELDS
from .base import Store, StoreError

#: First characters that make a spreadsheet read a cell as a formula. Job
#: pages are not trusted, so such a text gets a leading apostrophe. "+" and
#: "-" are left alone, because phone numbers start with "+".
_FORMULA_START = ("=", "@")


def _protect(text: str) -> str:
    return "'" + text if text.startswith(_FORMULA_START) else text


def _unprotect(text: str) -> str:
    return text[1:] if text.startswith("'") and text[1:].startswith(_FORMULA_START) else text


def parse_csv(text: str) -> list[dict[str, str]]:
    """Parse the text of a records file.

    Parameters
    ----------
    text : str
        File content, already decoded. The delimiter ("," ";" or tab) is
        read from the header, because Excel in a Swiss locale saves with ";".

    Returns
    -------
    list of dict
        One dict per line, limited to the known fields.
    """
    text = text.lstrip("\ufeff")
    header = text.split("\n", 1)[0]
    delimiter = max(",;\t", key=header.count)
    rows = csv.DictReader(io.StringIO(text, newline=""), delimiter=delimiter)
    return [{k: _unprotect(r.get(k) or "") for k in RECORD_FIELDS} for r in rows]


def format_csv(records: list[dict[str, str]]) -> str:
    """The text of a records file, without byte order mark."""
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, RECORD_FIELDS, extrasaction="ignore", lineterminator="\r\n")
    writer.writeheader()
    writer.writerows({k: _protect(r.get(k, "")) for k in RECORD_FIELDS} for r in records)
    return buf.getvalue()


class CSVStore(Store):
    """Records in one CSV file, rewritten in full at every change.

    Parameters
    ----------
    path : pathlib.Path
        The file. It is created at the first write; its folder is created now.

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

    def _read_all(self) -> list[dict[str, str]]:
        if not self.path.exists():
            return []
        try:
            text = self.path.read_text(encoding="utf-8-sig", errors="replace")
        except OSError as exc:
            raise StoreError(
                tr("Lecture impossible: {path} ({error})").format(path=self.path, error=exc)
            ) from exc
        return [r for r in parse_csv(text) if r["uid"]]

    def _read(self, uid: str) -> dict[str, str] | None:
        return next((r for r in self._read_all() if r["uid"] == uid), None)

    def _save(self, records: list[dict[str, str]]) -> None:
        # Write next to the file, then swap: a crash never leaves half a file.
        tmp = self.path.with_name(self.path.name + ".tmp")
        try:
            tmp.write_text("\ufeff" + format_csv(records), encoding="utf-8", newline="")
            os.replace(tmp, self.path)
        except OSError as exc:
            tmp.unlink(missing_ok=True)
            raise StoreError(tr("Écriture impossible: {path}. Le fichier est peut-être ouvert "
                                "dans Excel. ({error})").format(path=self.path, error=exc)) from exc

    def _write(self, record: dict[str, str], exists: bool) -> None:
        records = self._read_all()
        if exists:
            records = [record if r["uid"] == record["uid"] else r for r in records]
        else:
            records.append(record)
        self._save(records)

    def delete(self, uid: str) -> bool:
        records = self._read_all()
        kept = [r for r in records if r["uid"] != uid]
        if len(kept) == len(records):
            return False
        self._save(kept)
        return True
