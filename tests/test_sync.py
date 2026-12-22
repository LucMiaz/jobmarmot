"""Records reach the workbook, and the user's own edits survive."""

import datetime as dt

import pytest
from openpyxl import load_workbook

from jobmarmot import form, workbook
from jobmarmot.models import SHEET_APPS, Application
from jobmarmot.storage.sql import SQLiteStore
from jobmarmot.sync import SHEET_STATE, sync_store


@pytest.fixture
def store(tmp_path):
    with SQLiteStore(tmp_path / "db.sqlite3") as s:
        yield s


@pytest.fixture
def xlsx(tmp_path):
    path = tmp_path / "Recherches.xlsx"
    workbook.create_workbook(path, with_example=False)
    return path


def rows(path):
    return workbook.load_workbook_data(path)[0]


def edit(path, header, value, row=2):
    """Change a cell as the user does in Excel."""
    wb = load_workbook(path)
    ws = wb[SHEET_APPS]
    col = next(c.column for c in ws[1] if c.value == header)
    ws.cell(row=row, column=col).value = value
    wb.save(path)


def test_new_record_becomes_a_row(store, xlsx, record):
    store.upsert(record)
    report = sync_store(xlsx, store)
    assert (report.added, report.updated, report.waiting) == (1, 0, 0)
    (app,) = rows(xlsx)
    assert (app.date, app.company, app.ref) == (dt.date(2026, 12, 4), "Exemple SA", "JRQ$540-12345")
    assert load_workbook(xlsx)[SHEET_STATE].sheet_state == "hidden"


def test_second_run_changes_nothing(store, xlsx, record):
    store.upsert(record)
    sync_store(xlsx, store)
    before = xlsx.stat().st_mtime_ns
    report = sync_store(xlsx, store)
    assert (report.added, report.updated, report.messages) == (0, 0, [])
    assert xlsx.stat().st_mtime_ns == before


def test_post_not_applied_to_stays_out(store, xlsx, record):
    store.upsert({**record, "status": "saved", "date_applied": ""})
    report = sync_store(xlsx, store)
    assert (report.added, report.waiting) == (0, 1)
    store.upsert({"uid": "li:1234567890", "status": "applied", "date_applied": "2026-12-22"})
    assert sync_store(xlsx, store).added == 1


def test_progress_reaches_the_row(store, xlsx, record):
    """An interview, then a rejection, tick the boxes of the form."""
    uid = store.upsert(record)["uid"]
    sync_store(xlsx, store)
    store.upsert({"uid": uid, "status": "interview", "date_interview": "2027-01-12"})
    sync_store(xlsx, store)
    assert (rows(xlsx)[0].result, rows(xlsx)[0].interview_date) == ("entretien", dt.date(2027, 1, 12))
    store.upsert({"uid": uid, "status": "rejected", "date_rejected": "2027-01-20"})
    assert sync_store(xlsx, store).updated == 1
    assert rows(xlsx)[0].result == "négatif"


def test_corrected_date_is_followed(store, xlsx, record):
    uid = store.upsert(record)["uid"]
    sync_store(xlsx, store)
    store.upsert({"uid": uid, "date_applied": "2026-12-07"})
    sync_store(xlsx, store)
    assert rows(xlsx)[0].date == dt.date(2026, 12, 7)


def test_edit_in_excel_wins_and_is_reported_once(store, xlsx, record):
    uid = store.upsert(record)["uid"]
    sync_store(xlsx, store)
    edit(xlsx, "Personne de contact", "M. Autre")
    edit(xlsx, "Téléphone / e-mail", None)
    assert sync_store(xlsx, store).messages == []
    store.upsert({"uid": uid, "contact": "Mme Nouvelle"})
    assert "M. Autre" in sync_store(xlsx, store).messages[0]
    assert sync_store(xlsx, store).messages == []
    app = rows(xlsx)[0]
    assert (app.contact, app.phone) == ("M. Autre", "")


def test_deleted_row_does_not_come_back(store, xlsx, record):
    store.upsert(record)
    sync_store(xlsx, store)
    wb = load_workbook(xlsx)
    wb[SHEET_APPS].delete_rows(2)
    wb.save(xlsx)
    assert sync_store(xlsx, store).added == 0


def test_row_of_an_earlier_import_is_completed(store, xlsx, record):
    """Rows of the former CSV import have the same uid and stay unique."""
    workbook.merge_into_workbook(xlsx, [Application(
        date=dt.date(2026, 12, 4), company="Exemple SA", title="Graphic Designer",
        url="https://www.linkedin.com/jobs/view/1234567890/")])
    store.upsert({**record, "status": "rejected", "date_rejected": "2026-12-20"})
    report = sync_store(xlsx, store)
    assert (report.added, report.updated) == (0, 1)
    (app,) = rows(xlsx)
    assert (app.result, app.contact, app.title) == ("négatif", "Mme Dupont", "Graphic Designer")


def test_row_made_from_a_letter_is_recognised(store, xlsx, record):
    workbook.merge_into_workbook(xlsx, [Application(
        date=dt.date(2026, 12, 3), company="Exemple SA", title="Graphic Designer",
        letter="20261203_Exemple.docx", uid="lettre:20261203_Exemple")])
    store.upsert(record)
    assert sync_store(xlsx, store).added == 0
    (app,) = rows(xlsx)
    assert (app.uid, app.letter) == ("li:1234567890", "20261203_Exemple.docx")
    assert app.date == dt.date(2026, 12, 3)  # the letter's date was there first


def test_letter_dates_a_post_and_the_date_stays(store, xlsx, record, tmp_path):
    folder = tmp_path / "Postulations"
    folder.mkdir()
    write_letter(folder / "20261210_Exemple_JRQ540-12345.docx")
    store.upsert({**record, "status": "saved", "date_applied": ""})
    assert sync_store(xlsx, store, folder).added == 1
    sync_store(xlsx, store, folder)
    app = rows(xlsx)[0]
    assert (app.date, app.letter) == (dt.date(2026, 12, 10), "20261210_Exemple_JRQ540-12345.docx")


def test_formula_in_a_title_stays_text(store, xlsx, record):
    store.upsert({**record, "title": '=HYPERLINK("http://x")'})
    sync_store(xlsx, store)
    assert load_workbook(xlsx)[SHEET_APPS]["F2"].data_type == "s"


def test_form_is_filled(store, xlsx, record, tmp_path):
    """From the record to the official PDF, with the annex."""
    from pypdf import PdfReader
    store.upsert({**record, "status": "interview", "date_interview": "2027-01-12"})
    sync_store(xlsx, store)
    apps, _ = workbook.load_workbook_data(xlsx)
    (pdf,) = form.generate_month_pdf(apps, {"name": "Test", "avs": "756.0000.0000.00"}, "2026-12",
                                     tmp_path / "PDF", form.find_template())
    reader = PdfReader(pdf)
    fields = reader.get_fields()
    assert fields["jour-mois 1"]["/V"] == "0412"
    assert fields["entretien_1"]["/V"] == "/Ja"
    assert fields["en suspens_1"]["/V"] == "/Off"
    assert "Ligne 1" in "".join(p.extract_text() for p in reader.pages[2:])


def write_letter(path):
    """A minimal Word letter with a recipient block, a reference and a subject."""
    import zipfile
    lines = ["Jean\t\u00c0 l\u2019attention de :", "a@b.ch\tMme Claire Dupont", "\tExemple SA",
             "\tRue du March\u00e9 1", "\t1700 Fribourg", "R\u00e9f\u00e9rence : JRQ$540-12345",
             "Concerne : Postulation au poste de Graphic Designer", "Madame,"]
    body = "".join("<w:p>" + "<w:tab/>".join(f"<w:r><w:t>{c}</w:t></w:r>" for c in l.split("\t"))
                   + "</w:p>" for l in lines)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", f"<w:document><w:body>{body}</w:body></w:document>")
