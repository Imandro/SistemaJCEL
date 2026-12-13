from PySide6.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve
from PySide6.QtWidgets import QLabel, QGraphicsOpacityEffect


_KINDS = {
    "success": ("#ecfdf5", "#047857", "#a7f3d0"),
    "error": ("#fef2f2", "#b91c1c", "#fecaca"),
    "info": ("#eff6ff", "#1d4ed8", "#bfdbfe"),
}


class Toast(QLabel):
    """Mensaje flotante temporal en la esquina inferior derecha del padre."""

    def __init__(self, parent, text, kind="success", duration=2200):
        super().__init__(parent)
        bg, fg, border = _KINDS.get(kind, _KINDS["info"])
        self.setText(text)
        self.setWordWrap(True)
        self.setMaximumWidth(420)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setStyleSheet(
            f"background-color: {bg}; color: {fg}; border: 1px solid {border}; "
            "border-radius: 10px; padding: 10px 16px; font-size: 13px; font-weight: 700;"
        )

        self.adjustSize()
        self._position()
        self.show()
        self.raise_()

        self._effect = QGraphicsOpacityEffect(self)
        self._effect.setOpacity(1.0)
        self.setGraphicsEffect(self._effect)
        self._anim = QPropertyAnimation(self._effect, b"opacity", self)

        QTimer.singleShot(duration, self._fade_out)

    def _position(self):
        parent = self.parentWidget()
        if parent:
            x = max(12, parent.width() - self.width() - 24)
            y = max(12, parent.height() - self.height() - 24)
            self.move(x, y)

    def _fade_out(self):
        self._anim.setDuration(350)
        self._anim.setStartValue(1.0)
        self._anim.setEndValue(0.0)
        self._anim.setEasingCurve(QEasingCurve.InCubic)
        self._anim.finished.connect(self.deleteLater)
        self._anim.start()


def show_toast(parent, text, kind="success", duration=2200):
    """Muestra un toast sobre `parent` y lo descarta automáticamente."""
    Toast(parent, text, kind, duration)
