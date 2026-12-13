from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


class LoadingOverlay(QWidget):
    """Overlay animado para indicar que una vista está cargando."""

    def __init__(self, parent=None, text="Cargando"):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, False)
        self.setStyleSheet("background-color: rgba(248,250,252,0.75);")
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)
        self.label = QLabel(text)
        self.label.setStyleSheet("font-size: 18px; font-weight: 800; color: #2563eb;")
        layout.addWidget(self.label)
        self._dots = 0
        self._base_text = text
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._show_timer = QTimer(self)
        self._show_timer.setSingleShot(True)
        self._show_timer.timeout.connect(self._do_show)
        self.hide()

    def _tick(self):
        self._dots = (self._dots + 1) % 4
        self.label.setText(self._base_text + "." * self._dots)

    def _do_show(self):
        if self.parent():
            self.setGeometry(self.parent().rect())
        self.show()
        self.raise_()
        self._timer.start(300)

    def show_overlay(self, text=None, delay_ms=150):
        if text:
            self._base_text = text
            self.label.setText(text)
        if delay_ms and delay_ms > 0:
            self._show_timer.start(delay_ms)
        else:
            self._do_show()

    def hide_overlay(self):
        self._show_timer.stop()
        self._timer.stop()
        self.hide()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.parent():
            self.setGeometry(self.parent().rect())


class BackgroundLoader(QThread):
    """Ejecuta una función en segundo plano y emite su resultado o excepción."""

    loaded = Signal(object)

    def __init__(self, func):
        super().__init__()
        self.func = func

    def run(self):
        try:
            self.loaded.emit(self.func())
        except Exception as exc:  # noqa: BLE001 - se muestra en la UI
            self.loaded.emit(exc)
