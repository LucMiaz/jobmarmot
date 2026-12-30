"""Changes made in the window are written in the right row, and only there."""

import datetime as dt

import pytest
from openpyxl import load_workbook

from jobmarmot import workbook
from jobmarmot.models import SHEET_APPS, Application, change_status


@pytest.fixture
def xlsx(tmp_path):
    """A workbook with two applications, in the rows 2 and 3."""
    path = tmp_path / "R.xlsx"
    workbook.create_workbook(path, with_example=False)
    workbook.merge_into_workbook(path, [
        Application(date=dt.date(2026, 12, 4), company="Exemple SA", title="Graphiste", uid="a"),
        Application(date=dt.date(2026, 12, 8), company="Muster AG", title="Buchhändler/in")])
    return path


def rows(path):
    return workbook.load_workbook_data(path)[0]


def test_only_the_changed_cells_are_written(xlsx):
    """What was typed in Excel since the window was opened stays."""
    app = rows(xlsx)[0]
    wb = load_workbook(xlsx)
    wb[SHEET_APPS].cell(row=2, column=10).value = "Mme Dupont"
    wb.save(xlsx)
    workbook.save_edits(xlsx, [(app, {"description": "=1+1\x0b\nligne", "url": "https://example.org/1"})])
    new, other = rows(xlsx)
    assert (new.contact, new.description, new.url) == ("Mme Dupont", "=1+1\nligne", "https://example.org/1")
    assert other.description == ""
    cell = load_workbook(xlsx)[SHEET_APPS].cell(row=2, column=21)
    assert cell.data_type == "s"  # a text, not a formula


def test_the_row_is_found_after_it_moved(xlsx):
    first, second = rows(xlsx)
    wb = load_workbook(xlsx)
    wb[SHEET_APPS].insert_rows(2)
    wb.save(xlsx)
    workbook.save_edits(xlsx, [(first, {"notes": "un"}), (second, {"notes": "deux"})])
    assert [(a.row, a.company, a.notes) for a in rows(xlsx)] == [
        (3, "Exemple SA", "un"), (4, "Muster AG", "deux")]


def test_nothing_is_written_when_a_row_is_gone(xlsx):
    first, second = rows(xlsx)
    wb = load_workbook(xlsx)
    wb[SHEET_APPS].delete_rows(3)
    wb.save(xlsx)
    with pytest.raises(workbook.RowNotFound, match="Muster AG"):
        workbook.save_edits(xlsx, [(first, {"notes": "un"}), (second, {"notes": "deux"})])
    assert rows(xlsx)[0].notes == ""


def test_known_date_of_a_refusal_is_kept():
    app = Application(result="négatif", at_status="retirée", reason="Poste repourvu",
                      rejected_date=dt.date(2026, 12, 1))
    assert change_status(app, "rejected") == {"at_status": "refusée"}
