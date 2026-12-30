"""The arbitrage findings, each with its size in large type, to choose one from."""

from collections.abc import Sequence

from PySide6.QtCore import (
    QModelIndex,
    QPersistentModelIndex,
    QPointF,
    QRect,
    QSignalBlocker,
    QSize,
    Qt,
)
from PySide6.QtGui import QColor, QFocusEvent, QFont, QFontMetrics, QPainter
from PySide6.QtWidgets import (
    QListWidget,
    QListWidgetItem,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
)

from vol_surface.interface_adapters.check_arbitrage.state import FindingState
from vol_surface.view.style import ACCENT, CHOSEN, MUTED, TEXT

_ABOVE, _BELOW = 6, 18  # pixels
_AMOUNT = 38  # height of the line with the amount
_SCROLL_BAR = 20  # width kept free for it, so that the texts do not wrap again once it shows
_FINDING = Qt.ItemDataRole.UserRole
_WRAPPED = Qt.TextFlag.TextWordWrap


class FindingList(QListWidget):
    def __init__(self) -> None:
        super().__init__()
        self.ring = False
        self.setResizeMode(QListWidget.ResizeMode.Adjust)  # wrap again when the width changes
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.setMouseTracking(True)  # for the item below the mouse to stand out
        self.viewport().setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName("Pricing problems")
        self.setItemDelegate(_FindingItem(self))

    def show_findings(self, findings: Sequence[FindingState]) -> None:
        """Replace the contents, and choose the first."""
        # Quietly, because Qt can move the choice to another old item while it removes them.
        with QSignalBlocker(self):
            self.clear()
            for finding in findings:
                item = QListWidgetItem(
                    f"{finding.amount} {finding.unit}. {finding.title}. {finding.place}"
                )
                item.setData(_FINDING, finding)
                self.addItem(item)
            self.setCurrentRow(-1)
        self.setCurrentRow(0)

    def focusInEvent(self, event: QFocusEvent) -> None:
        self.ring = event.reason() != Qt.FocusReason.MouseFocusReason  # a click needs none
        super().focusInEvent(event)

    def focusOutEvent(self, event: QFocusEvent) -> None:
        self.ring = False
        super().focusOutEvent(event)


class _FindingItem(QStyledItemDelegate):
    def __init__(self, view: FindingList) -> None:
        super().__init__(view)
        self._view = view

    def _font(self, size: int, weight: QFont.Weight) -> QFont:
        font = QFont(self._view.font())
        font.setPixelSize(size)
        font.setWeight(weight)
        return font

    def _width(self) -> int:
        return self._view.width() - _SCROLL_BAR

    def _height(self, text: str, width: int) -> int:
        """Of a text over as many lines as it needs. Measured in bold, the widest it gets."""
        metrics = QFontMetrics(self._font(15, QFont.Weight.DemiBold))
        return metrics.boundingRect(QRect(0, 0, width, 10_000), _WRAPPED, text).height()

    def sizeHint(
        self, _: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> QSize:
        finding: FindingState = index.data(_FINDING)
        width = self._width()
        texts = self._height(finding.title, width) + 4 + self._height(finding.place, width)
        return QSize(width, _ABOVE + _AMOUNT + texts + _BELOW)

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        finding: FindingState = index.data(_FINDING)
        state, rect = option.state, option.rect
        chosen = bool(state & QStyle.StateFlag.State_Selected)
        hovered = bool(state & QStyle.StateFlag.State_MouseOver)
        color = QColor(CHOSEN if chosen else TEXT if hovered else MUTED)
        area = rect.adjusted(0, _ABOVE, 0, -_BELOW)
        area.setWidth(self._width())
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        painter.setPen(color)
        amount = self._font(30, QFont.Weight.Bold)
        painter.setFont(amount)
        baseline = area.top() + 28
        painter.drawText(area.left(), baseline, finding.amount)
        x = area.left() + QFontMetrics(amount).horizontalAdvance(finding.amount) + 8
        plain = self._font(15, QFont.Weight.Normal)
        painter.setFont(plain)
        painter.drawText(x, baseline, finding.unit)
        if chosen:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(ACCENT))
            x += QFontMetrics(plain).horizontalAdvance(finding.unit) + 14
            painter.drawEllipse(QPointF(x, baseline - 5), 3.5, 3.5)
            if self._view.ring:
                painter.setPen(QColor(ACCENT))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawEllipse(QPointF(x, baseline - 5), 8, 8)

        painter.setPen(color)
        painter.setFont(self._font(15, QFont.Weight.DemiBold if chosen else QFont.Weight.Normal))
        title = area.adjusted(0, _AMOUNT, 0, 0)
        painter.drawText(title, _WRAPPED, finding.title)
        painter.setPen(QColor(MUTED))
        painter.setFont(plain)
        top = self._height(finding.title, area.width()) + 4
        painter.drawText(title.adjusted(0, top, 0, 0), _WRAPPED, finding.place)

        painter.restore()
