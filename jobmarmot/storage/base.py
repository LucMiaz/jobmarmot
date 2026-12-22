"""Common interface of the storage back ends."""

from __future__ import annotations

import datetime as dt
from abc import ABC, abstractmethod

from ..models import RECORD_FIELDS, clean_record


class StoreError(Exception):
    """A store cannot be opened, read or written; the message is for the user."""


def now_iso() -> str:
    """The current UTC time, e.g. ``"2026-12-22T09:30:00Z"``."""
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Store(ABC):
    """A collection of records, one per job post, identified by ``uid``.

    Sub-classes implement :meth:`_read_all`, :meth:`_read` and :meth:`_write`.
    Records going in are validated with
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

    @abstractmethod
    def _read_all(self) -> list[dict[str, str]]:
        """Every record, in any order."""

    @abstractmethod
    def _read(self, uid: str) -> dict[str, str] | None:
        """The record *uid*, or None."""

    @abstractmethod
    def _write(self, record: dict[str, str], exists: bool) -> None:
        """Insert or replace one full record."""

    @abstractmethod
    def delete(self, uid: str) -> bool:
        """Remove a record. Returns False when it did not exist."""

    def get(self, uid: str) -> dict[str, str] | None:
        """The full record *uid*, or None when there is none."""
        rec = self._read(uid)
        return self._complete(rec) if rec else None

    def list(self) -> list[dict[str, str]]:
        """Every record, the most recently modified first."""
        records = [self._complete(r) for r in self._read_all()]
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
        stamp = now_iso()
        record = self._complete({**(old or {}), **new})
        record["created_at"] = (old or {}).get("created_at") or new.get("created_at") or stamp
        record["updated_at"] = stamp
        record["status"] = record["status"] or "saved"
        record["date_saved"] = record["date_saved"] or stamp[:10]
        self._write(record, exists=old is not None)
        return record

    @staticmethod
    def _complete(rec: dict) -> dict[str, str]:
        """*rec* with every field present and None turned into ""."""
        return {k: "" if rec.get(k) is None else str(rec[k]) for k in RECORD_FIELDS}
