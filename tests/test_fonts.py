"""Inter is found without being installed, and Georgia or a relative serves the titles.

The windows on macOS use the font of the system for the text.
"""

import datetime as dt
import io
import sys
from tkinter import font

import pytest
from pypdf import PdfReader

from jobmarmot import fonts, form
from jobmarmot.models import Application


def test_pdf_pages_use_the_fonts():
    pages = form.build_annex([Application(
        date=dt.date(2026, 11, 3), company="Exemple SA", title="Libraire",
        description="Œuvres, « ž », 5 €")], "2026-11", {"name": "Marie Exemple"})
    reader = PdfReader(io.BytesIO(pages))
    names = " ".join(str(f.get_object()["/BaseFont"])
                     for f in reader.pages[0]["/Resources"]["/Font"].values())
    assert "Inter-Regular" in names
    text = reader.pages[0].extract_text()
    assert "Œuvres, « ž », 5 €" in text


def test_a_missing_file_does_not_prevent_the_pdf(monkeypatch, tmp_path):
    monkeypatch.setattr(fonts, "FOLDER", tmp_path)
    monkeypatch.setattr(fonts, "GEORGIA_BOLD", ())
    assert fonts.register_for_pdf() == ("Helvetica", "Helvetica-Bold", "Helvetica-Bold")


def test_windows_use_the_fonts(home, monkeypatch):
    gui = pytest.importorskip("jobmarmot.gui")
    from jobmarmot import config, update
    monkeypatch.setattr(update, "latest", lambda: None)
    config.save_config({"xlsx": str(home / "a.xlsx"), "daily_search": False})
    try:
        app = gui.App()
    except gui.tk.TclError:
        pytest.skip("no display")
    try:
        if app.tk.call("tk", "windowingsystem") == "x11" and \
                app.tk.call("tk::pkgconfig", "get", "fontsystem") != "xft":
            pytest.skip("this Tk only knows the fonts of the X server")
        expected = "Inter" if sys.platform != "darwin" else \
            font.nametofont("TkDefaultFont", root=app).actual("family")
        assert font.nametofont("SunValleyBodyFont", root=app).actual("family") == expected
        assert font.nametofont("SunValleyBodyStrongFont", root=app).actual("weight") == "bold"
        title = font.nametofont("SunValleySubtitleFont", root=app).actual("family")
        assert title == fonts.families(app)[1]
    finally:
        app.destroy()
