"""The order of the tables, checked against the values that their cells show."""

import datetime as dt

import pytest

from jobmarmot import tables


@pytest.mark.parametrize("read, cells", [
    (tables.by_text, ["Ébéniste", "Économiste", "Zoologue"]),
    (tables.by_day, ["31.12.2025", "01.02.2026", "02.01.2027"]),
    (tables.by_number, ["9", "60–100", "80", "80–100", "100"]),
])
def test_cells_are_compared_by_their_meaning(read, cells):
    assert sorted(reversed(cells), key=read) == cells


@pytest.mark.parametrize("read, cell", [
    (tables.by_text, ""), (tables.by_text, "—"), (tables.by_day, ""), (tables.by_number, "")])
def test_cells_without_a_value_are_told_apart(read, cell):
    assert read(cell) is None


def test_days_are_read_as_dates():
    assert tables.by_day("01.02.2026") == dt.date(2026, 2, 1)
