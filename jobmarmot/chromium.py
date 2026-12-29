"""
Registration of the application with Chrome, Edge and Chromium.

The principle is the one of :mod:`jobmarmot.firefox`: a small JSON manifest names
the program and the extensions allowed to start it. Chromium identifies an
extension by an id that each store gives, see :data:`BROWSERS`.
See https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path

from .config import config_dir
from .firefox import HOST_NAME, host_command

#: Id of a copy loaded by hand, made with ``packaging/build_chromium.py --test``.
TEST_ID = "phahbjeapjkhppkfmojnmplbhcjegbmp"


@dataclass(frozen=True)
class Browser:
    """A browser and, once the extension is published there, its store.

    Attributes
    ----------
    name : str
        For messages.
    registry : str
        Its registry key on Windows, below ``HKEY_CURRENT_USER``.
    mac, linux : str
        Its folder below ``~/Library/Application Support`` and ``~/.config``.
    store : str
        Address of the extension in the store, without its id.
    extension_id : str
        Id given by that store; empty until the extension is published there.
    """

    name: str
    registry: str
    mac: str
    linux: str
    store: str = ""
    extension_id: str = ""

    @property
    def page(self) -> str:
        """Page of the extension in the store, or "" before its publication."""
        return self.store + self.extension_id if self.extension_id else ""


#: The browsers the application is registered with. The extension is not offered
#: in the store of Chrome, whose registration has a fee; a copy loaded by hand
#: works there too.
BROWSERS: tuple[Browser, ...] = (
    Browser("Chrome", r"Software\Google\Chrome", "Google/Chrome", "google-chrome"),
    Browser("Edge", r"Software\Microsoft\Edge", "Microsoft Edge", "microsoft-edge",
            "https://microsoftedge.microsoft.com/addons/detail/",
            "odaniiamanahdekekgbnedfdncdeoalb"),
    Browser("Chromium", r"Software\Chromium", "Chromium", "chromium"),
)


def allowed_origins() -> list[str]:
    """The extensions that may start the application."""
    ids = [TEST_ID, *(b.extension_id for b in BROWSERS if b.extension_id)]
    return [f"chrome-extension://{i}/" for i in ids]


def _registry_key(browser: Browser) -> str:
    return rf"{browser.registry}\NativeMessagingHosts\{HOST_NAME}"


def manifest_paths() -> list[Path]:
    """Where the manifests lie: one on Windows, else one for each browser found.

    A browser that was never started has no folder yet and is left out.
    """
    if sys.platform.startswith("win"):
        return [config_dir() / f"{HOST_NAME}.chromium.json"]
    if sys.platform == "darwin":
        folders = [Path.home() / "Library/Application Support" / b.mac for b in BROWSERS]
    else:
        folders = [Path.home() / ".config" / b.linux for b in BROWSERS]
    return [f / "NativeMessagingHosts" / f"{HOST_NAME}.json" for f in folders if f.is_dir()]


def register() -> list[Path]:
    """Tell the browsers where the application is; safe to repeat.

    Returns
    -------
    list of pathlib.Path
        The manifests written.

    Raises
    ------
    OSError
        If the program is missing, or a file or the registry cannot be written.
    """
    paths = manifest_paths()
    if not paths:
        return []
    manifest = json.dumps({
        "name": HOST_NAME,
        "description": "JobMarmot — enregistre les annonces envoyées par l'extension",
        "path": str(host_command()),
        "type": "stdio",
        "allowed_origins": allowed_origins(),
    }, indent=2, ensure_ascii=False)
    for path in paths:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(manifest, encoding="utf-8")
    if sys.platform.startswith("win"):
        import winreg  # Windows only
        for browser in BROWSERS:
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _registry_key(browser)) as key:
                winreg.SetValueEx(key, "", 0, winreg.REG_SZ, str(paths[0]))
    return paths


def unregister() -> None:
    """Undo :func:`register`; does nothing when not registered."""
    for path in manifest_paths():
        path.unlink(missing_ok=True)
    if sys.platform.startswith("win"):
        import winreg  # Windows only
        for browser in BROWSERS:
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, _registry_key(browser))
            except FileNotFoundError:
                pass  # already gone
