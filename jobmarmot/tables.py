"""
Sorting of the tables of the windows by a click on the heading of a column.

A first click sorts by the column, a second one reverses the order, and a third one brings back
the order in which the rows were added. An arrow in the heading shows the present order.

Tk only knows the text of the cells. Each column therefore has a function that reads this text and
returns a value to compare: :func:`by_text` (the default), :func:`by_day` or :func:`by_number`.
It returns None for a cell without a value, and such rows come last in both directions.
"""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Callable, Mapping
from tkinter import ttk

from .posts import fold

#: Reads the text of a cell; None if there is nothing to compare.
Reader = Callable[[str], object]

#: Arrows after the heading: from the smallest value, and from the largest.
ARROWS: tuple[str, str] = (" ▲", " ▼")


def by_text(cell: str) -> str | None:
    """The text without case and accents, so that É is beside E.

    >>> by_text("Étude")
    'etude'
    """
    # A dash stands for "nothing" in the column of the descriptions.
    return fold(cell.strip(" —")) or None


def by_day(cell: str) -> dt.date | None:
    """The date of a cell such as 31.12.2026.

    >>> by_day("31.12.2026")
    datetime.date(2026, 12, 31)
    """
    try:
        return dt.datetime.strptime(cell, "%d.%m.%Y").date()
    except ValueError:
        return None


def by_number(cell: str) -> tuple[int, ...] | None:
    """The numbers of a cell, so that 80 comes before 80–100 and after 60–100.

    >>> by_number("80–100")
    (80, 100)
    """
    return tuple(int(n) for n in re.findall(r"\d+", cell)) or None


class Sorter:
    """Lets the user sort a table by its columns.

    The headings must have their text already. After the rows were filled in again, call
    :meth:`apply`, since a table knows nothing of the order chosen before.

    Parameters
    ----------
    tree : tkinter.ttk.Treeview
        A table without nested rows.
    readers : mapping of str to callable, optional
        How to read the cells of a column; :func:`by_text` for those not named.
    best_first : tuple of str, optional
        Columns whose first click shows the largest value at the top, e.g. a score.
    skip : tuple of str, optional
        Columns whose heading already has another use.
    moved : callable, optional
        Called without argument after the rows were put in order, e.g. to stripe them.
    """

    def __init__(self, tree: ttk.Treeview, readers: Mapping[str, Reader] | None = None,
                 best_first: tuple[str, ...] = (), skip: tuple[str, ...] = (),
                 moved: Callable[[], None] | None = None):
        self.tree, self.readers, self.best_first = tree, readers or {}, best_first
        self.moved = moved
        #: Column and direction (True from the largest); None for the order of the rows added.
        self.order: tuple[str, bool] | None = None
        self._added: list[str] = []  # rows in the order they were added
        self._labels = {c: tree.heading(c, "text") for c in tree["columns"] if c not in skip}
        for column in self._labels:
            tree.heading(column, command=lambda c=column: self.click(c))

    def click(self, column: str) -> None:
        """Sort by *column*, then the other way round, then not at all."""
        first = column in self.best_first
        if self.order == (column, first):
            self.order = column, not first
        elif self.order == (column, not first):
            self.order = None
        else:
            self.order = column, first
        for name, label in self._labels.items():
            arrow = ARROWS[self.order[1]] if self.order and self.order[0] == name else ""
            self.tree.heading(name, text=label + arrow)
        self._arrange()
        # The line the user was on may have moved out of sight.
        if self.tree.selection():
            self.tree.see(self.tree.selection()[0])

    def apply(self) -> None:
        """Put rows that were just filled in into the order chosen."""
        self._added = list(self.tree.get_children())
        self._arrange()

    def _arrange(self) -> None:
        rows = self._added
        if self.order:
            column, largest = self.order
            read = self.readers.get(column, by_text)
            values = {row: read(str(self.tree.set(row, column))) for row in rows}
            # Python sorts stably, also in reverse: equal rows stay in the order added.
            rows = sorted((r for r in rows if values[r] is not None), key=values.__getitem__,
                          reverse=largest) + [r for r in rows if values[r] is None]
        for place, row in enumerate(rows):
            self.tree.move(row, "", place)
        if self.moved:
            self.moved()
