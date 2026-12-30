"""Common interface of the storage back ends."""

from __future__ import annotations

import datetime as dt
from abc import ABC, abstractmethod
from collections.abc import Iterable

from .. import addresses
from ..models import RECORD_FIELDS, clean_record
from .tables import APPLICATIONS, DECISIONS, JOBROOM, PROFILE, TABLES, Table


class StoreError(Exception):
    """A store cannot be opened, read or written; the message is for the user."""


def now_iso() -> str:
    """The current UTC time, e.g. ``"2026-12-22T09:30:00Z"``."""
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _replaces(table: Table, new: dict[str, str], old: dict[str, str], win: bool) -> bool:
    """Whether *new* takes the place of *old*, see :meth:`Store.add`."""
    if table is APPLICATIONS:
        return new["updated_at"] > old["updated_at"]
    if table is DECISIONS:
        return bool(new["decision"]) and (win or not old["decision"])
    return win


class Store(ABC):
    """The data of the user, in the tables of :mod:`jobmarmot.storage.tables`.

    Sub-classes implement :meth:`rows`, :meth:`_put` and :meth:`_remove` for any table. The
    applications also have methods of their own, which speak of records: one per job post,
    identified by ``uid``. Records going in are validated with
    :func:`~jobmarmot.models.clean_record`; records coming out always hold
    every key of :data:`~jobmarmot.models.RECORD_FIELDS`, as strings.
    """

    #: Where the data is, for messages ("SQLite — C:\\...").
    label: str = ""

    def __enter__(self) -> Store:
        return self

    def __exit__(self, *_exc) -> None:
        self.close()

    def close(self) -> None:
        """Release files and connections. The default has nothing to release."""

    # ------------------------------------------------------------ any table
    @abstractmethod
    def rows(self, table: Table, uid: str | None = None) -> list[dict[str, str]]:
        """The rows of a table, in any order; only the one named *uid* if it is given."""

    @abstractmethod
    def _put(self, table: Table, rows: list[dict[str, str]], alone: bool = False) -> None:
        """Insert rows, or replace those with the same ``uid``, all or none of them.

        With *alone*, all other rows are deleted in the same step.
        """

    @abstractmethod
    def _remove(self, table: Table, uids: list[str]) -> int:
        """Delete rows, and return how many there were."""

    def put(self, table: Table, rows: Iterable[dict]) -> None:
        """Insert rows, or replace those with the same ``uid``, all or none of them.

        Parameters
        ----------
        table : Table
            One of :data:`~jobmarmot.storage.tables.TABLES`.
        rows : iterable of dict
            Full rows; what is missing becomes empty.

        Raises
        ------
        StoreError
            If the store cannot be written.
        """
        cleaned = {row["uid"]: row for row in map(table.clean, rows)}
        if cleaned:
            self._put(table, list(cleaned.values()))

    def replace(self, table: Table, rows: Iterable[dict]) -> None:
        """Make these the only rows of a table, in one step."""
        self._put(table, [table.clean(row) for row in rows], alone=True)

    def add(self, table: Table, rows: Iterable[dict], win: bool = False) -> int:
        """Insert the rows that are missing, and return the number written.

        An application is also replaced by one changed later, and a post that was only seen
        receives a decision; never the reverse.

        Parameters
        ----------
        table : Table
            One of :data:`~jobmarmot.storage.tables.TABLES`.
        rows : iterable of dict
            The rows.
        win : bool, default False
            Whether they also replace the other rows with the same ``uid``.
        """
        rows = [table.clean(row) for row in rows]
        here = {row["uid"]: row for row in self.rows(table)}
        if here and rows and table in (PROFILE, JOBROOM):
            # Their rows belong together: half of two profiles would be none.
            if not win or {r["uid"]: r for r in rows} == here:
                return 0
            self.replace(table, rows)
            return len(rows)
        rows = [row for row in rows if (old := here.get(row["uid"])) is None
                or row != old and _replaces(table, row, old, win)]
        self.put(table, rows)
        return len(rows)

    def remove(self, table: Table, uids: Iterable[str]) -> int:
        """Delete rows by their ``uid``, and return how many there were."""
        uids = list(uids)
        return self._remove(table, uids) if uids else 0

    def copy_from(self, other: Store) -> dict[str, int]:
        """Bring over everything another store holds. The other one is only read.

        Its rows win over those here, as :meth:`add` explains. Rows that are only here stay.

        Parameters
        ----------
        other : Store
            Where to copy from.

        Returns
        -------
        dict of str to int
            Number of rows copied, by the name of the table.
        """
        return {table.name: self.add(table, other.rows(table), win=True) for table in TABLES}

    # ---------------------------------------------------------- applications
    def delete(self, uid: str) -> bool:
        """Remove a record. Returns False when it did not exist."""
        return self.remove(APPLICATIONS, [uid]) > 0

    def get(self, uid: str) -> dict[str, str] | None:
        """The full record *uid*, or None when there is none."""
        rows = self.rows(APPLICATIONS, uid)
        return self._complete(rows[0]) if rows else None

    def list(self) -> list[dict[str, str]]:
        """Every record, the most recently modified first."""
        records = [self._complete(r) for r in self.rows(APPLICATIONS)]
        return sorted(records, key=lambda r: r["updated_at"], reverse=True)

    def upsert(self, raw: dict) -> dict[str, str]:
        """Add a record, or update the fields *raw* holds.

        Parameters
        ----------
        raw : dict
            Keys from :data:`~jobmarmot.models.RECORD_FIELDS`. A field left
            out keeps its stored value; an empty string clears it.

        Returns
        -------
        dict of str to str
            The record as stored.

        Raises
        ------
        ValueError
            If the record is not valid.
        StoreError
            If the store cannot be written.
        """
        new = clean_record(raw)
        old = self.get(new["uid"])
        new = addresses.settle(old or {}, new)
        stamp = now_iso()
        record = self._complete({**(old or {}), **new})
        record["created_at"] = (old or {}).get("created_at") or new.get("created_at") or stamp
        record["updated_at"] = stamp
        record["status"] = record["status"] or "saved"
        record["date_saved"] = record["date_saved"] or stamp[:10]
        self._put(APPLICATIONS, [record])
        return record

    @staticmethod
    def _complete(rec: dict) -> dict[str, str]:
        """*rec* with every field present and None turned into "".

        A record of before version 1.16 also gets the fields of its address.
        """
        return addresses.completed(
            {k: "" if rec.get(k) is None else str(rec[k]) for k in RECORD_FIELDS})

    def convert(self) -> int:
        """Write the fields of the address in the records of before version 1.16.

        They are made at every reading anyway; this lets a query on the database see them. The
        time of the last change stays, since the user changed nothing.

        Returns
        -------
        int
            Number of records written.
        """
        old = [row for r in self.rows(APPLICATIONS)
               if (row := self._complete(r)) != {k: r.get(k) or "" for k in RECORD_FIELDS}]
        self.put(APPLICATIONS, old)
        return len(old)
