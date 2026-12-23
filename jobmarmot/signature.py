"""
The user's signature: from a drawing or a photo to its place on a page.

The picture is kept as ``signature.png`` in the user's configuration folder,
on this computer only. It is never sent to the extension or to a database.

Positions on a page are given as the reader sees them, in points from the
top left corner, because many forms (716.007 among them) are portrait pages
shown turned by 90°. :func:`stamp` does the conversion.
"""

from __future__ import annotations

import os
from io import BytesIO
from pathlib import Path

from .config import config_dir
from .i18n import tr

#: Longest side of the stored picture, in pixels. At the 6 cm a signature
#: takes on a form this is about 500 dpi.
MAX_SIDE = 1200

#: Brightness (0 to 255) from which a photographed pixel counts as paper.
PAPER = 200


def signature_path() -> Path:
    """Where the signature is kept, whether it exists or not."""
    return config_dir() / "signature.png"


def _store(img) -> Path:
    """Crop a picture with transparency to its ink and save it."""
    box = img.getchannel("A").getbbox()
    if box is None:
        raise ValueError(tr("L'image est vide."))
    img = img.crop(box)
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    path = signature_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    img.save(tmp, format="PNG")
    os.chmod(tmp, 0o600)  # readable by the user only; no effect on Windows
    os.replace(tmp, path)
    return path


def from_picture(file: Path) -> Path:
    """Store a photo or scan of a signature, without its paper background.

    Parameters
    ----------
    file : pathlib.Path
        Any picture Pillow can read. A picture that already has transparent
        parts keeps them.

    Returns
    -------
    pathlib.Path
        The stored signature.

    Raises
    ------
    ValueError
        If the file is not a picture or holds no ink.
    """
    from PIL import Image, ImageOps, UnidentifiedImageError
    try:
        img = ImageOps.exif_transpose(Image.open(file))
        img.load()
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError(tr("Image illisible: {name}").format(name=Path(file).name)) from exc
    rgba = img.convert("RGBA")
    if rgba.getchannel("A").getextrema()[0] < 250:
        return _store(rgba)
    # Stretch the contrast first: paper photographed indoors is grey. Then
    # the darker a pixel, the more opaque it is, which keeps smooth edges.
    grey = ImageOps.autocontrast(rgba.convert("L"), cutoff=1)
    if grey.getextrema()[0] >= PAPER:
        raise ValueError(tr("Aucun trait trouvé dans l'image."))
    rgba.putalpha(grey.point(lambda v: 0 if v >= PAPER else min(255, (PAPER - v) * 2)))
    return _store(rgba)


def from_strokes(strokes: list[list[tuple[float, float]]], width: float = 3.0) -> Path:
    """Store a signature drawn in the window.

    Parameters
    ----------
    strokes : list of list of (float, float)
        Points of each line, in pixels of the drawing area.
    width : float, default 3.0
        Thickness of the pen, in the same pixels.

    Raises
    ------
    ValueError
        If nothing was drawn.
    """
    from PIL import Image, ImageDraw
    points = [p for s in strokes for p in s]
    if len(points) < 2:
        raise ValueError(tr("Signez dans le cadre."))
    # Drawn four times larger, then reduced: Pillow draws hard edges.
    k, pad = 4, width * 2
    left, top = min(x for x, _ in points) - pad, min(y for _, y in points) - pad
    size = (int((max(x for x, _ in points) + pad - left) * k),
            int((max(y for _, y in points) + pad - top) * k))
    alpha = Image.new("L", size, 0)
    pen, r = ImageDraw.Draw(alpha), width * k / 2
    for stroke in strokes:
        dots = [((x - left) * k, (y - top) * k) for x, y in stroke]
        pen.line(dots, fill=255, width=int(width * k), joint="curve")
        for x, y in dots:  # round ends, and single dots
            pen.ellipse((x - r, y - r, x + r, y + r), fill=255)
    img = Image.new("RGBA", size, (20, 30, 90, 255))  # the blue of a ball pen
    img.putalpha(alpha)
    return _store(img.resize((max(1, size[0] // 2), max(1, size[1] // 2))))


def stamp(page, box: tuple[float, float, float, float], picture: Path | None = None) -> None:
    """Draw the signature on a page of a pypdf writer.

    Parameters
    ----------
    page : pypdf.PageObject
        Page of a :class:`pypdf.PdfWriter`; changed in place.
    box : tuple of float
        Left, top, right and bottom of the free space, as the reader sees the
        page, in points from its top left corner. The picture keeps its
        proportions, on the bottom left of that space.
    picture : pathlib.Path, optional
        The stored signature when None.
    """
    from PIL import Image
    from pypdf import PdfReader
    from reportlab.pdfgen.canvas import Canvas

    picture = picture or signature_path()
    with Image.open(picture) as img:
        ratio = img.width / img.height
    left, top, right, bottom = box
    width = min(right - left, (bottom - top) * ratio)
    height = width / ratio

    media = page.mediabox
    w, h = float(media.width), float(media.height)
    turn = (page.get("/Rotate") or 0) % 360
    # Corner of the picture and direction of its base line on the page as
    # stored, before the viewer turns it.
    x, y, angle = {
        0: (left, h - bottom, 0),
        90: (bottom, left, 90),
        180: (w - left, bottom, 180),
        270: (w - bottom, h - left, -90),
    }[turn]
    buf = BytesIO()
    canvas = Canvas(buf, pagesize=(w, h))
    canvas.translate(x + float(media.left), y + float(media.bottom))
    canvas.rotate(angle)
    canvas.drawImage(str(picture), 0, 0, width, height, mask="auto")
    canvas.save()
    buf.seek(0)
    page.merge_page(PdfReader(buf).pages[0])
