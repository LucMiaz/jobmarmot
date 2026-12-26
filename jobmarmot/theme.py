"""
Look of the windows: the Sun Valley theme, light or dark.

Tk draws its windows as in the nineties unless it gets a theme. Sun Valley
(``sv-ttk``, MIT licence) follows the design of Windows 11 on every system. It knows
some things too little, which are added here:

- its sizes are pixels, so everything is multiplied by :func:`scale` on screens that
  Windows enlarges (125 %, 150 %, ...);
- its fonts only come with Windows 11, so those of :mod:`jobmarmot.fonts` are used;
- the title bar belongs to the system and stays light unless Windows is told.
"""

from __future__ import annotations

import sys
import tkinter as tk
from tkinter import font, ttk

import darkdetect
import sv_ttk

from . import fonts

#: Choices of the user, by the value kept in the settings.
CHOICES: dict[str, str] = {"system": "Comme le système", "light": "Claire", "dark": "Sombre"}

#: Colours the theme does not provide, or too pale: (light, dark). The selected line of
#: a table is hard to see with the greys of Sun Valley.
COLOURS: dict[str, tuple[str, str]] = {
    "error": ("#b3261e", "#ff9a92"),
    "warning": ("#8a4600", "#ffb870"),
    "selection": ("#cfe4f7", "#0f4a78"),
    "text": ("#191919", "#ffffff"),
    "menu": ("#ffffff", "#2b2b2b"),
    "stripe": ("#eef3f8", "#272c33"),
    "rule": ("#d3dae1", "#444b54"),
}

#: ``DWMWA_USE_IMMERSIVE_DARK_MODE`` of the Windows API, from Windows 10 20H1 on.
_DARK_TITLE_BAR = 20


def sharpen() -> None:
    """Have Windows draw the text at the true resolution of the screen.

    Without this, Windows enlarges a picture of the window, which looks blurred. To be
    called before the first window. Does nothing on the other systems.
    """
    if not sys.platform.startswith("win"):
        return
    import ctypes
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass  # before Windows 8.1, or already set: the window is only less sharp


def scale(widget: tk.Misc) -> float:
    """How much larger than at 96 dots per inch things must be drawn; at least 1.

    Rounded to quarters, the steps of Windows. macOS enlarges by itself.
    """
    if widget.tk.call("tk", "windowingsystem") == "aqua":
        return 1.0
    return max(1.0, round(widget.winfo_fpixels("1i") / 96 * 4) / 4)


def px(widget: tk.Misc, size: int) -> int:
    """A length in pixels for this screen, from the one at 96 dots per inch."""
    return round(size * scale(widget))


def is_dark(widget: tk.Misc) -> bool:
    """Whether the dark theme is shown."""
    return ttk.Style(widget).theme_use() == "sun-valley-dark"


def colour(widget: tk.Misc, name: str) -> str:
    """A colour of :data:`COLOURS` for the theme that is shown."""
    return COLOURS[name][is_dark(widget)]


def _system_is_dark() -> bool:
    try:
        return darkdetect.theme() == "Dark"
    except Exception:  # noqa: BLE001 - a question to the desktop; without answer, light
        return False


def _set_fonts(root: tk.Tk) -> None:
    """Give the theme its fonts, in the size of the screen, once."""
    if getattr(root, "_fonts_set", False):
        return
    root._fonts_set = True
    sans, serif = fonts.families(root)
    # Negative sizes are pixels, as in the theme. Tk forgets a font without a reference.
    root._frame_title = font.Font(root, name="FrameTitleFont", family=serif, weight="bold",
                                  size=round(-14 * scale(root)))
    for name in font.names(root):
        f = font.nametofont(name, root=root)
        if name.startswith("SunValley"):
            title = any(word in name for word in ("Subtitle", "Title", "Display"))
            f.configure(size=round(f.cget("size") * scale(root)), family=serif if title else sans,
                        weight="bold" if title or "Strong" in name else "normal")
        elif name.startswith("Tk") and name != "TkFixedFont":
            f.configure(family=sans)  # the messages that Tk draws itself


def colour_menu(menu: tk.Menu | str) -> None:
    """Give a menu the colours shown."""
    if isinstance(menu, str):
        return  # the copy Tk makes for the menu bar, which follows its original
    text = colour(menu, "text")
    menu.configure(background=colour(menu, "menu"), foreground=text, selectcolor=text,
                   activebackground=colour(menu, "selection"), activeforeground=text,
                   relief="flat", borderwidth=px(menu, 3), activeborderwidth=0)


def _colour_title_bar(window: tk.Misc) -> None:
    """Give the title bar of a window the theme; Windows only."""
    if not sys.platform.startswith("win"):
        return
    import ctypes
    from ctypes import wintypes
    try:
        parent = ctypes.windll.user32.GetParent
        parent.argtypes, parent.restype = [wintypes.HWND], wintypes.HWND
        dark = ctypes.c_int(is_dark(window))
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            wintypes.HWND(parent(window.winfo_id())), wintypes.DWORD(_DARK_TITLE_BAR),
            ctypes.byref(dark), wintypes.DWORD(ctypes.sizeof(dark)))
    except (AttributeError, OSError):
        pass  # an older Windows: the title bar stays light


def apply(root: tk.Tk, choice: str = "system") -> None:
    """Show the application with a theme; can be repeated to change it.

    Parameters
    ----------
    root : tkinter.Tk
        The main window.
    choice : str, default "system"
        Key of :data:`CHOICES`; anything else counts as "system".
    """
    dark = choice == "dark" or (choice != "light" and _system_is_dark())
    sv_ttk.get_theme(root)  # loads the theme and its fonts
    _set_fonts(root)
    sv_ttk.set_theme("dark" if dark else "light", root)
    style = ttk.Style(root)
    body = font.nametofont("SunValleyBodyFont", root=root)
    style.configure("Treeview", rowheight=body.metrics("linespace") + px(root, 8))
    style.map("Treeview", background=[("selected", colour(root, "selection"))],
              foreground=[("selected", colour(root, "text"))])
    style.configure("TLabelframe.Label", font="FrameTitleFont")
    # Without a margin, what a frame holds covers its border.
    style.configure("TLabelframe", padding=px(root, 6))
    # The list a combobox opens is a plain Tk widget.
    root.option_add("*TCombobox*Listbox.font", "SunValleyBodyFont")
    root.option_add("*Menu.font", "SunValleyBodyFont")
    # In place of what Sun Valley does here: grey menus with white ticks, and nothing
    # at all on Windows. Every menu gets this event after the theme was changed.
    root.bind_class("Menu", "<<ThemeChanged>>", lambda e: colour_menu(e.widget))
    for window in (root, *(w for w in root.winfo_children() if isinstance(w, tk.Toplevel))):
        _colour_title_bar(window)
    root.bind_class("Toplevel", "<Map>", lambda e: _colour_title_bar(e.widget))
