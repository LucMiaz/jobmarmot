"""
Updates from the releases on GitHub.

The application asks GitHub for the latest release and compares its version.
On Windows, when it was installed with the installer, it can download the new
installer, check it against the list of SHA-256 sums of the same release, and
start it. Elsewhere it opens the page of the release.

Only the version number is asked for; nothing about the user is sent.
"""

from __future__ import annotations

import hashlib
import json
import platform
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from . import __version__
from .i18n import tr
from .models import app_dir

#: Repository whose releases are used.
REPOSITORY = "lucmiaz/jobmarmot"

#: Page shown when the application cannot install the update itself.
RELEASES_PAGE = f"https://github.com/{REPOSITORY}/releases/latest"

#: Seconds before a request is given up.
TIMEOUT = 15

#: Largest installer accepted, in bytes. Today's are about 20 MB.
MAX_SIZE = 300_000_000


class UpdateError(Exception):
    """The update could not be found, downloaded or checked."""


@dataclass
class Release:
    """A published version.

    Attributes
    ----------
    version : str
        Without the leading "v".
    page : str
        Its address on GitHub.
    files : dict of str to str
        File name → download address.
    """

    version: str
    page: str = RELEASES_PAGE
    files: dict[str, str] = field(default_factory=dict)


def as_numbers(version: str) -> tuple[int, ...]:
    """A version as numbers that compare correctly.

    Examples
    --------
    >>> as_numbers("1.10") > as_numbers("1.9")
    True
    >>> as_numbers("1.1") == as_numbers("v1.1.0")
    True
    """
    numbers = [int(n) for n in re.findall(r"\d+", version)]
    while numbers and numbers[-1] == 0:
        numbers.pop()
    return tuple(numbers)


def _open(url: str):
    if not url.startswith("https://"):
        raise UpdateError(tr("Adresse refusée: {url}").format(url=url))
    request = urllib.request.Request(url, headers={"User-Agent": f"JobMarmot/{__version__}"})
    try:
        return urllib.request.urlopen(request, timeout=TIMEOUT)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise UpdateError(tr("Aucune version publiée n'a été trouvée sur GitHub "
                              "(le dépôt est peut-être privé).")) from exc
        raise UpdateError(tr("GitHub a répondu {code}.").format(code=exc.code)) from exc
    except OSError as exc:
        raise UpdateError(tr("GitHub est inaccessible: {error}").format(error=exc)) from exc


def latest() -> Release:
    """Ask GitHub for the latest release.

    Raises
    ------
    UpdateError
        If GitHub cannot be reached or has no release.
    """
    with _open(f"https://api.github.com/repos/{REPOSITORY}/releases/latest") as answer:
        try:
            data = json.load(answer)
            return Release(data["tag_name"].lstrip("v"), data["html_url"],
                           {f["name"]: f["browser_download_url"] for f in data["assets"]})
        except (ValueError, KeyError) as exc:
            raise UpdateError(tr("Réponse de GitHub incomprise.")) from exc


def is_newer(release: Release) -> bool:
    """Whether a release is newer than the running application."""
    return as_numbers(release.version) > as_numbers(__version__)


def installed() -> bool:
    """Whether the application was set up by its Windows installer."""
    return (sys.platform.startswith("win") and getattr(sys, "frozen", False)
            and (app_dir() / "Uninstall.exe").exists())


def installer_name(release: Release) -> str | None:
    """Name of the installer for this computer, if the release holds one."""
    system = "arm64" if platform.machine().lower() in ("arm64", "aarch64") else "x64"
    return next((n for n in release.files if n.endswith(f"-windows-{system}-setup.exe")), None)


def download(release: Release, progress=None) -> Path:
    """Download the installer for this computer and check it.

    Parameters
    ----------
    release : Release
        From :func:`latest`.
    progress : callable, optional
        Called with the number of bytes received so far.

    Returns
    -------
    pathlib.Path
        The installer, in a new temporary folder.

    Raises
    ------
    UpdateError
        If the release has no installer for this computer, or if the file does
        not match the sum published with it.
    """
    name = installer_name(release)
    if name is None or "SHA256SUMS.txt" not in release.files:
        raise UpdateError(tr("Cette version n'a pas d'installateur pour cet ordinateur."))
    with _open(release.files["SHA256SUMS.txt"]) as answer:
        sums = dict(reversed(line.split(maxsplit=1))
                    for line in answer.read(1_000_000).decode("utf-8").splitlines() if line.strip())
    # sha256sum marks files read as binary with a star.
    expected = sums.get(name) or sums.get(f"*{name}")
    if not expected:
        raise UpdateError(tr("La somme de contrôle de l'installateur manque."))
    path = Path(tempfile.mkdtemp(prefix="jobmarmot-")) / name
    digest, size = hashlib.sha256(), 0
    try:
        with _open(release.files[name]) as answer, open(path, "wb") as out:
            while chunk := answer.read(1 << 18):
                size += len(chunk)
                if size > MAX_SIZE:
                    raise UpdateError(tr("Le fichier est anormalement grand."))
                digest.update(chunk)
                out.write(chunk)
                if progress:
                    progress(size)
    except OSError as exc:
        raise UpdateError(tr("Téléchargement interrompu: {error}").format(error=exc)) from exc
    if digest.hexdigest() != expected.lower():
        path.unlink(missing_ok=True)
        raise UpdateError(
            tr("Le fichier reçu ne correspond pas à celui publié. Rien n'a été installé.")
        )
    return path


def start_installer(path: Path) -> None:
    """Start the installer; the application must then close, since the
    installer replaces its files."""
    subprocess.Popen([str(path)])  # noqa: S603 - checked by download()
