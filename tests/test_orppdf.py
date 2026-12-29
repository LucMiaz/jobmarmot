"""The PDF an ORP sends for a month: recognised by its layout, and filled without a change.

The PDF is generated here with an invented person and barcode. Its headings are where the
Word file of the ORP puts them.
"""

import datetime as dt

import pytest
from pypdf import PdfReader

from jobmarmot import cells, documents, form, orppdf
from jobmarmot.models import Application

ME = {"name": "Exemple Marie", "avs": "756.1234.5678.97"}
ORP = documents.Document("orp", "fr")


def received(path, month="décembre 2026", code="*ARB-00000001*", shift=0):
    """Write a PDF like the one of an ORP; *shift* moves its table to the right."""
    from reportlab.pdfgen.canvas import Canvas
    c = Canvas(str(path), pagesize=orppdf.PAGE)
    height = orppdf.PAGE[1]
    c.drawString(48.6, height - 102.3, "Nom et prénom")
    c.drawString(48.6, height - 118.7, "PERSONNE IMPRIMÉE")
    c.drawString(590, height - 118.7, month)
    c.drawString(680.7 + shift, height - 206.2, "Motif")
    c.drawString(486, 52, code)
    c.showPage()
    c.drawString(680.7 + shift, height - 113.4, "Motif")
    c.save()
    return path


@pytest.fixture
def apps():
    """Sixteen applications in December: more than the 14 rows of the form."""
    return [Application(dt.date(2026, 12, 1 + i), f"Muster {i} AG", "7000 Chur", "", "", f"Poste {i}",
                        "plein temps", "100", "non", "électronique", "en suspens", "",
                        description="Texte") for i in range(16)]


def test_the_pdf_of_the_month_is_filled_as_it_is(apps, tmp_path):
    source = received(tmp_path / "a.pdf")
    assert orppdf.add(source) == "2026-12"
    files = documents.generate(ORP, apps, ME, "2026-12", tmp_path / "out", False)
    assert len(files) == 2
    first, second = ("".join(p.extract_text() for p in PdfReader(f).pages) for f in files)
    for text in (first, second):
        assert "*ARB-00000001*" in text and "PERSONNE IMPRIMÉE" in text
        assert ME["name"] not in text  # printed by the ORP already
    assert "Muster 0 AG" in first and "Muster 13 AG" in first and "Muster 14 AG" in second


def test_a_barcode_is_never_used_for_another_month(apps, tmp_path):
    """January has no applications here; December must not take its PDF."""
    assert orppdf.add(received(tmp_path / "b.pdf", "janvier 2027")) == "2027-01"
    assert orppdf.any_kept()
    [first, _] = documents.generate(ORP, apps, ME, "2026-12", tmp_path / "out", False)
    text = PdfReader(first).pages[0].extract_text()
    assert "ARB" not in text and "décembre 2026" in text


def test_another_layout_is_refused(tmp_path):
    """Text would land in the wrong boxes."""
    for source in (received(tmp_path / "c.pdf", shift=10), form.find_template(),
                   received(tmp_path / "d.pdf", month="")):
        with pytest.raises(ValueError):
            orppdf.add(source)
    assert not orppdf.any_kept()


def test_fields_are_removed_unless_asked(apps, tmp_path):
    """Firefox draws the fields that are left in its own way."""
    [first, _] = documents.generate(ORP, apps, ME, "2026-12", tmp_path / "a", False)
    reader = PdfReader(first)
    assert not reader.get_fields() and not any(p.get("/Annots") for p in reader.pages)
    text = reader.pages[0].extract_text()
    assert ME["name"] in text and "décembre 2026" in text and "Muster 0 AG" in text
    assert "Assurance-chômage" in text  # the form itself is still there
    [first, _] = documents.generate(ORP, apps, ME, "2026-12", tmp_path / "b", False, editable=True)
    assert PdfReader(first).get_fields()["Mois et année"]["/V"] == "décembre 2026"


@pytest.mark.parametrize("editable", [False, True])
def test_avs_number_is_printed_in_one_piece(apps, tmp_path, editable):
    """As on the PDF of an ORP, and never a field that somebody could change."""
    person = {**ME, "avs": "7561234567897"}
    [first, _] = documents.generate(ORP, apps, person, "2026-12", tmp_path, False,
                                    editable=editable)
    reader = PdfReader(first)
    assert ME["avs"] in reader.pages[0].extract_text()
    fields = reader.get_fields() or {}
    assert "No AVS" not in fields and ("Date" in fields) == editable
    if editable:
        assert not reader.trailer["/Root"]["/AcroForm"].get("/NeedAppearances")


def test_avs_number_can_be_left_out(apps, tmp_path):
    """Its box is empty, and can be filled if the fields are kept."""
    person = {**ME, "avs": ""}
    [first, _] = documents.generate(ORP, apps, person, "2026-12", tmp_path / "a", False)
    assert "756" not in PdfReader(first).pages[0].extract_text()
    [first, _] = documents.generate(ORP, apps, person, "2026-12", tmp_path / "b", False,
                                    editable=True)
    assert not PdfReader(first).get_fields()["No AVS"].get("/V")


def test_a_long_text_stays_in_its_box():
    """The first line is kept, in the smallest size, and nothing is drawn outside."""
    from io import BytesIO

    from reportlab.pdfgen.canvas import Canvas
    canvas = Canvas(BytesIO())
    drawn = []
    canvas.drawString = lambda x, y, line: drawn.append((y, line))
    cells.text(canvas, (0, 0, 100, 30), "mot " * 200, 9, wrap=True)
    assert drawn[0][1].startswith("mot") and all(0 < y < 30 for y, _ in drawn)
