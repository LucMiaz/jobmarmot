"""
SQL back ends: SQLite, MariaDB/MySQL and PostgreSQL.

All three use one table, :data:`TABLE`, with one column per field of
:data:`~jobmarmot.models.RECORD_FIELDS`. Dates are real ``DATE`` columns, so
the table can be queried directly. The drivers are pure Python (``PyMySQL``,
``pg8000``), which keeps the packaged application free of compiled client
libraries, including on Windows ARM64.
"""

from __future__ import annotations

import sqlite3
import ssl
from pathlib import Path

from ..models import DATE_FIELDS, RECORD_FIELDS
from .base import Store, StoreError

#: Name of the table, in every database.
TABLE = "orp_applications"

#: Seconds before giving up on a server that does not answer. Firefox shows
#: the extension's window while it waits, so this stays short.
CONNECT_TIMEOUT = 8


class SQLStore(Store):
    """Shared implementation over a DB-API connection.

    Sub-classes open ``self._db`` and set the class attributes below.
    """

    #: Placeholder of the driver's parameter style.
    mark = "?"
    #: Column type of ordinary texts, and of the long description and notes.
    text_type = "TEXT"
    long_type = "TEXT"
    uid_type = "VARCHAR(191) NOT NULL PRIMARY KEY"
    #: Clause after the column list of CREATE TABLE.
    table_options = ""
    #: Driver exceptions turned into :class:`StoreError`.
    errors: tuple[type[Exception], ...] = (Exception,)

    _db = None

    def _run(self, sql: str, args: tuple = ()):
        """Execute one statement and return its cursor."""
        try:
            cur = self._db.cursor()
            cur.execute(sql, args)
            return cur
        except self.errors as exc:
            raise StoreError(f"{self.label}: {exc}") from exc

    def _commit(self) -> None:
        try:
            self._db.commit()
        except self.errors as exc:
            raise StoreError(f"{self.label}: {exc}") from exc

    def _column_type(self, field: str) -> str:
        if field == "uid":
            return self.uid_type
        if field in DATE_FIELDS:
            return "DATE"
        return self.long_type if field in ("description", "notes") else self.text_type

    def _prepare(self) -> None:
        """Create the table, or add the columns a newer version introduced."""
        probe = f"SELECT * FROM {TABLE} WHERE 1 = 0"
        try:
            cur = self._run(probe)
        except StoreError:
            # No table yet. It is not created blindly first, because
            # PostgreSQL checks the CREATE right even with IF NOT EXISTS, and
            # an account limited to reading and writing the table must work.
            self._db.rollback()
            columns = ", ".join(f"{f} {self._column_type(f)}" for f in RECORD_FIELDS)
            self._run(f"CREATE TABLE IF NOT EXISTS {TABLE} ({columns}) {self.table_options}")
            cur = self._run(probe)
        present = {d[0].decode() if isinstance(d[0], bytes) else d[0] for d in cur.description}
        cur.fetchall()
        for f in RECORD_FIELDS:
            if f not in present:
                self._run(f"ALTER TABLE {TABLE} ADD COLUMN {f} {self._column_type(f)}")
        self._commit()

    def _select(self, where: str = "", args: tuple = ()) -> list[dict[str, str]]:
        cur = self._run(f"SELECT {', '.join(RECORD_FIELDS)} FROM {TABLE} {where}", args)
        # str() turns the date objects of MariaDB and PostgreSQL into ISO text.
        return [{k: "" if v is None else str(v) for k, v in zip(RECORD_FIELDS, row)}
                for row in cur.fetchall()]

    def _read_all(self) -> list[dict[str, str]]:
        return self._select()

    def _read(self, uid: str) -> dict[str, str] | None:
        rows = self._select(f"WHERE uid = {self.mark}", (uid,))
        return rows[0] if rows else None

    def _write(self, record: dict[str, str], exists: bool) -> None:
        # An empty string is not a valid DATE; NULL is used for every field.
        values = {k: v or None for k, v in record.items()}
        if exists:
            fields = [f for f in RECORD_FIELDS if f != "uid"]
            sets = ", ".join(f"{f} = {self.mark}" for f in fields)
            self._run(f"UPDATE {TABLE} SET {sets} WHERE uid = {self.mark}",
                      tuple(values[f] for f in fields) + (record["uid"],))
        else:
            marks = ", ".join([self.mark] * len(RECORD_FIELDS))
            self._run(f"INSERT INTO {TABLE} ({', '.join(RECORD_FIELDS)}) VALUES ({marks})",
                      tuple(values[f] for f in RECORD_FIELDS))
        self._commit()

    def delete(self, uid: str) -> bool:
        cur = self._run(f"DELETE FROM {TABLE} WHERE uid = {self.mark}", (uid,))
        self._commit()
        return cur.rowcount > 0

    def close(self) -> None:
        if self._db is not None:
            try:
                self._db.close()
            except Exception:  # noqa: BLE001 - the server may have closed it already
                pass
            self._db = None


class SQLiteStore(SQLStore):
    """Records in a local SQLite file.

    Parameters
    ----------
    path : pathlib.Path
        The database file, created if missing. Keep it out of synchronised
        folders (kDrive, OneDrive): a sync client can copy it half-written.

    Raises
    ------
    StoreError
        If the file cannot be opened or is not an SQLite database.
    """

    errors = (sqlite3.Error,)

    def __init__(self, path: Path):
        self.label = f"SQLite — {path}"
        try:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            # The application and the bridge may write at the same time; wait
            # for the other one instead of failing at once.
            self._db = sqlite3.connect(path, timeout=10)
        except (OSError, sqlite3.Error) as exc:
            raise StoreError(f"{self.label}: {exc}") from exc
        self._prepare()


class MariaDBStore(SQLStore):
    """Records in a MariaDB or MySQL database.

    Parameters
    ----------
    host, port, database, user, password : str, int, str, str, str
        Connection. The database must exist; the table is created if the
        account may do so.
    tls : bool, default False
        Encrypt the connection and check the server's certificate.

    Raises
    ------
    StoreError
        If the driver is missing or the server refuses the connection.
    """

    mark = "%s"
    # TEXT holds 64 KB, less than 32 000 characters of 4 bytes each.
    long_type = "MEDIUMTEXT"
    # The default collations ignore case, but addresses do not.
    uid_type = ("VARCHAR(191) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin "
                "NOT NULL PRIMARY KEY")
    # A database created as latin1 would refuse most of Unicode.
    table_options = "DEFAULT CHARACTER SET utf8mb4"

    def __init__(self, host: str, port: int, database: str, user: str, password: str,
                 tls: bool = False):
        self.label = f"MariaDB — {user}@{host}:{port}/{database}"
        try:
            import pymysql  # optional dependency: extra "mariadb"
        except ImportError as exc:
            raise StoreError("Pilote MariaDB absent: pip install jobmarmot[mariadb]") from exc
        self.errors = (pymysql.MySQLError,)
        try:
            self._db = pymysql.connect(
                host=host, port=port, database=database, user=user, password=password,
                charset="utf8mb4", connect_timeout=CONNECT_TIMEOUT,
                ssl=ssl.create_default_context() if tls else None)
        except (pymysql.MySQLError, OSError, RuntimeError) as exc:
            raise StoreError(f"{self.label}: {exc}") from exc
        self._prepare()


class PostgreSQLStore(SQLStore):
    """Records in a PostgreSQL database.

    The parameters are those of :class:`MariaDBStore`.

    Raises
    ------
    StoreError
        If the driver is missing or the server refuses the connection.
    """

    mark = "%s"

    def __init__(self, host: str, port: int, database: str, user: str, password: str,
                 tls: bool = False):
        self.label = f"PostgreSQL — {user}@{host}:{port}/{database}"
        try:
            import pg8000.dbapi as pg  # optional dependency: extra "postgresql"
        except ImportError as exc:
            raise StoreError("Pilote PostgreSQL absent: pip install jobmarmot[postgresql]") from exc
        self.errors = (pg.Error,)
        try:
            self._db = pg.connect(
                host=host, port=port, database=database, user=user, password=password,
                timeout=CONNECT_TIMEOUT, ssl_context=ssl.create_default_context() if tls else None)
        except (pg.Error, OSError) as exc:
            raise StoreError(f"{self.label}: {_pg_message(exc)}") from exc
        self._prepare()


def _pg_message(exc: Exception) -> str:
    """The server's own sentence from a pg8000 error, which wraps it in a dict."""
    detail = exc.args[0] if exc.args else exc
    return detail.get("M", str(detail)) if isinstance(detail, dict) else str(detail)
