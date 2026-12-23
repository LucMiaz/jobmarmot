"""
Registration of the application with Firefox.

Firefox starts a *native messaging host* only if a small JSON manifest names
it and lists the extension allowed to talk to it. On Windows the manifest is
found through the registry (``HKEY_CURRENT_USER``, so no administrator rights
are needed); on Linux and macOS it lies in a fixed folder of the user.
See https://developer.mozilla.org/docs/Mozilla/Add-ons/WebExtensions/Native_manifests
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

from .config import config_dir
from .i18n import tr
from .models import app_dir

#: Name of the host, as the extension calls it.
HOST_NAME = "io.github.lucmiaz.jobmarmot"

#: Id of the extension, from ``extension/manifest.json``.
EXTENSION_ID = "jobmarmot@lucmiaz.github.io"

#: Registry key of the host, below ``HKEY_CURRENT_USER``.
REGISTRY_KEY = rf"Software\Mozilla\NativeMessagingHosts\{HOST_NAME}"


#: The extension signed by Mozilla, shipped in releases. Absent from the
#: sources and from releases made without the signing keys.
EXTENSION_FILE = Path(__file__).resolve().parent / "data" / "jobmarmot.xpi"


def manifest_path() -> Path:
    """Where the host manifest of the current user lies."""
    if sys.platform.startswith("win"):
        return config_dir() / f"{HOST_NAME}.json"
    if sys.platform == "darwin":
        base = Path.home() / "Library/Application Support/Mozilla/NativeMessagingHosts"
    else:
        base = Path.home() / ".mozilla/native-messaging-hosts"
    return base / f"{HOST_NAME}.json"


def host_command() -> Path:
    """The program the browser starts, written first when running from sources.

    The packaged application ships ``jobmarmot-host`` next to the main
    program. From sources, a wrapper script starts the same Python, because
    the manifest accepts a path but no arguments.

    Raises
    ------
    FileNotFoundError
        If the packaged program is missing.
    """
    windows = sys.platform.startswith("win")
    if getattr(sys, "frozen", False):
        program = app_dir() / ("jobmarmot-host.exe" if windows else "jobmarmot-host")
        if not program.exists():
            raise FileNotFoundError(tr("Programme absent: {program}. Réinstallez "
                                       "l'application.").format(
                program=program))
        return program
    # pythonw.exe has no standard streams, which the protocol needs.
    python = Path(sys.executable)
    if windows and python.name.lower() == "pythonw.exe":
        python = python.with_name("python.exe")
    root = app_dir().parent
    folder = config_dir()
    folder.mkdir(parents=True, exist_ok=True)
    if windows:
        script = folder / "jobmarmot-host.bat"
        script.write_text(
            "@echo off\nchcp 65001 >nul\n"
            f'set "PYTHONPATH={root};%PYTHONPATH%"\n'
            f'"{python}" -m jobmarmot.native_host %*\n', encoding="utf-8", newline="\r\n")
    else:
        script = folder / "jobmarmot-host.sh"
        script.write_text(
            "#!/bin/sh\n"
            f'PYTHONPATH="{root}${{PYTHONPATH:+:$PYTHONPATH}}" '
            f'exec "{python}" -m jobmarmot.native_host "$@"\n', encoding="utf-8")
        script.chmod(0o755)
    return script


def register() -> Path:
    """Tell Firefox where the application is; safe to repeat.

    To be repeated after the application is moved to another folder.

    Returns
    -------
    pathlib.Path
        The manifest written.

    Raises
    ------
    FileNotFoundError
        If the packaged host program is missing.
    OSError
        If the manifest or the registry cannot be written.
    """
    command = host_command()
    path = manifest_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "name": HOST_NAME,
        "description": "JobMarmot — enregistre les annonces envoyées par l'extension",
        "path": str(command),
        "type": "stdio",
        "allowed_extensions": [EXTENSION_ID],
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    if sys.platform.startswith("win"):
        import winreg  # Windows only
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REGISTRY_KEY) as key:
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, str(path))
    return path


def unregister() -> None:
    """Undo :func:`register`; does nothing when not registered."""
    manifest_path().unlink(missing_ok=True)
    if sys.platform.startswith("win"):
        import winreg  # Windows only
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, REGISTRY_KEY)
        except FileNotFoundError:
            pass  # already gone


def is_registered() -> bool:
    """Whether the manifest exists and points to an existing program.

    A False after an update usually means that the application was moved.
    """
    try:
        manifest = json.loads(manifest_path().read_text(encoding="utf-8"))
        ok = Path(manifest["path"]).exists()
    except (OSError, ValueError, KeyError):
        return False
    if ok and sys.platform.startswith("win"):
        import winreg  # Windows only
        try:
            registered = winreg.QueryValue(winreg.HKEY_CURRENT_USER, REGISTRY_KEY)
        except OSError:
            return False
        return Path(registered) == manifest_path()
    return ok


def _browser_command() -> list[str]:
    """The command that opens a file with Firefox.

    Raises
    ------
    FileNotFoundError
        If Firefox is not found.
    """
    if sys.platform == "darwin":
        return ["open", "-a", "Firefox"]
    if sys.platform.startswith("win"):
        import winreg  # Windows only
        for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            try:
                program = winreg.QueryValue(
                    hive, r"Software\Microsoft\Windows\CurrentVersion\App Paths\firefox.exe")
            except OSError:
                continue  # not installed for this user, or for all users
            if Path(program.strip('"')).exists():
                return [program.strip('"')]
    program = shutil.which("firefox")
    if program:
        return [program]
    raise FileNotFoundError(tr("Firefox est introuvable."))


def open_extension() -> None:
    """Open the shipped extension with Firefox, which asks whether to add it.

    Raises
    ------
    FileNotFoundError
        If this copy of the application has no signed extension, or if
        Firefox is not found.
    OSError
        If Firefox cannot be started.
    """
    if not EXTENSION_FILE.exists():
        raise FileNotFoundError(tr("Cette version ne contient pas l'extension signée."))
    # Not waited for: Firefox may stay open for hours.
    subprocess.Popen([*_browser_command(), str(EXTENSION_FILE)])  # noqa: S603
