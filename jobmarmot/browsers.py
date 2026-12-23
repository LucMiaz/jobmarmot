"""
The link between the application and all the browsers of this computer.

The user links "the browser" with one click and need not say which one: the
application registers with every browser it knows, see :mod:`jobmarmot.firefox`
and :mod:`jobmarmot.chromium`.
"""

from __future__ import annotations

import sys

from . import chromium, config, firefox
from .models import app_dir

#: Key of the settings that remembers that the user removed the link.
UNLINKED = "unlinked"


def register() -> None:
    """Link every browser; safe to repeat.

    Raises
    ------
    OSError
        If the program is missing, or a file or the registry cannot be written.
    """
    firefox.register()
    chromium.register()
    _remember(False)


def unregister() -> None:
    """Remove the link with every browser, until the user asks for it again."""
    firefox.unregister()
    chromium.unregister()
    _remember(True)


def is_registered() -> bool:
    """Whether the browsers are linked with a program that exists."""
    return firefox.is_registered()


def link_at_start() -> None:
    """Link the browsers when the packaged application opens.

    macOS and Linux have no installer to do it, a browser may have been added
    since, and a new version may know more browsers. Nothing is done after the
    user removed the link, or when running from sources.

    Raises
    ------
    OSError
        As :func:`register`.
    """
    if not getattr(sys, "frozen", False) or config.load_config().get(UNLINKED):
        return
    # macOS runs an application that was not moved out of the download folder
    # from a temporary place, which is gone the next time.
    if "/AppTranslocation/" in str(app_dir()):
        return
    register()


def _remember(unlinked: bool) -> None:
    """Keep the choice of the user in the settings, if it changed."""
    cfg = config.load_config()
    if bool(cfg.get(UNLINKED)) != unlinked:
        cfg[UNLINKED] = unlinked
        config.save_config(cfg)
