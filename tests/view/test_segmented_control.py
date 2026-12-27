from PySide6.QtWidgets import QApplication

from vol_surface.view.segmented_control import SegmentedControl


def test_reports_each_change_once() -> None:
    _ = QApplication.instance() or QApplication([])
    control = SegmentedControl([("Call", "call"), ("Put", "put")])
    seen: list[str] = []
    control.changed.connect(lambda: seen.append(control.value))
    assert control.value == "call"

    control.buttons["put"].click()
    control.buttons["put"].click()  # already selected
    control.buttons["call"].click()
    assert seen == ["put", "call"]
