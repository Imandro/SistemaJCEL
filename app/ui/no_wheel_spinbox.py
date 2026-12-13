from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QDoubleSpinBox, QSpinBox


class NoWheelDoubleSpinBox(QDoubleSpinBox):
    """SpinBox that prevents value changes via mouse wheel."""

    def wheelEvent(self, event: QWheelEvent) -> None:  # noqa: N802 (Qt API naming)
        event.ignore()


class NoWheelSpinBox(QSpinBox):
    """SpinBox that prevents value changes via mouse wheel."""

    def wheelEvent(self, event: QWheelEvent) -> None:  # noqa: N802 (Qt API naming)
        event.ignore()
