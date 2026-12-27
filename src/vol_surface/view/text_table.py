"""A read-only table of text."""

from collections.abc import Collection, Sequence

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QTableWidget, QTableWidgetItem


class TextTable(QTableWidget):
    """Columns share the width equally. Those named in `numbers` are aligned right."""

    def __init__(self, columns: Sequence[str], numbers: Collection[str]) -> None:
        super().__init__(0, len(columns))
        self._numbers = {index for index, name in enumerate(columns) if name in numbers}
        self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.verticalHeader().setVisible(False)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setShowGrid(False)
        self.verticalHeader().setDefaultSectionSize(36)
        for column, name in enumerate(columns):
            heading = QTableWidgetItem(name)
            heading.setTextAlignment(self._alignment(column))
            self.setHorizontalHeaderItem(column, heading)

    def _alignment(self, column: int) -> Qt.AlignmentFlag:
        right, left = Qt.AlignmentFlag.AlignRight, Qt.AlignmentFlag.AlignLeft
        return (right if column in self._numbers else left) | Qt.AlignmentFlag.AlignVCenter

    def show_rows(self, rows: Sequence[Sequence[str]]) -> None:
        """Replace the contents. Each row holds one text per column."""
        self.setRowCount(len(rows))
        for row, texts in enumerate(rows):
            for column, text in enumerate(texts):
                item = QTableWidgetItem(text)
                item.setTextAlignment(self._alignment(column))
                self.setItem(row, column, item)
