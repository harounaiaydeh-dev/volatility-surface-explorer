"""A list whose items can span several lines."""

from PySide6.QtCore import QModelIndex, QPersistentModelIndex, QRect, QSize, Qt
from PySide6.QtWidgets import (
    QListWidget,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QWidget,
)

from vol_surface.view.style import ITEM_PADDING_X, ITEM_PADDING_Y

_BORDER = 1
_TEXT_MARGIN = 4  # Qt keeps a few pixels free on either side of the text


class WrappedList(QListWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWordWrap(True)
        self.setResizeMode(QListWidget.ResizeMode.Adjust)  # wrap again when the width changes
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setItemDelegate(_WrappedItem(self))


class _WrappedItem(QStyledItemDelegate):
    """Qt ignores the padding when it counts lines, which can cut off the last one."""

    def __init__(self, view: QListWidget) -> None:
        super().__init__(view)
        self._view = view

    def sizeHint(
        self, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> QSize:
        width = self._view.viewport().width()
        room = QRect(0, 0, width - 2 * (ITEM_PADDING_X + _BORDER + _TEXT_MARGIN), 10_000)
        text = self._view.fontMetrics().boundingRect(
            room, Qt.TextFlag.TextWordWrap, index.data(Qt.ItemDataRole.DisplayRole)
        )
        return QSize(width, text.height() + 2 * (ITEM_PADDING_Y + _BORDER))
