"""
Settings shared by the application and the Firefox bridge.

Settings live in one JSON file, ``config.json``, in the user's configuration
folder (:func:`config_dir`). The storage settings are under the key
``"store"``. Database passwords are never written to that file. They go to
the operating system's password store through ``keyring`` (Windows Credential
Manager, macOS Keychain, Secret Service on Linux). The environment variable
:data:`PASSWORD_ENV` takes precedence, for machines without such a store.
"""

from __future__ import annotations

import contextlib
import json
import os
import sys
import time
from pathlib import Path
from .i18n import mark, tr

#: Environment variable holding the database password, if set.
PASSWORD_ENV = "JOBMARMOT_DB_PASSWORD"

#: Name under which passwords are filed in the system's password store.
KEYRING_SERVICE = "JobMarmot"

#: Folder of the settings before the application was called JobMarmot.
LEGACY_DIR = "ORP-Preuves"

#: Storage back ends, with the label shown in the settings window.
BACKENDS: dict[str, str] = {
    "sqlite": "SQLite (fichier local)",
    "mariadb": "MariaDB / MySQL",
    "postgresql": "PostgreSQL",
    "csv": "Fichiers CSV",
}

#: Standard port of each database server.
DEFAULT_PORTS: dict[str, int] = {"mariadb": 3306, "postgresql": 5432}


def config_dir() -> Path:
    """The per-user configuration folder; not created here.

    Returns
    -------
    pathlib.Path
        ``%APPDATA%\\JobMarmot`` on Windows,
        ``~/Library/Application Support/JobMarmot`` on macOS and
        ``~/.config/JobMarmot`` (or ``$XDG_CONFIG_HOME``) elsewhere.
        ``JOBMARMOT_HOME`` overrides all of them.
    """
    if os.environ.get("JOBMARMOT_HOME"):
        return Path(os.environ["JOBMARMOT_HOME"])
    if sys.platform.startswith("win"):
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "JobMarmot"


def exchange_dir(desktop: bool = False) -> Path:
    """Where the folders with files for an AI are.

    Parameters
    ----------
    desktop : bool, default False
        Whether they are for an AI that is itself an application on this computer. Windows gives an
        application from a package its own copy of ``%APPDATA%``, so that its answer would
        never arrive there. These files are in ``JobMarmot`` in the folder of the user.
    """
    if not desktop:
        return config_dir()
    return config_dir() / "desktop" if os.environ.get("JOBMARMOT_HOME") else Path.home() / "JobMarmot"


def new_file(name: str, since: float) -> tuple[str, float] | None:
    """The latest answer of an AI, if it is new.

    Parameters
    ----------
    name : str
        The file, from :func:`exchange_dir` on.
    since : float
        Time of the last answer read.

    Returns
    -------
    (str, float) or None
        Its text and its time.
    """
    found = None
    for desktop in (False, True):
        path = exchange_dir(desktop) / name
        try:
            time = path.stat().st_mtime
            if time > since:
                found, since = (path.read_text(encoding="utf-8-sig"), time), time
        except (OSError, ValueError):
            pass  # none there, or not written to its end
    return found


def signal_file() -> Path:
    """The file the bridge writes after each change, so that an open window reads the storage."""
    return config_dir() / "changed.signal"


def signal_change() -> None:
    """Tell an open window that the storage was changed by the browser."""
    # The change itself is saved. At worst it is shown when the window is used again.
    with contextlib.suppress(OSError):
        signal_file().write_text(str(time.time_ns()), encoding="ascii")


def last_signal() -> int:
    """When the browser last changed the storage, to compare with an earlier answer; 0 if never."""
    try:
        return signal_file().stat().st_mtime_ns
    except OSError:
        return 0


def _legacy_dir() -> Path | None:
    """The settings folder of the former name, if this installation has one.

    None when ``JOBMARMOT_HOME`` chooses the folder: a chosen folder starts
    empty on purpose.
    """
    if os.environ.get("JOBMARMOT_HOME"):
        return None
    folder = config_dir().parent / LEGACY_DIR
    return folder if folder.is_dir() else None


def load_config() -> dict:
    """Read ``config.json``; an empty dict when it is missing or unreadable.

    Until the settings are saved once under the current name, those of the
    former name (:data:`LEGACY_DIR`) are read. That folder is never changed.
    """
    path = config_dir() / "config.json"
    legacy = _legacy_dir()
    if not path.exists() and legacy is not None:
        path = legacy / "config.json"
    try:
        cfg = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return cfg if isinstance(cfg, dict) else {}


def save_config(cfg: dict) -> None:
    """Write ``config.json`` in one step.

    Parameters
    ----------
    cfg : dict
        All settings. The file is replaced, so pass the full dict.
    """
    folder = config_dir()
    folder.mkdir(parents=True, exist_ok=True)
    # The bridge may read the file at any time: it must never see half of it.
    tmp = folder / "config.json.tmp"
    tmp.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, folder / "config.json")


def store_settings(cfg: dict | None = None) -> dict:
    """The storage settings, completed with defaults.

    Parameters
    ----------
    cfg : dict, optional
        Settings from :func:`load_config`; read from disk when None.

    Returns
    -------
    dict
        Keys ``backend``, ``sqlite_path``, ``csv_path``, ``host``, ``port``,
        ``database``, ``user`` and ``tls``.
    """
    saved = (load_config() if cfg is None else cfg).get("store") or {}
    backend = saved.get("backend") if saved.get("backend") in BACKENDS else "sqlite"
    sqlite_path = config_dir() / "postulations.sqlite3"
    legacy = _legacy_dir()
    if not sqlite_path.exists() and legacy and (legacy / sqlite_path.name).exists():
        # Posts already saved under the former name must stay visible.
        sqlite_path = legacy / sqlite_path.name
    return {
        "sqlite_path": str(sqlite_path),
        "csv_path": str(Path.home() / "Downloads" / "jobmarmot" / "postulations.csv"),
        "host": "localhost",
        "port": DEFAULT_PORTS.get(backend, 0),
        "database": "jobmarmot",
        "user": "",
        "tls": False,
        **{k: v for k, v in saved.items() if v not in (None, "")},
        "backend": backend,
    }


def _account(settings: dict) -> str:
    """The password store entry of one database account."""
    return "{backend}://{user}@{host}:{port}/{database}".format(**settings)


def get_password(settings: dict) -> str:
    """The database password, or "" when none is stored.

    Parameters
    ----------
    settings : dict
        Result of :func:`store_settings`.
    """
    if PASSWORD_ENV in os.environ:
        return os.environ[PASSWORD_ENV]
    try:
        import keyring  # optional: only the server back ends need it
        return keyring.get_password(KEYRING_SERVICE, _account(settings)) or ""
    except Exception:  # noqa: BLE001 - no password store on this machine
        # The server then refuses the login, with a clearer message than ours.
        return ""


def password_store() -> tuple[str, bool]:
    """Where :func:`set_password` puts the password, and whether it is protected.

    Returns
    -------
    name : str
        The store, in French, to be translated for messages.
    protected : bool
        True for the stores of the operating systems, which encrypt the
        password for the user's session. Any other back end of ``keyring`` is
        reported as unprotected, because some write a plain file.
    """
    names = {"Windows": mark("Gestionnaire d'identification de Windows"),
             "macOS": mark("trousseau d'accès de macOS"),
             "SecretService": mark("trousseau de la session (Secret Service)"),
             "libsecret": mark("trousseau de la session (libsecret)"),
             "kwallet": mark("portefeuille KWallet")}
    try:
        import keyring  # optional: only the server back ends need it
        backend = keyring.get_keyring()
        if type(backend).__module__ == "keyring.backends.chainer":
            backend = backend.backends[0]  # the first one of the chain receives the password
    except Exception:  # noqa: BLE001 - set_password will explain what is wrong
        return mark("aucun"), False
    package, _, module = type(backend).__module__.rpartition(".")
    if package == "keyring.backends" and module in names:
        return names[module], True
    return type(backend).__module__, False


def set_password(settings: dict, password: str) -> None:
    """File the database password in the system's password store.

    Parameters
    ----------
    settings : dict
        Result of :func:`store_settings`.
    password : str
        The password.

    Raises
    ------
    RuntimeError
        If the system has no usable password store.
    """
    try:
        import keyring  # optional: only the server back ends need it
        keyring.set_password(KEYRING_SERVICE, _account(settings), password)
        if keyring.get_password(KEYRING_SERVICE, _account(settings)) != password:
            raise RuntimeError(tr("le mot de passe relu est différent"))  # e.g. the "null" back end
    except Exception as exc:  # noqa: BLE001 - keyring back ends raise their own types
        raise RuntimeError(
            tr("Le mot de passe n'a pas pu être enregistré dans le "
               "gestionnaire de mots de passe du système. Définissez plutôt la "
               "variable d'environnement {variable}. ({error})").format(
                   variable=PASSWORD_ENV, error=exc)) from exc
