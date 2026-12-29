"""
Look of the windows: the Sun Valley theme, light or dark.

Tk draws its windows as in the nineties unless it gets a theme. Sun Valley
(``sv-ttk``, MIT licence) follows the design of Windows 11 on every system. It knows
some things too little, which are added here:

- its sizes are pixels, so everything is multiplied by :func:`scale` on screens that
  Windows enlarges (125 %, 150 %, ...);
- its fonts only come with Windows 11, so those of :mod:`jobmarmot.fonts` are used;
- the title bar belongs to the system and stays light unless Windows is told;
- it has one blue and one grey. Its pictures are painted again with the colours of the
  palette chosen, see :mod:`jobmarmot.palettes`.

This module also draws what the windows share: the coloured bar of a section, the dots of
the statuses, the contour that tells whether everything is saved, and the star that turns.
"""

from __future__ import annotations

import functools
import math
import sys
import tkinter as tk
from pathlib import Path
from tkinter import font, ttk

import darkdetect
import sv_ttk
from PIL import Image, ImageDraw, ImageTk

from . import fonts, palettes
from .palettes import mix

#: Choices of the user, by the value kept in the settings.
CHOICES: dict[str, str] = {"system": "Comme le système", "light": "Claire", "dark": "Sombre"}

#: Names of the palettes, by the value kept in the settings.
PALETTES: dict[str, str] = {key: value["name"] for key, value in palettes.PALETTES.items()}

#: Colours used under another name than in :func:`jobmarmot.palettes.look`.
_ALSO = {"error": "bad-text", "warning": "warn-text", "text": "fg", "menu": "field"}

#: Hue of each status of an application, see :data:`jobmarmot.editor.STATUS_LABELS`.
STATUS_HUES: dict[str, str] = {"applied": "accent", "interview": "warn", "hired": "good",
                               "rejected": "bad", "withdrawn": "muted"}

#: Colours of the pictures of Sun Valley, (light, dark): paper, ink and accent.
_SUN_VALLEY = (((250, 250, 250), (28, 28, 28), (0, 95, 184)),
               ((28, 28, 28), (250, 250, 250), (87, 200, 255)))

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


def _look(widget: tk.Misc) -> dict[str, str]:
    return palettes.look(getattr(widget.winfo_toplevel()._root(), "_palette", palettes.DEFAULT),
                         is_dark(widget))


def colour(widget: tk.Misc, name: str) -> str:
    """A colour of :func:`jobmarmot.palettes.look` for the theme that is shown."""
    return _look(widget)[_ALSO.get(name, name)]


def _system_is_dark() -> bool:
    try:
        return darkdetect.theme() == "Dark"
    except Exception:  # noqa: BLE001 - a question to the desktop; without answer, light
        return False


def means_dark(choice: str) -> bool:
    """Whether a key of :data:`CHOICES` means a dark theme now; "system" asks the desktop."""
    return choice == "dark" or (choice != "light" and _system_is_dark())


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


# ── Pictures of Sun Valley ────────────────────────────────────────────

@functools.lru_cache(maxsize=None)
def _painted(palette: str, dark: bool) -> Image.Image:
    """The pictures of Sun Valley in the colours of a palette.

    Each pixel is a grey, the accent, or something between them at the edge of a shape. Its
    saturation gives the share of the accent, and the rest is a grey between paper and ink.
    """
    look, (paper, ink, accent) = palettes.look(palette, dark), _SUN_VALLEY[dark]
    name = f"spritesheet_{'dark' if dark else 'light'}.png"
    sheet = Image.open(Path(sv_ttk.__file__).with_name("theme") / name).convert("RGBA")
    if palette == palettes.DEFAULT:
        return sheet
    spread = max(accent) - min(accent)

    @functools.lru_cache(maxsize=None)
    def paint(r, g, b, a):
        share = min(1.0, (max(r, g, b) - min(r, g, b)) / spread)
        if share > 0.05 and r > b:
            return r, g, b, a  # the red of a field that is wrong
        grey = sum((r, g, b)) / 3
        if share < 1:
            grey = (grey - share * sum(accent) / 3) / (1 - share)
        place = (grey - paper[0]) / (ink[0] - paper[0])
        # Beyond the paper are the fields, which are lighter than it.
        new = mix(look["bg"], look["fg"], min(1.0, place)) if place >= 0 \
            else mix(look["bg"], look["field"], min(1.0, place * -44))
        new = mix(new, look["accent"], share)
        return int(new[1:3], 16), int(new[3:5], 16), int(new[5:7], 16), a
    pixels = sheet.load()
    for x in range(sheet.width):
        for y in range(sheet.height):
            pixels[x, y] = paint(*pixels[x, y])
    return sheet


def _sprites(root: tk.Tk, dark: bool) -> dict[str, tuple[str, tuple[int, int, int, int]]]:
    """Name of the picture in Tk and place in the sheet of every part of Sun Valley."""
    pictures = f"::ttk::theme::sv_{'dark' if dark else 'light'}::I"
    info = [str(x) for x in root.tk.splitlist(root.tk.getvar("::spriteinfo"))]
    places = {info[i]: tuple(map(int, info[i + 1:i + 5])) for i in range(0, len(info), 5)}
    return {name: (root.tk.eval(f"set {pictures}({name})"), place)
            for name, place in places.items()}


def _paint(root: tk.Tk, palette: str, dark: bool) -> None:
    """Give the pictures of Sun Valley the colours of a palette, where they are."""
    sheet = ImageTk.PhotoImage(_painted(palette, dark), master=root)
    for picture, (x, y, width, height) in _sprites(root, dark).values():
        root.tk.call(picture, "copy", str(sheet), "-from", x, y, x + width, y + height,
                     "-compositingrule", "set")


def _paint_sections(root: tk.Tk, palette: str, dark: bool) -> None:
    """Make a frame with a coloured bar at its left for every kind of section.

    The border of a frame is a picture whose edges are stretched, so the bar is painted once.
    """
    style, look, sprites = ttk.Style(root), palettes.look(palette, dark), _sprites(root, dark)
    kept = root.__dict__.setdefault("_bars", {})
    x, y, width, height = sprites["card"][1]
    card = _painted(palette, dark).crop((x, y, x + width, y + height))
    bar = px(root, 4)
    for name in palettes.SECTIONS:
        # The bar replaces the left edge; the rest of the card keeps its corners.
        picture = Image.new("RGBA", (width + bar, height))
        picture.paste(card, (bar, 0))
        ImageDraw.Draw(picture).rectangle((0, 3, bar + 1, height - 4), fill=look[name])
        frame, key = f"{name}.TLabelframe", (name, dark)
        if key in kept:
            kept[key].paste(picture)
        else:
            kept[key] = ImageTk.PhotoImage(picture, master=root)
            style.element_create(f"{name}.border", "image", kept[key], sticky="nsew",
                                 border=(bar + 5, 5, 5, 5), padding=4)
            style.layout(frame, [(f"{name}.border", {"sticky": "nsew"})])
        style.configure(frame, padding=(bar + px(root, 6), px(root, 6), px(root, 6), px(root, 6)))
        style.configure(f"{frame}.Label", font="FrameTitleFont", foreground=look[f"{name}-text"],
                        background=look[f"{name}-head"])


def _set_colours(root: tk.Tk, dark: bool) -> None:
    """Give Sun Valley the colours of the palette, in the variables where it keeps them."""
    name = f"::ttk::theme::sv_{'dark' if dark else 'light'}::colors"
    for key, value in (("-fg", "fg"), ("-bg", "bg"), ("-selbg", "accent"), ("-selfg", "on-accent"),
                       ("-accent", "accent")):
        root.tk.setvar(f"{name}({key})", colour(root, value))


def _set_styles(root: tk.Tk) -> None:
    """What Sun Valley sets once, when it is loaded, or not at all."""
    style = ttk.Style(root)
    body = font.nametofont("SunValleyBodyFont", root=root)
    text, accent, on_accent = (colour(root, n) for n in ("text", "accent", "on-accent"))
    style.configure("Treeview", rowheight=body.metrics("linespace") + px(root, 8),
                    background=colour(root, "bg"), foreground=text)
    style.map("Treeview", background=[("selected", colour(root, "selection"))],
              foreground=[("selected", text)])
    style.configure("Heading", foreground=colour(root, "link"), font="SunValleyCaptionFont")
    for name in ("TButton", "Toggle.TButton", "TEntry", "TCombobox", "TSpinbox"):
        style.configure(name, foreground=text)
    faint = mix(text, colour(root, "bg"), 0.55)
    pressed = mix(on_accent, accent, 0.25)
    style.configure("Accent.TButton", foreground=on_accent)
    style.map("Accent.TButton", foreground=[("pressed", pressed), ("disabled", faint)])
    style.map("Toggle.TButton", foreground=[
        ("selected", on_accent), ("pressed", pressed), ("disabled", faint)])
    style.map("TButton", foreground=[("disabled", faint)])
    style.configure("TNotebook.Tab", focuscolor=accent)
    style.map("TNotebook.Tab", foreground=[("selected", colour(root, "link"))])
    style.configure("TLabelframe.Label", font="FrameTitleFont", foreground=colour(root, "link"))
    # Sun Valley also writes the title inside the frame, where it shows between the widgets.
    style.layout("TLabelframe", [("Labelframe.border", {"sticky": "nsew"})])
    # Without a margin, what a frame holds covers its border.
    style.configure("TLabelframe", padding=px(root, 6))
    for name in ("good", "warn", "bad"):
        style.configure(f"{name}.TLabel", foreground=colour(root, f"{name}-text"))
    style.configure("Muted.TLabel", foreground=colour(root, "muted"))
    # A strip at the top of the window that announces something.
    style.configure("Notice.TFrame", background=colour(root, "soft"))
    style.configure("Notice.TLabel", background=colour(root, "soft"),
                    foreground=colour(root, "link"))


def apply(root: tk.Tk, choice: str = "system", palette: str = palettes.DEFAULT) -> None:
    """Show the application with a theme; can be repeated to change it.

    Parameters
    ----------
    root : tkinter.Tk
        The main window.
    choice : str, default "system"
        Key of :data:`CHOICES`; anything else counts as "system".
    palette : str, default "simple"
        Key of :data:`PALETTES`; anything else counts as the default.
    """
    dark = means_dark(choice)
    palette = palette if palette in PALETTES else palettes.DEFAULT
    sv_ttk.get_theme(root)  # loads the theme and its fonts
    _set_fonts(root)
    ttk.Style(root).theme_use(f"sun-valley-{'dark' if dark else 'light'}")
    root._palette = palette
    _set_colours(root, dark)
    _paint(root, palette, dark)
    _paint_sections(root, palette, dark)
    _set_styles(root)
    # The list a combobox opens is a plain Tk widget.
    root.option_add("*TCombobox*Listbox.font", "SunValleyBodyFont")
    root.option_add("*Menu.font", "SunValleyBodyFont")
    # In place of what Sun Valley does here: grey menus with white ticks, and nothing
    # at all on Windows. This is for the menus that are made later.
    root.bind_class("Menu", "<<ThemeChanged>>", lambda e: colour_menu(e.widget))
    # Colours the plain Tk widgets now. Sun Valley only does it once the event arrives, and
    # Tk sends none if the theme is the same and only the palette has changed.
    root.tk.call("configure_colors")
    # That gives the menus the new text but leaves their background, and on Windows they never
    # get the event above: they would be black on black.
    for menu in _menus(root):
        colour_menu(menu)
    for window in _windows(root):
        _colour_title_bar(window)
        window.event_generate("<<PaletteChanged>>")
    root.bind_class("Toplevel", "<Map>", lambda e: _colour_title_bar(e.widget))


def _menus(widget: tk.Misc) -> list[tk.Menu]:
    """Every menu of a window, without the copies that Tk makes of them."""
    found = [widget] if isinstance(widget, tk.Menu) else []
    for child in widget.children.values():
        found += _menus(child)
    return found


def _windows(root: tk.Tk) -> list[tk.Misc]:
    return [root, *(w for w in root.winfo_children() if isinstance(w, tk.Toplevel))]


# ── What the windows share ────────────────────────────────────────────

def section(parent: tk.Misc, title: str, kind: str) -> ttk.LabelFrame:
    """A frame with a title and a bar in the colour of a kind of section.

    Parameters
    ----------
    parent : tkinter.Misc
        The widget that holds the frame.
    title : str
        Title, in the language of the user.
    kind : str
        One of :data:`jobmarmot.palettes.SECTIONS`.
    """
    return ttk.LabelFrame(parent, text=f" {title} ", style=f"{kind}.TLabelframe")


def on_change(widget: tk.Misc, call) -> None:
    """Run *call* each time the palette or the theme changes, as long as the widget exists.

    Tk only sends the event to the windows, so the binding is made on the window.
    """
    window = widget.winfo_toplevel()
    window.bind("<<PaletteChanged>>",
                lambda e: call() if e.widget is window and widget.winfo_exists() else None, add="+")


def dot(root: tk.Misc, name: str) -> ImageTk.PhotoImage:
    """A round dot in one of the colours, for a button. It follows the palette by itself."""
    top = root._root()
    dots = top.__dict__.setdefault("_dots", {})

    def paint(name):
        size = px(top, 10)
        big = Image.new("RGBA", (size * 4, size * 4))
        ImageDraw.Draw(big).ellipse((2, 2, size * 4 - 3, size * 4 - 3), fill=colour(top, name))
        return big.resize((size, size), Image.Resampling.LANCZOS)
    if not dots:
        on_change(top, lambda: [image.paste(paint(n)) for n, image in dots.items()])
    if name not in dots:
        dots[name] = ImageTk.PhotoImage(paint(name), master=top)
    return dots[name]


def tag_sections(text: tk.Text) -> None:
    """Prepare the tags that colour the sections of a description in a text widget.

    The tag ``head-<kind>`` is for a heading and ``body-<kind>`` for the lines below it, where
    the kind is one of :data:`jobmarmot.palettes.SECTIONS` or
    :data:`jobmarmot.palettes.MEANINGS`, or "" for any other section.
    """
    def paint():
        look = _look(text)
        for kind in ("", *palettes.SECTIONS, *palettes.MEANINGS):
            head = look[f"{kind}-head"] if kind else look["soft"]
            text.tag_configure(f"head-{kind}", font="SunValleyBodyStrongFont", background=head,
                               foreground=look[f"{kind}-text"] if kind else look["link"],
                               lmargin1=px(text, 8), lmargin2=px(text, 8),
                               lmargincolor=look[kind or "line"])
            if kind:
                body = look[f"{kind}-body"]
                text.tag_configure(f"body-{kind}", background=body, lmargincolor=body)
                text.tag_configure(f"mark-{kind}", foreground=look[f"{kind}-text"])
        text.tag_configure("mark-", foreground=look["link"])
        text.tag_configure("found", background=look["found"], foreground=look["fg"])
        text.tag_raise("found")
        # Sun Valley gives a text the colour of the window; as a field it stands out.
        text.configure(background=look["field"], foreground=look["fg"])
        text.tag_raise("sel")
    paint()
    on_change(text, paint)


def typed(widget: tk.Misc) -> list:
    """What the user can change in a widget and all it holds, to compare it later."""
    out: list = []
    if isinstance(widget, (ttk.Entry, tk.Entry)):  # a combobox is an entry too
        out.append(widget.get())
    elif isinstance(widget, tk.Text):
        out.append(widget.get("1.0", "end-1c"))
    elif isinstance(widget, (ttk.Checkbutton, ttk.Radiobutton)):
        out.append(widget.instate(["selected"]))
    elif isinstance(widget, ttk.Treeview):
        out.append([widget.item(row, "values") for row in widget.get_children()])
    for child in widget.winfo_children():
        out.extend(typed(child))
    return out


def cancel(widget: tk.Misc, *jobs: str | None) -> None:
    """Forget calls planned with ``after``, before the widget is destroyed.

    Tk would still run them, and show an error since what they call is gone.
    """
    for job in jobs:
        if job:
            widget.after_cancel(job)


class Contour:
    """A coloured line around a window: red while something is not saved, then green.

    Parameters
    ----------
    window : tkinter.Tk or tkinter.Toplevel
        The window.
    """

    def __init__(self, window: tk.Misc):
        self.window, self.state = window, ""
        self._paint()
        on_change(window, self._paint)

    def show(self, saved: bool) -> bool:
        """Show whether all is saved. Returns whether that is a change.

        Nothing is shown before there was something to save.
        """
        state = "good" if saved else "bad"
        if state == self.state or (saved and not self.state):
            return False
        self.state = state
        self._paint()
        return True

    def _paint(self):
        # The line is always there, so that the content does not move.
        shown = colour(self.window, self.state or "bg")
        self.window.configure(highlightthickness=px(self.window, 3), highlightbackground=shown,
                              highlightcolor=shown)


class Star(tk.Label):
    """A star on its orbit, which turns while something is being done; invisible otherwise.

    It is the one of ChemCogitopia: one turn in 2.4 seconds on a thin ring.

    Parameters
    ----------
    parent : tkinter.Misc
        The widget that holds it.
    size : int, default 20
        Width at 96 dots per inch.
    """

    STEPS = 48

    def __init__(self, parent: tk.Misc, size: int = 20):
        super().__init__(parent, borderwidth=0, highlightthickness=0)
        self.size = px(self, size)
        self._frames: list[ImageTk.PhotoImage] = []
        self._empty = ImageTk.PhotoImage(Image.new("RGBA", (self.size, self.size)), master=self)
        self._step, self._job = 0, None
        self.configure(image=self._empty)
        on_change(self, self._forget_frames)

    @property
    def turning(self) -> bool:
        """Whether the star is shown."""
        return self._job is not None

    def turn(self, wanted: bool) -> None:
        """Start or stop."""
        if wanted and not self.turning:
            self._next()
        elif not wanted and self.turning:
            self.after_cancel(self._job)
            self._job = None
            self.configure(image=self._empty)

    def _forget_frames(self):
        """Draw the star anew in the next colours."""
        # The picture shown goes with the frames. Without another in its place, Tk refuses any
        # change of the label, and stops recolouring the windows when it comes to it.
        self.configure(image=self._empty)
        self._frames.clear()

    def _next(self):
        if not self._frames:
            self._frames.extend(self._draw())
        self._step = (self._step + 1) % self.STEPS
        self.configure(image=self._frames[self._step], background=self.master_colour())
        self._job = self.after(2400 // self.STEPS, self._next)

    def master_colour(self) -> str:
        """The colour behind the star."""
        return self.master.cget("background") if isinstance(self.master, tk.Text) \
            else colour(self, "bg")

    def _draw(self) -> list[ImageTk.PhotoImage]:
        """Every position. Drawn four times too large, since Tk has no smooth edges."""
        big, centre = self.size * 4, self.size * 2
        radius = big * 0.36
        ring = (*Image.new("RGB", (1, 1), colour(self, "accent")).getpixel((0, 0)), 130)
        # A circle for each colour, from the glow to the white centre.
        light = [(0.17, (206, 175, 69, 50)), (0.13, (206, 175, 69, 110)),
                 (0.09, (206, 175, 69, 255)), (0.045, (255, 246, 214, 255))]
        out = []
        for step in range(self.STEPS):
            angle = 2 * math.pi * step / self.STEPS
            x, y = centre + radius * math.sin(angle), centre - radius * math.cos(angle)
            picture = Image.new("RGBA", (big, big))
            ImageDraw.Draw(picture).ellipse(
                (centre - radius, centre - radius, centre + radius, centre + radius),
                outline=ring, width=4)
            for part, fill in light:
                layer = Image.new("RGBA", (big, big))
                r = big * part
                ImageDraw.Draw(layer).ellipse((x - r, y - r, x + r, y + r), fill=fill)
                picture = Image.alpha_composite(picture, layer)
            out.append(ImageTk.PhotoImage(
                picture.resize((self.size, self.size), Image.Resampling.LANCZOS), master=self))
        return out

    def destroy(self):
        """Stop before the widget is gone."""
        self.turn(False)
        super().destroy()
