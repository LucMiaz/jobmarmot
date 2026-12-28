"""The PDFs: official form, plain list, the user's own forms and the signature.

The forms are generated here, with invented applications. The official form in
another language is the French one with other field names and states, since its
German and Italian versions are not part of the repository.
"""

import datetime as dt
import io
from pathlib import Path

import pytest
from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject, TextStringObject

from jobmarmot import documents, form, pdfforms, signature
from jobmarmot.models import Application

MONTH = "2026-12"
#: The official form holds one picture of its own.
BARCODE = 1
ME = {"name": "Exemple Marie", "avs": "756.0000.0000.00"}


@pytest.fixture
def apps():
    """Sixteen applications: more than the 14 rows of the official form."""
    kinds = [("plein temps", "100", "électronique", "en suspens", ""),
             ("temps partiel", "60", "téléphone", "négatif", "Poste repourvu")]
    return [Application(dt.date(2026, 12, 1 + i), f"Muster {i} AG", "Beispielweg 3, 7000 Chur",
                        "Frau Beispiel", "026 000 00 00", f"Poste {i}", *kinds[i % 2][:2], "non",
                        *kinds[i % 2][2:], description="Texte de l'annonce.") for i in range(16)]


@pytest.fixture
def foreign(tmp_path):
    """A form as an office abroad could publish it: useless names, a table."""
    from reportlab.pdfgen.canvas import Canvas
    path = tmp_path / "record.pdf"
    c = Canvas(str(path), pagesize=(595, 842))
    c.setFont("Helvetica", 9)

    def text(name, x, y, width, label="", label_x=0):
        if label:
            c.drawString(label_x or x, y + 4, label)
        c.acroForm.textfield(name=name, x=x, y=y, width=width, height=16, fontSize=8)

    text("a", 160, 770, 200, "Full name:", 40)
    text("b", 160, 750, 200, "Month:", 40)
    heads = [("Date", 40, 60), ("Employer", 102, 120), ("Job title", 224, 200), ("Outcome", 428, 110)]
    for head, x, _ in heads:
        c.drawString(x, 700, head)
    number = 0
    for row in range(10):
        for _, x, width in heads:
            number += 1
            text(f"Text{number}", x, 676 - row * 20, width)
    text("s", 160, 430, 180, "Signature", 40)
    c.save()
    return path


def fields(path):
    """Values written into a PDF, without the empty ones."""
    found = PdfReader(path).get_fields() or {}
    return {n: str(f["/V"]) for n, f in found.items() if f.get("/V") not in (None, "", "/Off")}


def printed(path):
    """The text of the pages, without that of the fields."""
    return "".join(p.extract_text() for p in PdfReader(path).pages)


def pictures(path):
    """Number of images on the pages of a PDF."""
    return sum(len(p.images) for p in PdfReader(path).pages)


def test_official_form_is_split_and_signed(apps, tmp_path):
    signature.from_strokes([[(0, 0), (120, 60), (240, 10)]])
    files = documents.generate(documents.Document("orp", "fr"), apps, ME, MONTH, tmp_path, False, True)
    assert len(files) == 2
    assert pictures(files[0]) == BARCODE + 1
    assert "Muster 0 AG" in printed(files[0]) and "Muster 15 AG" in printed(files[1])


def test_nothing_is_signed_without_being_asked(apps, tmp_path):
    signature.from_strokes([[(0, 0), (120, 60)]])
    files = documents.generate(documents.Document("orp", "fr"), apps, ME, MONTH, tmp_path)
    assert [pictures(f) for f in files] == [BARCODE, BARCODE]


def test_missing_signature_is_an_error(apps, tmp_path):
    with pytest.raises(FileNotFoundError):
        documents.generate(documents.Document("list", "fr"), apps, ME, MONTH, tmp_path, True, True)


def test_official_form_in_another_language(apps, tmp_path):
    """Fields are found by position, so their names may differ."""
    german = documents.Document("orp", "de")
    with pytest.raises(FileNotFoundError):
        documents.generate(german, apps, ME, MONTH, tmp_path)
    w = PdfWriter(clone_from=str(form.find_template()))
    for i, page in enumerate(w.pages):
        for j, annot in enumerate(page["/Annots"]):
            annot = annot.get_object()
            annot[NameObject("/T")] = TextStringObject(f"Feld{i}_{j}")
            if annot.get("/FT") == "/Btn":
                states = annot["/AP"]["/N"]
                states[NameObject("/On")] = states["/Ja"]
                del states["/Ja"]
    source = tmp_path / "de.pdf"
    w.write(str(source))
    form.add_official("de", source)
    files = documents.generate(german, apps, ME, MONTH, tmp_path / "out", False,
                               editable=True)
    filled = fields(files[0])
    assert "Dezember 2026" in filled.values()
    assert "/On" in filled.values()


def test_a_different_pdf_is_not_taken_for_the_official_one(foreign):
    with pytest.raises(ValueError):
        form.add_official("it", foreign)
    assert form.official_form("it") is None


@pytest.mark.parametrize("lang, title", [("fr", "décembre"), ("de", "Dezember"),
                                         ("it", "dicembre"), ("en", "December")])
def test_plain_list(apps, tmp_path, lang, title):
    [file] = documents.generate(documents.Document("list", lang), apps, ME, MONTH, tmp_path)
    text = " ".join(p.extract_text() for p in PdfReader(file).pages)
    assert title in text and "Muster 15 AG" in text and "Texte de l'annonce." in text


def test_own_form(apps, foreign, tmp_path):
    groups = pdfforms.read_groups(foreign)
    entries = [pdfforms.suggest(g).entry for g in groups]
    assert entries == ["name", "month_year", "row:date", "row:company", "row:title",
                       "row:result", "signature"]
    assert [len(g.fields) for g in groups] == [1, 1, 10, 10, 10, 10, 1]
    own = pdfforms.confirm(foreign, "Record", groups, entries, "en", "%d/%m/%Y")
    assert own.rows == 10
    assert pdfforms.entries_of(pdfforms.saved_forms()[0], groups) == entries

    signature.from_strokes([[(0, 0), (120, 60)]])
    document = documents.Document("custom", "Record")
    assert document in documents.available()
    files = documents.generate(document, apps, ME, MONTH, tmp_path / "out", False, True,
                               editable=True)
    assert len(files) == 2 and pictures(files[0]) == 1
    filled = fields(files[0])
    assert filled["a"] == ME["name"] and filled["Text1"] == "01/12/2026"
    assert filled["Text2"] == "Muster 0 AG" and filled["Text6"] == "Muster 1 AG"

    # Without the fields, the same values are printed, and the signature stays.
    files = documents.generate(document, apps, ME, MONTH, tmp_path / "flat", False, True)
    assert not fields(files[0]) and pictures(files[0]) == 1
    for value in ("Employer", ME["name"], "01/12/2026", "Muster 0 AG"):
        assert value in printed(files[0])

    pdfforms.delete(own)
    assert document not in documents.available()
    assert foreign.exists()  # the user's file stays


def test_pdf_without_fields_is_refused(tmp_path):
    from reportlab.pdfgen.canvas import Canvas
    path = tmp_path / "scan.pdf"
    c = Canvas(str(path))
    c.drawString(50, 700, "Name:")
    c.save()
    with pytest.raises(ValueError):
        pdfforms.read_groups(path)


def test_form_without_any_entry_is_refused(foreign):
    groups = pdfforms.read_groups(foreign)
    with pytest.raises(ValueError):
        pdfforms.confirm(foreign, "Empty", groups, [""] * len(groups), "fr", "%d.%m.%Y")


def test_title_of_a_form_cannot_leave_the_folder(foreign):
    groups = pdfforms.read_groups(foreign)
    own = pdfforms.confirm(foreign, "../../x: y?", groups,
                           [pdfforms.suggest(g).entry for g in groups], "fr", "%d.%m.%Y")
    assert own.path.resolve().parent == pdfforms.forms_dir().resolve()
    assert own.path.exists()


def test_paper_of_a_photographed_signature_becomes_transparent(tmp_path):
    from PIL import Image, ImageDraw
    photo = Image.new("RGB", (800, 400), (238, 236, 230))
    ImageDraw.Draw(photo).line([(200, 250), (400, 120), (600, 260)], fill=(20, 20, 90), width=8)
    buffer = tmp_path / "photo.jpg"
    photo.save(buffer)
    signature.from_picture(buffer)
    stored = Image.open(signature.signature_path())
    assert stored.mode == "RGBA" and stored.getpixel((0, 0))[3] == 0
    assert stored.width < 500  # the empty paper around it is cut off


def test_empty_signature_is_refused(tmp_path):
    from PIL import Image
    with pytest.raises(ValueError):
        signature.from_strokes([])
    Image.new("RGB", (50, 50), "white").save(tmp_path / "white.png")
    with pytest.raises(ValueError):
        signature.from_picture(tmp_path / "white.png")
    (tmp_path / "text.png").write_bytes(io.BytesIO(b"not a picture").read())
    with pytest.raises((ValueError, OSError)):
        signature.from_picture(Path(tmp_path / "text.png"))


def test_documents_of_a_month_are_found(tmp_path):
    for name in ("ORP_preuves_2026-12.pdf", "ORP_preuves_2026-12_2.pdf", "ORP_preuves_2026-11.pdf",
                 "Notes 2026-12.pdf", "ORP_preuves_2026-12.docx"):
        (tmp_path / name).touch()
    assert [p.name for p in documents.existing(tmp_path, "2026-12")] == [
        "ORP_preuves_2026-12.pdf", "ORP_preuves_2026-12_2.pdf"]
    assert documents.existing(tmp_path, "") == documents.existing(tmp_path / "x", "2026-12") == []
