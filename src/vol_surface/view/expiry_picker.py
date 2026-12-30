"""A drop-down list of a chain's expiry dates."""

from collections.abc import Sequence

from PySide6.QtWidgets import QComboBox


class ExpiryPicker(QComboBox):
    def show_expiries(self, labels: Sequence[str], sizes: Sequence[int]) -> None:
        """Keep the chosen expiry if it is still there. Otherwise choose the largest one.

        Always reports the current index once at the end, even if it is the same as before,
        because the data behind it is new.
        """
        chosen = self.currentText()
        self.blockSignals(True)  # or it would report every change along the way
        self.clear()
        self.addItems(list(labels))
        if chosen in labels:
            self.setCurrentText(chosen)
        elif labels:
            self.setCurrentIndex(sizes.index(max(sizes)))
        self.blockSignals(False)
        self.currentIndexChanged.emit(self.currentIndex())
