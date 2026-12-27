"""
Fonts of the windows and of the generated PDF pages: Inter for text, Georgia for titles.

Inter is free (SIL Open Font License) and comes with the application, in ``data/fonts``.
It is only lent to this process: nothing is installed on the computer. The windows on macOS use
the font of the system instead, which looks much the same: Tk does not find a font lent to its
process there, although macOS accepts it.

Georgia belongs to Microsoft and cannot be shipped. Windows and macOS have it; elsewhere
the nearest serif font found takes its place (:data:`SERIFS`).
"""

from __future__ import annotations

import ctypes
import ctypes.util
import functools
import logging
import sys
import tkinter as tk
from pathlib import Path
from tkinter import font
from typing import NamedTuple

logger = logging.getLogger(__name__)

#: Folder of the fonts that come with the application.
FOLDER: Path = Path(__file__).parent / "data" / "fonts"

#: Font of the text.
SANS = "Inter"

#: Fonts of the titles, the first one that is installed. Gelasio has the widths of Georgia.
SERIFS: tuple[str, ...] = ("Georgia", "Gelasio", "DejaVu Serif", "Liberation Serif")

#: Files of Georgia Bold on Windows and macOS, for the PDF pages.
GEORGIA_BOLD: tuple[str, ...] = (
    r"C:\Windows\Fonts\georgiab.ttf",
    "/System/Library/Fonts/Supplemental/Georgia Bold.ttf")

#: ``FR_PRIVATE`` of the Windows API: only this process sees the font.
_PRIVATE = 0x10


class PdfFonts(NamedTuple):
    """Names of the fonts registered for the PDF pages."""

    body: str
    bold: str
    title: str


@functools.cache  # once is enough
def load() -> bool:
    """Make Inter available to the windows of this process.

    To be called before the first window, since Tk reads the list of fonts only once on
    some systems.

    Returns
    -------
    bool
        False on macOS, or if the system refused. The windows then use the system's font.
    """
    if sys.platform == "darwin":
        return False
    files = sorted(FOLDER.glob("*.ttf"))
    try:
        if sys.platform.startswith("win"):
            added = [ctypes.windll.gdi32.AddFontResourceExW(str(f), _PRIVATE, 0) for f in files]
        else:
            library = ctypes.CDLL(ctypes.util.find_library("fontconfig") or "libfontconfig.so.1")
            library.FcConfigAppFontAddFile.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
            added = [library.FcConfigAppFontAddFile(None, str(f).encode()) for f in files]
    except (OSError, AttributeError) as exc:
        logger.warning("Inter could not be loaded: %s", exc)
        return False
    return bool(added) and all(added)


def families(root: tk.Misc) -> tuple[str, str]:
    """Families for the text and for the titles.

    Parameters
    ----------
    root : tkinter.Misc
        Any window, to ask which fonts exist.

    Returns
    -------
    (str, str)
        Inter and Georgia, or what takes their place. The text is never in Inter on macOS, even
        where it is installed, so that every Mac shows the same.
    """
    installed = set(font.families(root))
    sans = SANS if SANS in installed and sys.platform != "darwin" else \
        font.nametofont("TkDefaultFont", root=root).actual("family")
    return sans, next((f for f in SERIFS if f in installed), sans)


def register_for_pdf() -> PdfFonts:
    """Fonts for the generated pages. Only the letters used are put in the PDF.

    Helvetica, which every PDF reader has, stands in for a file that is damaged or
    missing, although it lacks many letters.
    """
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFError, TTFont

    def register(name: str, *files: str | Path) -> str | None:
        for file in files:
            try:
                pdfmetrics.registerFont(TTFont(name, str(file)))
                return name
            except (TTFError, OSError):
                continue  # not on this system, or damaged: try the next one
        return None

    body = register("Body", FOLDER / "Inter-Regular.ttf") or "Helvetica"
    bold = register("BodyB", FOLDER / "Inter-Bold.ttf") or "Helvetica-Bold"
    return PdfFonts(body, bold, register("Title", *GEORGIA_BOLD) or bold)
