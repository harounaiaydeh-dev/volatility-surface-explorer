import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from vol_surface.view.text_table import TextTable

ROWS = [("b", "36"), ("c", "1,257"), ("a", ""), ("d", "-0.50")]


@pytest.fixture
def table() -> TextTable:
    _ = QApplication.instance() or QApplication([])
    table = TextTable(["Name", "Value"], numbers={"Value"})
    table.show_rows(ROWS)
    return table


def names(table: TextTable) -> str:
    items = [table.item(row, 0) for row in range(table.rowCount())]
    return "".join(item.text() for item in items if item)


def test_keeps_the_given_order_at_first(table: TextTable) -> None:
    assert names(table) == "bcad"


def test_sorts_numbers_by_value_and_blanks_as_lowest(table: TextTable) -> None:
    table.sortByColumn(1, Qt.SortOrder.AscendingOrder)
    assert names(table) == "adbc"
    table.sortByColumn(1, Qt.SortOrder.DescendingOrder)
    assert names(table) == "cbda"


def test_new_rows_stay_whole_and_keep_the_chosen_order(table: TextTable) -> None:
    table.sortByColumn(0, Qt.SortOrder.DescendingOrder)
    table.show_rows([("x", "1"), ("z", "3"), ("y", "2")])
    assert names(table) == "zyx"
    values = [table.item(row, 1) for row in range(3)]
    assert [value.text() for value in values if value] == ["3", "2", "1"]
