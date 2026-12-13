"""Botón de navegación del sidebar con icono vectorial y animación suave."""

from PySide6.QtCore import Property, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QPushButton

from app.ui.sidebar_icons import nav_icon, IDLE, ACTIVE


class AnimatedNavButton(QPushButton):
    """QPushButton con icono y transición de color al seleccionar/hover."""

    def __init__(self, text, icon_kind, parent=None):
        super().__init__(text, parent)
        self.setCheckable(True)
        self.setAutoExclusive(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover, True)
        self.setObjectName("NavButton")

        self._icon_kind = icon_kind
        self._hover = False
        self._progress = 0.0

        from PySide6.QtCore import QSize
        self.setIcon(nav_icon(icon_kind, IDLE))
        self.setIconSize(QSize(18, 18))
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._step)

    def get_progress(self):
        return self._progress

    def set_progress(self, value):
        self._progress = float(value)
        self.setIcon(nav_icon(self._icon_kind, self._blend()))
        self.update()

    progress = Property(float, get_progress, set_progress)

    def _blend(self):
        idle = QColor(IDLE)
        active = QColor(ACTIVE)
        t = max(0.0, min(1.0, self._progress))
        return QColor(
            int(idle.red() + (active.red() - idle.red()) * t),
            int(idle.green() + (active.green() - idle.green()) * t),
            int(idle.blue() + (active.blue() - idle.blue()) * t),
        ).name()

    def _step(self):
        target = 1.0 if (self.isChecked() or self._hover) else 0.0
        delta = 0.12 if target > self._progress else -0.12
        next_value = max(0.0, min(1.0, self._progress + delta))
        self.set_progress(next_value)
        if (target > self._progress and next_value < target) or (
            target < self._progress and next_value > target
        ):
            return
        self._timer.stop()

    def _animate(self):
        target = 1.0 if (self.isChecked() or self._hover) else 0.0
        if abs(self._progress - target) > 0.01:
            self._timer.start()
        else:
            self._timer.stop()

    def checkStateSet(self):
        super().checkStateSet()
        self._animate()

    def nextCheckState(self):
        super().nextCheckState()
        self._animate()

    def enterEvent(self, event):
        self._hover = True
        self._animate()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover = False
        self._animate()
        super().leaveEvent(event)

    def paintEvent(self, event):
        super().paintEvent(event)
        if self._progress <= 0.01:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        width = max(2, int(4 * self._progress))
        color = QColor(ACTIVE)
        color.setAlphaF(max(0.3, self._progress))
        p.setPen(Qt.NoPen)
        p.setBrush(color)
        height = self.height() * (0.55 + 0.45 * self._progress)
        p.drawRoundedRect(
            0, (self.height() - height) / 2, width, height,
            width / 2, width / 2,
        )
        p.end()
