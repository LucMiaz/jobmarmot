"""Records reach the workbook, and the user's own edits survive."""

import datetime as dt
import json

import pytest
from openpyxl import load_workbook

from jobmarmot import config, form, jobroom, workbook
from jobmarmot.__main__ import main
from jobmarmot.models import SHEET_APPS, Application, change_status, status_of
from jobmarmot.storage import StoreError, open_store
from jobmarmot.storage.sql import SQLiteStore
from jobmarmot.storage.tables import JOBROOM, SETTINGS
from jobmarmot.sync import SHEET_STATE, STORE_LINE, merge_records, sync_store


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


def test_edit_in_excel_reaches_the_extension(store, xlsx, record):
    uid = store.upsert(record)["uid"]
    sync_store(xlsx, store)
    edit(xlsx, "Personne de contact", "M. Autre")
    edit(xlsx, "Téléphone / e-mail", None)
    edit(xlsx, "Résultat", "négatif")
    report = sync_store(xlsx, store)
    assert (report.sent, report.messages) == (1, [])
    saved = store.get(uid)
    assert (saved["contact"], saved["contact_info"], saved["status"]) == ("M. Autre", "", "rejected")
    assert saved["description"] == record["description"]
    assert rows(xlsx)[0].at_status == "refusée"
    assert sync_store(xlsx, store).sent == 0


def test_conflict_keeps_excel_and_is_reported_once(store, xlsx, record):
    """Both sides changed the same value since the last synchronisation."""
    uid = store.upsert(record)["uid"]
    sync_store(xlsx, store)
    edit(xlsx, "Personne de contact", "M. Autre")
    store.upsert({"uid": uid, "contact": "Mme Nouvelle"})
    assert "M. Autre" in sync_store(xlsx, store).messages[0]
    assert sync_store(xlsx, store).messages == []
    assert rows(xlsx)[0].contact == store.get(uid)["contact"] == "M. Autre"


def test_rows_of_the_workbook_reach_the_extension(store, xlsx):
    """With and without address; twice the same row stays two applications."""
    twin = {"date": dt.date(2026, 12, 9), "company": "Muster AG", "title": "Texter"}
    workbook.merge_into_workbook(xlsx, [
        Application(date=dt.date(2026, 12, 4), company="Exemple SA", title="Graphiste", rate="80 %",
                    result="entretien", interview_date=dt.date(2027, 1, 5), uid="old-tracker-7",
                    url="https://www.linkedin.com/jobs/view/1234567890/?trk=a"),
        Application(**twin, uid="a"), Application(company="Sans date", title="X", uid="b")])
    edit(xlsx, "ID", None, row=3)
    assert sync_store(xlsx, store).sent == 3
    first = store.get("li:1234567890")
    assert (first["status"], first["date_interview"], first["site"]) == (
        "interview", "2027-01-05", "linkedin.com")
    assert store.get("b")["status"] == "saved"
    assert [a.uid for a in rows(xlsx)] == [r["uid"] for r in sorted(
        store.list(), key=lambda r: ["Exemple SA", "Muster AG", "Sans date"].index(r["company"]))]
    before = store.list()
    report = sync_store(xlsx, store)
    assert (report.sent, report.added, report.updated, report.messages) == (0, 0, 0, [])
    assert store.list() == before


def test_example_row_is_not_sent(store, tmp_path):
    path = tmp_path / "R.xlsx"
    workbook.create_workbook(path)
    assert sync_store(path, store).sent == 0


def test_application_deleted_in_the_extension_does_not_come_back(store, xlsx, record):
    uid = store.upsert(record)["uid"]
    store.upsert({"url": "https://example.org/2", "title": "Autre", "date_applied": "2026-12-05"})
    sync_store(xlsx, store)
    store.delete(uid)
    assert sync_store(xlsx, store).sent == 0
    assert store.get(uid) is None and len(rows(xlsx)) == 2


def test_new_database_receives_every_application(store, xlsx, record, tmp_path):
    """The user moved from SQLite to a server, for instance."""
    store.upsert(record)
    sync_store(xlsx, store)
    with SQLiteStore(tmp_path / "other.sqlite3") as other:
        assert sync_store(xlsx, other).sent == 1
        assert other.get("li:1234567890")["contact"] == record["contact"]


def test_workbook_of_an_earlier_version_and_a_new_database(store, xlsx, record, tmp_path):
    """Before 1.2 the hidden sheet did not say which store it was about."""
    store.upsert(record)
    sync_store(xlsx, store)
    wb = load_workbook(xlsx)
    ws = wb[SHEET_STATE]
    ws.delete_rows(next(c.row for c in ws["A"] if c.value == STORE_LINE))
    wb.save(xlsx)
    with SQLiteStore(tmp_path / "other.sqlite3") as other:
        assert sync_store(xlsx, other).sent == 1


def test_letter_row_gives_way_to_the_post(store, xlsx, record):
    """Sent as a row first, then saved from its page: one application remains."""
    workbook.merge_into_workbook(xlsx, [Application(
        date=dt.date(2026, 12, 4), company="Exemple SA", title="Graphic Designer",
        letter="20261204_Exemple.docx", uid="lettre:20261204_Exemple", notes="Rappeler")])
    assert sync_store(xlsx, store).sent == 1
    store.upsert(record)
    sync_store(xlsx, store)
    assert [r["uid"] for r in store.list()] == ["li:1234567890"]
    assert store.list()[0]["notes"] == "Rappeler"
    assert [(a.uid, a.notes) for a in rows(xlsx)] == [("li:1234567890", "Rappeler")]


def test_store_that_refuses_to_write_still_reaches_excel(store, xlsx, record, monkeypatch):
    store.upsert(record)
    workbook.merge_into_workbook(xlsx, [Application(company="Muster AG", title="Texter", uid="m")])

    def refuse(_record):
        raise StoreError("lecture seule")
    monkeypatch.setattr(store, "upsert", refuse)
    report = sync_store(xlsx, store)
    assert report.added == 1 and "lecture seule" in report.messages[0]


def test_file_that_is_only_read_is_not_changed(store, xlsx):
    workbook.merge_into_workbook(xlsx, [Application(company="Muster AG", title="Texter", uid="m")])
    assert sync_store(xlsx, store, push=False).sent == 0
    assert store.list() == []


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


def test_draft_letter_does_not_date_a_post(xlsx, record, tmp_path):
    """Only the user knows whether the letter was sent; the post stays among those kept."""
    folder = tmp_path / "Postulations"
    folder.mkdir()
    write_letter(folder / "20261210_Exemple_JRQ540-12345.docx")
    config.save_config({"xlsx": str(xlsx), "letters_dir": str(folder)})
    with open_store() as saved:
        saved.upsert({**record, "status": "saved", "date_applied": ""})
    for _ in range(2):  # the second synchronisation sends the rows of the first
        assert main(["sync"]) == 0
    with open_store() as saved:
        found, = saved.list()
    assert (found["status"], found["date_applied"]) == ("saved", "")
    assert not rows(xlsx)


def test_post_without_row_gets_one_once_applied_to(store, xlsx, record):
    """Its row was removed while it was undated; a row removed with its date stays away."""
    uid = store.upsert(record)["uid"]
    sync_store(xlsx, store)
    store.upsert({"uid": uid, "status": "saved", "date_applied": ""})
    sync_store(xlsx, store)
    wb = load_workbook(xlsx)
    wb[SHEET_APPS].delete_rows(2)
    wb.save(xlsx)
    assert sync_store(xlsx, store).added == 0
    store.upsert({"uid": uid, "status": "applied", "date_applied": "2026-12-20"})
    assert sync_store(xlsx, store).added == 1
    assert rows(xlsx)[0].date == dt.date(2026, 12, 20)
    wb = load_workbook(xlsx)
    wb[SHEET_APPS].delete_rows(2)
    wb.save(xlsx)
    assert sync_store(xlsx, store).added == 0


def test_formula_in_a_title_stays_text(store, xlsx, record):
    store.upsert({**record, "title": '=HYPERLINK("http://x")'})
    sync_store(xlsx, store)
    assert load_workbook(xlsx)[SHEET_APPS]["L2"].data_type == "s"


def test_form_is_filled(store, xlsx, record, tmp_path):
    """From the record to the official PDF, with the annex."""
    from pypdf import PdfReader
    store.upsert({**record, "status": "interview", "date_interview": "2027-01-12"})
    sync_store(xlsx, store)
    apps, _ = workbook.load_workbook_data(xlsx)
    (pdf,) = form.generate_month_pdf(apps, {"name": "Test", "avs": "756.0000.0000.00"}, "2026-12",
                                     tmp_path / "PDF", form.find_template(), editable=True)
    reader = PdfReader(pdf)
    fields = reader.get_fields()
    assert fields["jour-mois 1"]["/V"] == "0412"
    assert fields["entretien_1"]["/V"] == "/Ja"
    assert fields["en suspens_1"]["/V"] == "/Off"
    assert "Ligne 1" in "".join(p.extract_text() for p in reader.pages[2:])


def test_same_csv_twice_after_a_synchronisation(store, xlsx):
    """The row's uid became the address; the tracker still sends its own."""
    line = Application(date=dt.date(2026, 12, 4), company="Exemple SA", title="Graphiste",
                       url="https://example.org/jobs/7", uid="at:12")
    workbook.merge_into_workbook(xlsx, [line])
    sync_store(xlsx, store)
    assert rows(xlsx)[0].uid == "url:example.org/jobs/7"
    assert workbook.merge_into_workbook(xlsx, [line])[0] == 0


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


def test_changes_made_in_the_window_reach_the_extension(store, xlsx, record):
    """Each status in turn; refused and withdrawn share the box "négatif"."""
    uid = store.upsert(record)["uid"]
    sync_store(xlsx, store)
    day = dt.date(2026, 12, 20)
    for status in ("rejected", "withdrawn", "rejected", "applied", "hired", "withdrawn", "interview"):
        row = rows(xlsx)[0]
        workbook.save_edits(xlsx, [(row, change_status(row, status, day))])
        assert status_of(rows(xlsx)[0]) == status
        report = sync_store(xlsx, store)
        assert not report.messages and store.get(uid)["status"] == status
        assert status_of(rows(xlsx)[0]) == status
        assert store.get(uid)["date_rejected"] == ("2026-12-20" if status == "rejected" else "")
        assert store.get(uid)["date_hired"] == ("2026-12-20" if status == "hired" else "")
        assert (store.get(uid)["reason"] == "Candidature retirée") == (status == "withdrawn")
        assert sync_store(xlsx, store).sent == 0


def two_posts(store, record):
    """The same job, applied to once but saved from two sites; a third one comes after."""
    here = store.upsert({**record, "uid": "li:1", "url": "https://www.linkedin.com/jobs/view/1/"})
    there = store.upsert({**record, "uid": "url:exemple.example/job/7", "url": "https://exemple.example/job/7"})
    store.upsert({**record, "uid": "li:9", "url": "https://www.linkedin.com/jobs/view/9/",
                  "title": "Autre poste", "ref": "", "date_applied": "2026-12-20"})
    return here, there


def test_merged_records_leave_one_row(store, xlsx, record):
    here, there = two_posts(store, record)
    sync_store(xlsx, store)
    assert len(rows(xlsx)) == 3
    merge_records(store, {**here, "post_url": there["url"]}, there["uid"])
    sync_store(xlsx, store)
    assert [r["uid"] for r in store.list()].count(there["uid"]) == 0
    left = rows(xlsx)
    assert {a.uid for a in left} == {"li:1", "li:9"}
    assert [a.row for a in left] == [2, 3]
    assert next(a for a in left if a.uid == "li:1").post_url == there["url"]
    ws = load_workbook(xlsx)[SHEET_APPS]
    links = {c.coordinate: c.hyperlink.target for line in ws.iter_rows(min_row=2) for c in line if c.hyperlink}
    assert all(ws[place].value == target for place, target in links.items()) and len(links) == 3
    before = xlsx.stat().st_mtime_ns
    report = sync_store(xlsx, store)
    assert xlsx.stat().st_mtime_ns == before and not report.sent
    assert len(store.list()) == 2


def test_merged_row_changed_in_excel_is_kept(store, xlsx, record):
    here, there = two_posts(store, record)
    sync_store(xlsx, store)
    row = next(a.row for a in rows(xlsx) if a.uid == there["uid"])
    edit(xlsx, "Notes", "à garder", row)
    merge_records(store, here, there["uid"])
    report = sync_store(xlsx, store)
    assert len(rows(xlsx)) == 3
    assert any("fusionnée" in m for m in report.messages)


def test_row_follows_the_record_that_stays(store, xlsx, record):
    here, there = two_posts(store, record)
    store.delete(there["uid"])
    sync_store(xlsx, store)
    store.upsert(there)
    merge_records(store, there, here["uid"])
    sync_store(xlsx, store)
    assert {a.uid for a in rows(xlsx)} == {there["uid"], "li:9"}
    assert len(store.list()) == 2


def test_merge_updates_the_prepared_month_and_former_merges(store, record):
    here, there = two_posts(store, record)
    third = store.upsert({**record, "uid": "li:3", "url": "https://www.linkedin.com/jobs/view/3/"})
    store.put(JOBROOM, jobroom.rows("2026-12", [{"uid": here["uid"]}, {"uid": there["uid"]}]))
    merge_records(store, there, third["uid"])
    merge_records(store, here, there["uid"])
    assert [r["application_uid"] for r in store.rows(JOBROOM)] == ["li:1"]
    assert json.loads(store.rows(SETTINGS, "merged")[0]["content"]) == {
        "li:3": "li:1", there["uid"]: "li:1"}


@pytest.mark.parametrize("side", ["window", "extension", "excel"])
def test_wrong_date_is_taken_back_and_the_row_is_used_again(store, xlsx, record, side):
    """The post is only saved again on both sides, and applying later makes no second row."""
    store.upsert({**record, "status": "interview" if side == "window" else "applied"})
    sync_store(xlsx, store)
    row, = rows(xlsx)
    store.replace(JOBROOM, jobroom.rows("2026-12", [{"uid": row.uid}]))
    if side == "window":
        workbook.save_edits(xlsx, [(row, change_status(row, "saved"))])
    elif side == "extension":
        store.upsert({"uid": row.uid, "status": "saved", "date_applied": ""})
    else:
        edit(xlsx, "Date", None)
    sync_store(xlsx, store)
    found, = store.list()
    assert (found["status"], found["date_applied"]) == ("saved", "")
    if side != "extension":
        assert not store.rows(JOBROOM)
    row, = rows(xlsx)
    assert row.date is None and status_of(row) == "saved"
    again = sync_store(xlsx, store)
    assert (again.added, again.updated, again.sent) == (0, 0, 0)
    day = dt.date(2026, 12, 20)
    workbook.add_application(xlsx, Application(
        date=day, title=row.title, company=row.company, url=row.url, result="en suspens",
        at_status="postulée"))
    with pytest.raises(workbook.AlreadyThere):
        workbook.add_application(xlsx, Application(date=day, title=row.title, company=row.company, url=row.url))
    sync_store(xlsx, store)
    row, = rows(xlsx)
    found, = store.list()
    assert row.date == day and row.contact == record["contact"]
    assert (found["status"], found["date_applied"]) == ("applied", "2026-12-20")
