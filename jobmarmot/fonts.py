"""
Fonts of the windows and of the generated PDF pages: Inter for text, Georgia for titles.

Inter is free (SIL Open Font License) and comes with the application, in ``data/fonts``.
It is only lent to this process: nothing is installed on the computer.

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

#: ``kCTFontManagerErrorAlreadyRegistered`` of macOS: the font can be used all the same.
_ALREADY_THERE = 105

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
        False if the system refused. The windows then use its own font.
    """
    files = sorted(FOLDER.glob("*.ttf"))
    try:
        if sys.platform.startswith("win"):
            added = [ctypes.windll.gdi32.AddFontResourceExW(str(f), _PRIVATE, 0) for f in files]
        elif sys.platform == "darwin":
            added = [_add_on_macos(f) for f in files]
        else:
            library = ctypes.CDLL(ctypes.util.find_library("fontconfig") or "libfontconfig.so.1")
            library.FcConfigAppFontAddFile.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
            added = [library.FcConfigAppFontAddFile(None, str(f).encode()) for f in files]
    except (OSError, AttributeError) as exc:
        logger.warning("Inter could not be loaded: %s", exc)
        return False
    return bool(added) and all(added)


def _add_on_macos(file: Path) -> bool:
    """Register a font with Core Text for this process."""
    foundation = ctypes.CDLL(ctypes.util.find_library("CoreFoundation"))
    text = ctypes.CDLL(ctypes.util.find_library("CoreText"))
    make_url = foundation.CFURLCreateFromFileSystemRepresentation
    make_url.restype = ctypes.c_void_p
    make_url.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_long, ctypes.c_bool]
    register = text.CTFontManagerRegisterFontsForURL
    register.restype = ctypes.c_bool
    register.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(ctypes.c_void_p)]
    foundation.CFRelease.argtypes = [ctypes.c_void_p]
    foundation.CFErrorGetCode.argtypes = [ctypes.c_void_p]
    foundation.CFErrorGetCode.restype = ctypes.c_long
    error = ctypes.c_void_p()
    path = str(file).encode()
    url = make_url(None, path, len(path), False)
    try:
        if register(url, 1, ctypes.byref(error)):  # 1: kCTFontManagerScopeProcess
            return True
        code = foundation.CFErrorGetCode(error) if error else 0
        if code != _ALREADY_THERE:
            logger.warning("macOS refused the font %s: error %s", file.name, code)
        return code == _ALREADY_THERE
    finally:
        if error:
            foundation.CFRelease(error)
        foundation.CFRelease(url)


def families(root: tk.Misc) -> tuple[str, str]:
    """Families for the text and for the titles.

    Parameters
    ----------
    root : tkinter.Misc
        Any window, to ask which fonts exist.

    Returns
    -------
    (str, str)
        Inter and Georgia, or what takes their place.
    """
    installed = set(font.families(root))
    # The list may lack a font that was only lent to this process, so Tk is asked for the font
    # itself. Without it, the answer names the one that takes its place.
    found = SANS in installed or \
        font.Font(root=root, family=SANS, size=12).actual("family") == SANS
    sans = SANS if found else font.nametofont("TkDefaultFont", root=root).actual("family")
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
