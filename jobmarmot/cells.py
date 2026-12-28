"""
Text, digits and crosses drawn into the boxes of a form.

A PDF field only holds a value; what is seen is drawn by the PDF reader or by the program
that filled the field. Readers do not agree, and some versions of pypdf put all the digits of a
number on top of each other. The values are therefore drawn here, always in the same way.

Boxes are left, bottom, right and top in points, with the origin at the bottom left, as in
reportlab.
"""

from __future__ import annotations

from . import fonts

#: Smallest font size used to make a long text fit, in points.
SMALLEST = 5.0

#: Height of a line, as a share of the font size.
LEADING = 1.15

#: Height of a digit or capital letter of Helvetica, as a share of the font size.
CAPITAL = 0.72

#: Free space between the text and the edges of its box, in points.
MARGIN = 3.0

Box = tuple[float, float, float, float]


def font_for(value: str) -> str:
    """Helvetica, as the forms are printed in Arial, or Inter for letters it lacks.

    Examples
    --------
    >>> font_for("décembre 2026")
    'Helvetica'
    """
    try:
        value.encode("cp1252")
        return "Helvetica"
    except UnicodeEncodeError:
        return fonts.register_for_pdf().body


def text(canvas, box: Box, value: str, size: float, wrap: bool = False) -> None:
    """Write a text, made smaller if it does not fit.

    Parameters
    ----------
    canvas : reportlab.pdfgen.canvas.Canvas
        Page to draw on.
    box : tuple of float
        Place of the text, which is centred between top and bottom.
    value : str
        The text.
    size : float
        Font size wanted, in points; at least :data:`SMALLEST` is used.
    wrap : bool, default False
        Whether the text may take several lines.
    """
    from reportlab.lib.utils import simpleSplit
    from reportlab.pdfbase.pdfmetrics import stringWidth
    left, bottom, right, top = box
    font, width = font_for(value), right - left - 2 * MARGIN
    while True:
        lines = simpleSplit(value, font, size, width) if wrap else [" ".join(value.split())]
        fits = len(lines) * size * LEADING <= top - bottom - 2 and all(
            stringWidth(line, font, size) <= width for line in lines)
        if fits or size <= SMALLEST:
            break
        size = max(SMALLEST, size - 0.25)
    # A text too long even in the smallest size loses its end, not its first line.
    lines = lines[:max(1, int((top - bottom - 2) / (size * LEADING)))]
    canvas.saveState()
    edge = canvas.beginPath()
    edge.rect(left, bottom, right - left, top - bottom)
    canvas.clipPath(edge, stroke=0)
    canvas.setFont(font, size)
    height = (len(lines) - 1) * size * LEADING + size * CAPITAL
    y = (top + bottom + height) / 2 - size * CAPITAL
    for line in lines:
        canvas.drawString(left + MARGIN, y, line)
        y -= size * LEADING
    canvas.restoreState()


def digits(canvas, box: Box, value: str, cells: int, size: float) -> None:
    """Write one character in the middle of each cell.

    Parameters
    ----------
    canvas : reportlab.pdfgen.canvas.Canvas
        Page to draw on.
    box : tuple of float
        All the cells together, which are equally wide.
    value : str
        The characters; those beyond the last cell are left out.
    cells : int
        Number of cells.
    size : float
        Font size, in points.
    """
    left, bottom, right, top = box
    canvas.setFont(font_for(value), size)
    for i, character in enumerate(value[:cells]):
        canvas.drawCentredString(left + (i + 0.5) * (right - left) / cells,
                                 (top + bottom - size * CAPITAL) / 2, character)


def cross(canvas, box: Box, size: float = 9) -> None:
    """Draw a cross of *size* points in the middle of a box."""
    left, bottom, right, top = box
    x, y, half = (left + right) / 2, (bottom + top) / 2, size / 2
    canvas.setLineWidth(1)
    canvas.line(x - half, y - half, x + half, y + half)
    canvas.line(x - half, y + half, x + half, y - half)
