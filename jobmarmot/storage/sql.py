"""
SQL back ends: SQLite, MariaDB/MySQL and PostgreSQL.

All three use the tables of :mod:`jobmarmot.storage.tables`, each created when it is first
needed. Dates are real ``DATE`` columns, so the tables can be queried directly. The drivers are pure Python (``PyMySQL``,
``pg8000``), which keeps the packaged application free of compiled client
libraries, including on Windows ARM64.
"""

from __future__ import annotations

import contextlib
import sqlite3
import ssl
from collections.abc import Iterator
from pathlib import Path

from ..i18n import tr
from .base import Store, StoreError
from .tables import APPLICATIONS, Table

#: Start of the names of the tables, since a database may hold those of other programs.
PREFIX = "jobmarmot_"

#: The same up to version 1.9. A database that has such tables keeps them.
OLD_PREFIX = "orp_"

#: Most rows, and about the most characters, in one statement. A server refuses a statement
#: above some size (16 MB in MariaDB), and SQLite one with many parameters.
BATCH_ROWS, BATCH_TEXT = 50, 1_000_000

#: Seconds before giving up on a server that does not answer. Firefox shows
#: the extension's window while it waits, so this stays short.
CONNECT_TIMEOUT = 8

#: Seconds to wait for a table another program has locked, for instance an open
#: transaction in pgAdmin. The servers' own limits are "never" (PostgreSQL) and
#: up to a year (MariaDB). Below CONNECT_TIMEOUT, so that the server names the
#: lock before the connection is given up without a reason.
LOCK_TIMEOUT = 5


def _batches(rows: list[dict[str, str]]) -> Iterator[list[dict[str, str]]]:
    """Parts of *rows* that fit into one statement."""
    batch, size = [], 0
    for row in rows:
        length = sum(map(len, row.values()))
        if batch and (len(batch) == BATCH_ROWS or size + length > BATCH_TEXT):
            yield batch
            batch, size = [], 0
        batch.append(row)
        size += length
    if batch:
        yield batch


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
    #: Exceptions turned into :class:`StoreError`. Beside the driver's own, a
    #: broken connection raises OSError, and a text the database cannot hold
    #: ValueError (UnicodeError) or LookupError.
    errors: tuple[type[Exception], ...] = (OSError, ValueError, LookupError)
    #: The server's codes for: no such table, not allowed, locked.
    code_missing: frozenset = frozenset()
    code_denied: frozenset = frozenset()
    code_locked: frozenset = frozenset()

    _db = None
    #: Name of the table in use, for the messages.
    _name = PREFIX + APPLICATIONS.name
    #: Start of the names of the tables in this database.
    _prefix = PREFIX

    def __init__(self):
        #: Tables that were found or created since the store was opened.
        self._ready: set[str] = set()

    def _code(self, exc: BaseException | None):
        """The server's code of a driver error, or None."""
        return exc.args[0] if exc is not None and exc.args else None

    def _message(self, exc: Exception) -> str:
        """The driver's message."""
        return str(exc)

    def _failure(self, exc: Exception, hint: str = "") -> StoreError:
        """A driver error in words the user can act on.

        Parameters
        ----------
        exc : Exception
            One of :attr:`errors`.
        hint : str, optional
            What to do if the account lacks a right; added in that case only.
        """
        chain = (exc, exc.__cause__, exc.__context__)
        code = self._code(exc)
        if code in self.code_locked:
            text = (tr("la table {table} est verrouillée par un autre programme. "
                       "Terminez la transaction ouverte (COMMIT ou ROLLBACK), puis "
                       "réessayez.").format(table=self._name))
        elif any(isinstance(e, ssl.SSLCertVerificationError) for e in chain):
            text = tr("le certificat du serveur n'a pas pu être vérifié ({error}).").format(
                error=exc
            )
        elif any(isinstance(e, TimeoutError) for e in chain):
            text = tr("le serveur n'a pas répondu dans les {seconds} "
                      "secondes.").format(seconds=CONNECT_TIMEOUT)
        else:
            text = self._message(exc)
            if hint and code in self.code_denied:
                text += tr(". Avec un compte administrateur: {hint}").format(hint=hint)
        return StoreError(f"{self.label}: {text}")

    def _run(self, sql: str, args: tuple = (), hint: str = ""):
        """Execute one statement and return its cursor; *hint* as in :meth:`_failure`."""
        try:
            cur = self._db.cursor()
            cur.execute(sql, args)
            return cur
        except self.errors as exc:
            raise self._failure(exc, hint) from exc

    def _commit(self) -> None:
        try:
            self._db.commit()
        except self.errors as exc:
            raise self._failure(exc) from exc

    def _rollback(self) -> None:
        try:
            self._db.rollback()
        except self.errors as exc:
            raise self._failure(exc) from exc

    def _column_type(self, table: Table, field: str) -> str:
        if field == "uid":
            return self.uid_type
        if field in table.dates:
            return "DATE"
        if field in table.numbers:
            return "INTEGER"
        return self.long_type if field in table.longs else self.text_type

    def _is_missing(self, exc: BaseException | None) -> bool:
        """Whether a statement failed because the table does not exist yet."""
        return self._code(exc) in self.code_missing

    def _prepare(self) -> None:
        """Get the first table ready, and close the connection if that fails.

        A connection left open by a failed attempt could hold a lock that
        makes the next attempt fail as well.
        """
        try:
            self._prefix = self._find_prefix()
            self._use(APPLICATIONS)
        except BaseException:
            self.close()
            raise

    def _find_prefix(self) -> str:
        """Whether the database has tables named by this version or by an older one."""
        denied = None
        # The new name comes first: if version 1.9 opens a database made by this one, it adds
        # empty tables of its own, which must not hide the data.
        for prefix in (PREFIX, OLD_PREFIX):
            self._name = prefix + APPLICATIONS.name
            try:
                self._probe(self._name).fetchall()
                return prefix
            except StoreError as exc:
                # MariaDB does not tell an account limited to some tables that another one is
                # missing, only that it is denied.
                if self._code(exc.__cause__) in self.code_denied:
                    denied = denied or exc
                elif not self._is_missing(exc.__cause__):
                    raise
                self._rollback()
        if denied:
            raise denied
        return PREFIX

    def _probe(self, name: str):
        """A cursor that has the columns of a table and no rows."""
        return self._run(f"SELECT * FROM {name} WHERE 1 = 0",
                         hint=f"GRANT ALL ON {name} TO {getattr(self, 'user', '')};")

    def _use(self, table: Table) -> str:
        """Get a table ready once, and return its name.

        The bridge only needs one or two of them, so the others do not make it slower.
        """
        self._name = self._prefix + table.name
        if table.name not in self._ready:
            self._prepare_table(table, self._name)
            self._ready.add(table.name)
        return self._name

    def _prepare_table(self, table: Table, name: str) -> None:
        """Create the table, or add the columns a newer version introduced."""
        user = getattr(self, "user", "")
        try:
            cur = self._probe(name)
        except StoreError as exc:
            if not self._is_missing(exc.__cause__):
                raise
            # It is not created blindly first, because PostgreSQL checks the
            # CREATE right even with IF NOT EXISTS, and an account limited to
            # reading and writing the table must work.
            self._rollback()
            columns = ", ".join(f"{f} {self._column_type(table, f)}" for f in table.fields)
            self._run(f"CREATE TABLE IF NOT EXISTS {name} ({columns}) {self.table_options}",
                      hint=f"GRANT ALL ON SCHEMA public TO {user};")
            cur = self._probe(name)
        present = {d[0].decode() if isinstance(d[0], bytes) else d[0] for d in cur.description}
        cur.fetchall()
        for f in table.fields:
            if f not in present:
                self._run(f"ALTER TABLE {name} ADD COLUMN {f} {self._column_type(table, f)}",
                          hint=f"ALTER TABLE {name} OWNER TO {user};")
        self._commit()

    def rows(self, table: Table, uid: str | None = None) -> list[dict[str, str]]:
        name = self._use(table)
        where, args = (f" WHERE uid = {self.mark}", (uid,)) if uid is not None else ("", ())
        cur = self._run(f"SELECT {', '.join(table.fields)} FROM {name}{where}", args)
        # str() turns the date objects of MariaDB and PostgreSQL into ISO text.
        rows = [{k: "" if v is None else str(v) for k, v in zip(table.fields, row)}
                for row in cur.fetchall()]
        self._commit()  # an open transaction would block a change of the table
        return rows

    def _put(self, table: Table, rows: list[dict[str, str]], alone: bool = False) -> None:
        name = self._use(table)
        marks = f"({', '.join([self.mark] * len(table.fields))})"
        try:
            if alone:
                self._run(f"DELETE FROM {name}")
            for batch in _batches(rows):
                self._drop(name, [row["uid"] for row in batch])
                # An empty text is not a valid DATE; NULL is used for every field.
                self._run(f"INSERT INTO {name} ({', '.join(table.fields)}) VALUES "
                          + ", ".join([marks] * len(batch)),
                          tuple(row[f] or None for row in batch for f in table.fields))
            self._commit()
        except StoreError:
            self._undo()
            raise

    def _remove(self, table: Table, uids: list[str]) -> int:
        name = self._use(table)
        try:
            n = sum(self._drop(name, uids[i:i + BATCH_ROWS])
                    for i in range(0, len(uids), BATCH_ROWS))
            self._commit()
        except StoreError:
            self._undo()
            raise
        return n

    def _drop(self, name: str, uids: list[str]) -> int:
        """Delete some rows, without ending the transaction."""
        return self._run(f"DELETE FROM {name} WHERE uid IN ({', '.join([self.mark] * len(uids))})",
                         tuple(uids)).rowcount

    def _undo(self) -> None:
        """Take back the changes after an error, which is the one to show."""
        with contextlib.suppress(StoreError):
            self._rollback()

    def close(self) -> None:
        if self._db is not None:
            try:
                self._db.close()
            except Exception:  # noqa: BLE001 - the server may have closed it already
                pass
            self._db = None


class SQLiteStore(SQLStore):
    """The tables in a local SQLite file.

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

    errors = (sqlite3.Error, *SQLStore.errors)

    def __init__(self, path: Path):
        super().__init__()
        self.label = f"SQLite — {path}"
        try:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            # The application and the bridge may write at the same time; wait
            # for the other one instead of failing at once.
            self._db = sqlite3.connect(path, timeout=10)
        except self.errors as exc:
            raise self._failure(exc) from exc
        self._prepare()

    def _is_missing(self, exc: BaseException | None) -> bool:
        return "no such table" in str(exc)  # SQLite has no code of its own for it


class MariaDBStore(SQLStore):
    """The tables in a MariaDB or MySQL database.

    Parameters
    ----------
    host, port, database, user, password : str, int, str, str, str
        Connection. The database must exist; the tables are created if the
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
    code_missing = frozenset({1146})
    code_denied = frozenset({1044, 1142})
    code_locked = frozenset({1205})

    def __init__(self, host: str, port: int, database: str, user: str, password: str,
                 tls: bool = False):
        super().__init__()
        self.label, self.user = f"MariaDB — {user}@{host}:{port}/{database}", user
        try:
            import pymysql  # optional dependency: extra "mariadb"
        except ImportError as exc:
            raise StoreError(tr("Pilote MariaDB absent: pip install jobmarmot[mariadb]")) from exc
        self.errors = (pymysql.MySQLError, RuntimeError, *SQLStore.errors)
        try:
            self._db = pymysql.connect(
                host=host, port=port, database=database, user=user, password=password,
                charset="utf8mb4", connect_timeout=CONNECT_TIMEOUT,
                read_timeout=CONNECT_TIMEOUT, write_timeout=CONNECT_TIMEOUT,
                init_command=f"SET SESSION lock_wait_timeout = {LOCK_TIMEOUT}, "
                             f"innodb_lock_wait_timeout = {LOCK_TIMEOUT}",
                ssl=ssl.create_default_context() if tls else None)
        except self.errors as exc:
            raise self._failure(exc) from exc
        self._prepare()


class PostgreSQLStore(SQLStore):
    """The tables in a PostgreSQL database.

    The parameters are those of :class:`MariaDBStore`.

    Raises
    ------
    StoreError
        If the driver is missing or the server refuses the connection.
    """

    mark = "%s"
    code_missing = frozenset({"42P01"})
    code_denied = frozenset({"42501"})
    code_locked = frozenset({"55P03"})

    def __init__(self, host: str, port: int, database: str, user: str, password: str,
                 tls: bool = False):
        super().__init__()
        self.label, self.user = f"PostgreSQL — {user}@{host}:{port}/{database}", user
        try:
            import pg8000.dbapi as pg  # optional dependency: extra "postgresql"
        except ImportError as exc:
            raise StoreError(
                tr("Pilote PostgreSQL absent: pip install jobmarmot[postgresql]")
            ) from exc
        self.errors = (pg.Error, *SQLStore.errors)
        try:
            self._db = pg.connect(
                host=host, port=port, database=database, user=user, password=password,
                timeout=CONNECT_TIMEOUT, ssl_context=ssl.create_default_context() if tls else None,
                # Otherwise the server answers in the encoding of the database,
                # which is not always one Python knows.
                startup_params={"client_encoding": "UTF8"})
        except self.errors as exc:
            raise self._failure(exc) from exc
        try:
            self._run(f"SET lock_timeout TO '{LOCK_TIMEOUT}s'")
            self._commit()  # a later rollback would undo the setting
        except StoreError:
            self.close()
            raise
        self._prepare()

    @staticmethod
    def _detail(exc: BaseException | None) -> dict:
        """The fields of a server error, which pg8000 keeps in a dict."""
        first = exc.args[0] if exc is not None and exc.args else None
        return first if isinstance(first, dict) else {}

    def _code(self, exc: BaseException | None):
        return self._detail(exc).get("C")

    def _message(self, exc: Exception) -> str:
        return self._detail(exc).get("M") or str(exc)
