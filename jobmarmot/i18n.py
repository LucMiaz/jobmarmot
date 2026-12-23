"""
Languages of the application.

The texts are written in French in the code and translated when they are shown::

    tr("Fichier créé: {path}").format(path=path)

A translation is looked up in ``data/locale/<language>.json``, a dict from the French
text to the translated one. A text without translation is shown in French.

Values kept in files stay French whatever the language, because the workbook and the
form 716.007 use them: *en suspens*, *plein temps*, *oui*, ... They are translated for the
eye only. Texts in tables made when a module is read are only marked, with :func:`mark`,
and translated later, since the user may change the language at any time.
"""

from __future__ import annotations

import functools
import json
import locale
import sys
from pathlib import Path

#: Languages of the application, each by its own name. French is the one of the code.
LANGUAGES: dict[str, str] = {"fr": "Français", "de": "Deutsch", "it": "Italiano", "en": "English"}

_FOLDER = Path(__file__).resolve().parent / "data" / "locale"

#: File the Windows installer leaves next to the program, holding the chosen language.
INSTALLED = "language.txt"

_state = {"language": "fr"}


@functools.lru_cache(maxsize=None)
def catalogue(language: str) -> dict[str, str]:
    """The translations of one language; empty for French."""
    if language == "fr":
        return {}
    return json.loads((_FOLDER / f"{language}.json").read_text(encoding="utf-8"))


def tr(text: str) -> str:
    """A French text of the code in the language of the user.

    Examples
    --------
    >>> use("de"); tr("en suspens")
    'offen'
    >>> use("fr"); tr("en suspens")
    'en suspens'
    """
    return catalogue(_state["language"]).get(text, text)


def mark(text: str) -> str:
    """Mark a text for translation without translating it yet."""
    return text


def use(language: str) -> None:
    """Show the application in a language; unknown ones count as French."""
    _state["language"] = language if language in LANGUAGES else "fr"


def current() -> str:
    """Code of the language in use."""
    return _state["language"]


def preferred(cfg: dict) -> str:
    """The language to start with.

    Parameters
    ----------
    cfg : dict
        Settings of :func:`jobmarmot.config.load_config`.

    Returns
    -------
    str
        The language chosen in the application, else the one chosen in the Windows
        installer, else French for settings made before there were other languages, else
        the one of the system, or English if JobMarmot does not speak it.
    """
    if cfg.get("language") in LANGUAGES:
        return cfg["language"]
    if getattr(sys, "frozen", False):
        try:
            chosen = Path(sys.executable).with_name(INSTALLED).read_text(encoding="utf-8").strip()
        except (OSError, UnicodeDecodeError):
            chosen = ""  # another system, or the portable version
        if chosen in LANGUAGES:
            return chosen
    if cfg.get("xlsx"):
        return "fr"
    return _system()


def _system() -> str:
    """The language of the system if JobMarmot speaks it, else English."""
    if sys.platform.startswith("win"):
        import ctypes  # the locale module gives names such as "French_Switzerland" there
        name = locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), "")
    elif sys.platform == "darwin":
        import subprocess  # programs opened from the Finder have no LANG
        out = subprocess.run(["defaults", "read", "-g", "AppleLanguages"], capture_output=True,
                             text=True, check=False).stdout
        name = out.strip(' ()\n"')
    else:
        import os
        name = next((os.environ[k] for k in ("LC_ALL", "LC_MESSAGES", "LANG") if os.environ.get(k)),
                    "")
    return name[:2] if name[:2] in LANGUAGES else "en"
