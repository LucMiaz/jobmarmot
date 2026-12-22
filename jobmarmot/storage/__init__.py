"""
Storage back ends for the records sent by the Firefox extension.

Every back end is a :class:`~jobmarmot.storage.base.Store` with the same
four operations (get, list, upsert, delete), so neither the bridge nor the
application knows which one is in use. :func:`open_store` picks it from the
settings.
"""

from __future__ import annotations

from pathlib import Path

from .. import config
from .base import Store, StoreError

__all__ = ["Store", "StoreError", "open_store"]


def open_store(settings: dict | None = None, password: str | None = None) -> Store:
    """Open the configured store, creating its table or folder if needed.

    Parameters
    ----------
    settings : dict, optional
        Result of :func:`jobmarmot.config.store_settings`; read from the
        settings file when None.
    password : str, optional
        Database password; looked up with
        :func:`jobmarmot.config.get_password` when None.

    Returns
    -------
    Store
        An open store. Use it as a context manager, or call ``close()``.

    Raises
    ------
    StoreError
        If the file or the server cannot be reached.

    Examples
    --------
    >>> with open_store() as store:  # doctest: +SKIP
    ...     store.list()
    """
    s = settings or config.store_settings()
    backend = s["backend"]
    if backend == "csv":
        from .csvfile import CSVStore
        return CSVStore(Path(s["csv_path"]))
    if backend == "sqlite":
        from .sql import SQLiteStore
        return SQLiteStore(Path(s["sqlite_path"]))
    from .sql import MariaDBStore, PostgreSQLStore
    cls = {"mariadb": MariaDBStore, "postgresql": PostgreSQLStore}[backend]
    pwd = config.get_password(s) if password is None else password
    return cls(s["host"], int(s["port"]), s["database"], s["user"], pwd, bool(s["tls"]))
