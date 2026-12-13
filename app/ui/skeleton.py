"""Pantallas de carga con skeletons animados para las vistas de la app.

Local-first: el skeleton representa la lectura de SQLite local (o una
sincronización en curso), nunca una espera obligatoria a la nube.
"""

from PySide6.QtCore import Property, Qt, QTimer
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget,
)

BONE = "#e2e8f0"
LIGHT = "#eef2f7"
SHINE = "#f8fafc"
CARD = "background:white;border:1px solid #e2e8f0;border-radius:16px;"


class SkeletonBar(QWidget):
    """Barra gris con brillo animado que recorre el contenido."""

    def __init__(self, width, height, radius=6, parent=None, color=BONE):
        super().__init__(parent)
        self.setFixedSize(width, height)
        self._radius = radius
        self._color = QColor(color)
        self._shimmer = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._step)
        self._timer.start()

    def get_shimmer(self):
        return self._shimmer

    def set_shimmer(self, value):
        self._shimmer = float(value)
        self.update()

    shimmer = Property(float, get_shimmer, set_shimmer)

    def _step(self):
        self.set_shimmer((self._shimmer + 0.012) % 1.0)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = self.rect()
        p.setPen(Qt.NoPen)
        p.setBrush(self._color)
        p.drawRoundedRect(rect, self._radius, self._radius)

        t = self._shimmer
        grad = QLinearGradient(0, 0, self.width(), 0)
        grad.setColorAt(max(0.0, t - 0.25), self._color)
        grad.setColorAt(min(1.0, t), QColor(SHINE))
        grad.setColorAt(min(1.0, t + 0.12), self._color)
        p.setBrush(grad)
        p.drawRoundedRect(rect, self._radius, self._radius)
        p.end()


class SkeletonDonut(QWidget):
    def __init__(self, size=150, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(BONE), 18))
        p.drawEllipse(self.rect().adjusted(12, 12, -12, -12))
        p.end()


def _title_and_actions(root, title_w, buttons, subtitle_w=None):
    header = QHBoxLayout()
    header.setSpacing(8)
    head = QVBoxLayout()
    head.setSpacing(4)
    head.addWidget(SkeletonBar(title_w, 26, 7))
    if subtitle_w:
        head.addWidget(SkeletonBar(subtitle_w, 12, 5, color=LIGHT))
    header.addLayout(head)
    header.addStretch()
    for w in buttons:
        header.addWidget(SkeletonBar(w, 36, 8))
    root.addLayout(header)


def _cards(root, count=4):
    row = QHBoxLayout()
    row.setSpacing(16)
    for _ in range(count):
        card = QFrame()
        card.setStyleSheet(CARD)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(14, 14, 14, 14)
        top = QHBoxLayout()
        top.addWidget(SkeletonBar(40, 40, 10))
        top.addSpacing(12)
        info = QVBoxLayout()
        info.setSpacing(5)
        info.addWidget(SkeletonBar(110, 11, 5))
        info.addWidget(SkeletonBar(80, 18, 5))
        info.addWidget(SkeletonBar(130, 9, 4, color=LIGHT))
        top.addLayout(info)
        top.addStretch()
        cl.addLayout(top)
        row.addWidget(card)
    root.addLayout(row)


def _table(root, columns, rows=5, header=True):
    panel = QFrame()
    panel.setStyleSheet(CARD)
    tl = QVBoxLayout(panel)
    tl.setContentsMargins(20, 20, 20, 20)
    tl.setSpacing(12)
    if header:
        tl.addWidget(SkeletonBar(220, 18, 6))
    hr = QHBoxLayout()
    hr.setSpacing(16)
    for w, stretch in columns:
        hr.addWidget(SkeletonBar(w, 11, 5, color=LIGHT), stretch)
    tl.addLayout(hr)
    for _ in range(rows):
        row = QHBoxLayout()
        row.setSpacing(16)
        for i, (_, stretch) in enumerate(columns):
            if i == 0:
                cell = QHBoxLayout()
                cell.addWidget(SkeletonBar(24, 24, 12))
                cell.addWidget(SkeletonBar(110, 11, 5))
                row.addLayout(cell, stretch)
            else:
                row.addWidget(SkeletonBar(90, 11, 5), stretch)
        tl.addLayout(row)
    root.addWidget(panel, stretch=1)


def _chart_row(root):
    panels = QHBoxLayout()
    panels.setSpacing(16)
    chart = QFrame()
    chart.setStyleSheet(CARD)
    ch = QVBoxLayout(chart)
    ch.setContentsMargins(20, 20, 20, 20)
    ch.setSpacing(10)
    ch.addWidget(SkeletonBar(185, 18, 6))
    ch.addWidget(SkeletonBar(130, 10, 4, color=LIGHT))
    graph = QFrame()
    graph.setFixedHeight(140)
    gl = QVBoxLayout(graph)
    gl.setContentsMargins(8, 4, 8, 4)
    for w in (620, 570, 660, 590, 640):
        gl.addWidget(SkeletonBar(w, 8, 4, color=LIGHT))
        gl.addSpacing(12)
    ch.addWidget(graph)
    panels.addWidget(chart, stretch=2)

    donut_panel = QFrame()
    donut_panel.setStyleSheet(CARD)
    dl = QVBoxLayout(donut_panel)
    dl.setContentsMargins(20, 20, 20, 20)
    dl.addWidget(SkeletonBar(200, 18, 6))
    ring = QHBoxLayout()
    ring.addStretch()
    ring.addWidget(SkeletonDonut(130))
    ring.addStretch()
    dl.addLayout(ring)
    for _ in range(3):
        legend = QHBoxLayout()
        legend.addWidget(SkeletonBar(10, 10, 5))
        legend.addWidget(SkeletonBar(110, 10, 4, color=LIGHT))
        legend.addStretch()
        legend.addWidget(SkeletonBar(28, 10, 4, color=LIGHT))
        dl.addLayout(legend)
    panels.addWidget(donut_panel, stretch=1)
    root.addLayout(panels)


class SkeletonScreen(QWidget):
    """Skeleton que replica la estructura de la vista indicada."""

    def __init__(self, kind="dashboard", parent=None, status="Cargando datos..."):
        super().__init__(parent)
        self.setStyleSheet("background:#f8fafc;")
        self._kind = kind

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(16)

        if kind == "dashboard":
            _title_and_actions(root, 250, (96, 110, 96, 150), 430)
            _cards(root, 4)
            _chart_row(root)
            _table(root, ((140, 1), (180, 2), (90, 1), (100, 1), (100, 1)), 4)
        elif kind in ("products", "inventory"):
            _title_and_actions(root, 200, (96, 90, 90, 80, 150), 360)
            _cards(root, 3)
            _table(root, ((130, 1), (110, 1), (90, 1), (80, 1), (70, 1),
                          (70, 1), (80, 1), (80, 1), (70, 1), (70, 1), (90, 1)), 6)
        elif kind in ("sales", "cellphones", "recharges", "orders", "repairs"):
            _title_and_actions(root, 220, (110, 96, 140), 380)
            _cards(root, 3)
            _table(root, ((150, 1), (200, 2), (110, 1), (120, 1), (100, 1)), 6)
        elif kind == "stats":
            _title_and_actions(root, 180, (100, 100), 320)
            _cards(root, 4)
            _chart_row(root)
        elif kind == "settings":
            _title_and_actions(root, 260, (), 360)
            group = QFrame()
            group.setStyleSheet(CARD)
            gl = QVBoxLayout(group)
            gl.setContentsMargins(24, 24, 24, 24)
            gl.setSpacing(12)
            gl.addWidget(SkeletonBar(220, 18, 6))
            for w in (420, 360, 300):
                lab = QHBoxLayout()
                lab.addWidget(SkeletonBar(120, 11, 5, color=LIGHT))
                lab.addWidget(SkeletonBar(w, 30, 7))
                gl.addLayout(lab)
            root.addWidget(group)
            group2 = QFrame()
            group2.setStyleSheet(CARD)
            g2 = QVBoxLayout(group2)
            g2.setContentsMargins(24, 24, 24, 24)
            g2.addWidget(SkeletonBar(260, 18, 6))
            for w in (380, 320):
                g2.addWidget(SkeletonBar(w, 30, 7))
            root.addWidget(group2)
            root.addStretch()
        else:
            _title_and_actions(root, 220, (100, 100))
            _table(root, ((150, 1), (200, 2), (100, 1)), 5)

        self._status = QLabel(status)
        self._status.setAlignment(Qt.AlignCenter)
        self._status.setStyleSheet(
            "color:#64748b;font-size:12px;font-weight:600;background:transparent;border:none;"
        )
        root.addWidget(self._status)

    def set_status(self, text):
        self._status.setText(text)


class SkeletonViewMixin:
    """Mixin para vistas: skeleton con tiempo mínimo y oculto garantizado."""

    SKELETON_KIND = "default"

    def _init_skeleton(self):
        self._skeleton = SkeletonScreen(self.SKELETON_KIND, self)
        self._skeleton.setGeometry(self.rect())
        self._skeleton.raise_()
        self._skeleton.hide()
        self._skeleton_shown_at = 0.0
        self._skeleton_enabled = True

    def show_skeleton(self, status="Cargando datos...", force=False):
        if not getattr(self, "_skeleton_enabled", True) and not force:
            return
        if not hasattr(self, "_skeleton"):
            self._init_skeleton()
        from time import monotonic
        self._skeleton.set_status(status)
        self._skeleton.setGeometry(self.rect())
        self._skeleton.raise_()
        self._skeleton.show()
        self._skeleton_shown_at = monotonic()
        self._skeleton_enabled = True

    def hide_skeleton(self, min_ms=0):
        from time import monotonic
        if not hasattr(self, "_skeleton"):
            return
        elapsed = (monotonic() - getattr(self, "_skeleton_shown_at", 0.0)) * 1000
        remaining = max(0, int(min_ms - elapsed))
        if remaining > 0:
            QTimer.singleShot(remaining, self._finish_skeleton)
        else:
            self._finish_skeleton()

    def _finish_skeleton(self):
        if getattr(self, "_skeleton", None) is not None and self._skeleton.isVisible():
            self._skeleton.hide()
        self._skeleton_enabled = False

    def resize_skeleton(self):
        if getattr(self, "_skeleton", None) is not None and self._skeleton.isVisible():
            self._skeleton.setGeometry(self.rect())
