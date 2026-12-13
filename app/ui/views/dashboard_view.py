from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QHBoxLayout, QFrame, QPushButton, QTableWidget,
    QTableWidgetItem, QHeaderView, QMenu, QToolButton, QComboBox,
    QDialog, QMessageBox, QApplication, QScrollArea, QGridLayout, QToolTip
)
from PySide6.QtGui import QAction, QColor, QPainter, QPen, QBrush, QFont, QPainterPath, QFontMetrics
from PySide6.QtCore import Qt, Signal, QRectF, QPoint, QThread, QTimer, QSize
from app.utils.currency import currency_manager
from app.core.database import LocalSessionLocal
from app.models.order import Order, OrderItem
from app.models.product import Product
from app.ui.views.orders_view import NewOrderDialog, _create_order, _show_invoice, POS_EQUIPMENT_CATEGORIES
from app.ui.views.sales_view import RechargeDialog
from app.services.offline_policy import assert_operational
from app.ui.loading import LoadingOverlay, BackgroundLoader
from app.ui.skeleton import SkeletonScreen
from sqlalchemy import func, or_
from datetime import date, datetime, time, timedelta
from time import monotonic
import re
import uuid


# ── Localisation helpers ────────────────────────────────────────────────
DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio",
         "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
MESES_SHORT = ["ENE", "FEB", "MAR", "ABR", "MAY", "JUN", "JUL", "AGO", "SEP", "OCT", "NOV", "DIC"]


def _today_str() -> str:
    hoy = date.today()
    return f"{DIAS[hoy.weekday()]}, {hoy.day} de {MESES[hoy.month - 1]} de {hoy.year}"


def _day_label(d: date, with_year: bool = False) -> str:
    """Fecha corta en español: '9 dic' o '9 dic 2026'."""
    txt = f"{d.day} {MESES_SHORT[d.month - 1].lower()}"
    return f"{txt} {d.year}" if with_year else txt


def _range_label(start: datetime, end: datetime) -> str:
    """Rango legible; `end` es exclusivo (medianoche del día siguiente)."""
    first = start.date()
    last = (end - timedelta(days=1)).date()
    if first == last:
        return _day_label(first, with_year=True)
    if first.year == last.year and first.month == last.month:
        return f"{first.day}–{last.day} {MESES_SHORT[last.month - 1].lower()} {last.year}"
    if first.year == last.year:
        return f"{_day_label(first)} – {_day_label(last, with_year=True)}"
    return f"{_day_label(first, True)} – {_day_label(last, True)}"


def _short_range_label(start: datetime, end: datetime) -> str:
    first = start.date()
    last = (end - timedelta(days=1)).date()
    if first == last:
        return _day_label(first, with_year=first.year != date.today().year)
    if first.year != last.year:
        return f"{_day_label(first, True)} – {_day_label(last, True)}"
    if first.year != date.today().year:
        return f"{first.day}–{last.day} {MESES_SHORT[last.month - 1].lower()} {first.year}"
    if first.month == last.month:
        return f"{first.day}–{last.day} {MESES_SHORT[last.month - 1].lower()}"
    return f"{_day_label(first)} – {_day_label(last)}"


def _add_months(d: date, months: int) -> date:
    """Suma meses calendario sin desbordar el día (31 ene - 1 mes = 28/29 feb)."""
    from calendar import monthrange

    month_index = d.month - 1 + months
    year = d.year + month_index // 12
    month = month_index % 12 + 1
    day = min(d.day, monthrange(year, month)[1])
    return date(year, month, day)


def _activity_time_label(value: datetime) -> str:
    """Fecha de actividad en lenguaje natural: 'Hoy 14:32', 'Ayer 09:10', '09 dic 14:32'."""
    if not value:
        return "—"
    today = date.today()
    if value.date() == today:
        return f"Hoy {value:%H:%M}"
    if value.date() == today - timedelta(days=1):
        return f"Ayer {value:%H:%M}"
    if value.year == today.year:
        return f"{value.day:02d} {MESES_SHORT[value.month - 1].lower()} {value:%H:%M}"
    return f"{value.day:02d} {MESES_SHORT[value.month - 1].lower()} {value.year}"


def _plural(n: int, singular: str, plural: str) -> str:
    return f"{n} {singular if n == 1 else plural}"


def _hex_to_rgba(hex_color, alpha=0.08):
    """Convert '#3b82f6' to 'rgba(59,130,246,0.08)' for Qt CSS."""
    h = hex_color.lstrip('#')
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r},{g},{b},{alpha})"


def _tint(hex_color, alpha=0.12):
    """QColor with alpha for painting (same palette as _hex_to_rgba)."""
    color = QColor(hex_color)
    color.setAlphaF(alpha)
    return color


class IconBadge(QLabel):
    """Tarjeta de icono redondeada con icono vectorial dibujado (sin emojis)."""

    def __init__(self, kind, color, parent=None):
        super().__init__(parent)
        self._kind = kind
        self._color = QColor(color)
        self.setFixedSize(40, 40)
        self.setAlignment(Qt.AlignCenter)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = self.rect().adjusted(1, 1, -1, -1)

        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(_tint(self._color.name(), 0.13)))
        painter.drawRoundedRect(rect, 11, 11)

        pen = QPen(self._color)
        pen.setWidthF(1.8)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)

        if self._kind == "money":
            painter.drawEllipse(QRectF(11, 11, 18, 18))
            font = QFont("Segoe UI", 12, QFont.Bold)
            painter.setFont(font)
            painter.drawText(QRectF(11, 11, 18, 18), Qt.AlignCenter, "$")
        elif self._kind == "orders":
            painter.drawRoundedRect(QRectF(11, 10, 18, 20), 3, 3)
            for y, w in ((16, 10), (20, 10), (24, 6)):
                painter.drawLine(int(15), int(y), int(15 + w), int(y))
        elif self._kind == "items":
            painter.drawRoundedRect(QRectF(11, 14, 18, 15), 2, 2)
            painter.drawLine(11, 20, 29, 20)
            painter.drawLine(20, 14, 20, 20)
            painter.drawLine(15, 14, 20, 11)
            painter.drawLine(25, 14, 20, 11)
        elif self._kind == "ticket":
            path = QPainterPath()
            path.moveTo(12, 13)
            path.lineTo(21, 13)
            path.lineTo(29, 20)
            path.lineTo(21, 27)
            path.lineTo(12, 27)
            path.closeSubpath()
            painter.drawPath(path)
            painter.drawEllipse(QRectF(15.5, 17.5, 5, 5))
        painter.end()


def _compact_money(value_usd: float) -> str:
    """Short label for chart axes using the currently selected currency."""
    rate = max(0.0001, getattr(currency_manager, "exchange_rate", 1.0))
    amount = value_usd if currency_manager.currency == "USD" else value_usd * rate
    symbol = "$" if currency_manager.currency == "USD" else "C$"
    if abs(amount) >= 1_000_000:
        return f"{symbol}{amount / 1_000_000:.1f}M"
    if abs(amount) >= 1_000:
        return f"{symbol}{amount / 1_000:.1f}k"
    return f"{symbol}{amount:,.0f}"


# ── Custom Chart Widgets ────────────────────────────────────────────────
class MiniLineChart(QWidget):
    """Line chart drawn with QPainter – zero dependencies."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self._data = []
        self._labels = []
        self._series_name = "Ingresos"
        self.setMinimumHeight(200)
        self.setMouseTracking(True)

    def clear(self):
        self._data = []; self._labels = []; self.update()

    def add_series(self, name, labels, values, color="#3b82f6"):
        # For this simple chart, we just take the last series as the data
        self._series_name = name or "Ingresos"
        self._data = values
        self._labels = labels
        self.update()

    def set_data(self, values, labels):
        self._data = values; self._labels = labels; self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        pl, pr, pt, pb = 54, 14, 20, 46
        cw, ch = w - pl - pr, h - pt - pb
        n = len(self._data)
        has_data = bool(self._data) and any(v > 0 for v in self._data)

        # Grid (solo con datos; en estado vacío se deja el panel limpio)
        if has_data:
            painter.setPen(QPen(QColor("#e2e8f0"), 1))
            for i in range(5):
                y = pt + int(ch * i / 4)
                painter.drawLine(pl, y, w - pr, y)
        if not has_data:
            # Estado vacío limpio: sin rejilla, mensaje centrado con subtítulo
            painter.setPen(QColor("#94a3b8"))
            painter.setFont(QFont("Segoe UI", 12, QFont.Bold))
            painter.drawText(
                QRectF(pl, pt + ch * 0.30, cw, 24),
                Qt.AlignCenter,
                "Sin ingresos cobrados en este período",
            )
            painter.setPen(QColor("#cbd5e1"))
            painter.setFont(QFont("Segoe UI", 9))
            painter.drawText(
                QRectF(pl, pt + ch * 0.30 + 26, cw, 20),
                Qt.AlignCenter,
                "Registra una venta o cambia el período para ver la tendencia.",
            )
            return

        mx = max(self._data)

        # Y axis labels
        painter.setPen(QColor("#64748b"))
        painter.setFont(QFont("Segoe UI", 8))
        for i in range(5):
            y = pt + int(ch * i / 4)
            value = mx * (4 - i) / 4
            painter.drawText(
                QRectF(0, y - 8, pl - 8, 16),
                Qt.AlignRight | Qt.AlignVCenter,
                _compact_money(value),
            )

        # Points
        pts = []
        for i, v in enumerate(self._data):
            x = pl + int(cw * i / max(n - 1, 1))
            y = pt + ch - int(ch * v / mx)
            pts.append((x, y))

        # Fill
        if len(pts) >= 2:
            from PySide6.QtGui import QPolygon
            gc = QColor("#3b82f6"); gc.setAlpha(30)
            pp = [QPoint(pts[0][0], pt + ch)]
            for px, py in pts:
                pp.append(QPoint(px, py))
            pp.append(QPoint(pts[-1][0], pt + ch))
            painter.setBrush(QBrush(gc)); painter.setPen(Qt.NoPen)
            painter.drawPolygon(QPolygon(pp))

        # Line & dots
        painter.setPen(QPen(QColor("#3b82f6"), 3))
        for i in range(len(pts) - 1):
            painter.drawLine(pts[i][0], pts[i][1], pts[i+1][0], pts[i+1][1])

        # Only draw dots if not too many
        if n < 40:
            painter.setBrush(QBrush(QColor("#3b82f6")))
            for px, py in pts:
                painter.drawEllipse(px - 4, py - 4, 8, 8)

        # Último punto destacado (valor más reciente)
        if pts:
            lx, ly = pts[-1]
            painter.setPen(QPen(QColor("white"), 2))
            painter.setBrush(QBrush(QColor("#2563eb")))
            painter.drawEllipse(lx - 5, ly - 5, 10, 10)

        # Labels
        painter.setPen(QColor("#475569")); painter.setFont(QFont("Segoe UI", 9))
        label_width = 50
        max_labels = max(2, cw // (label_width + 10))
        interval = max(1, n // max_labels) if n > 1 else 1
        for i, lb in enumerate(self._labels):
            if i % interval == 0:
                x = pl + int(cw * i / max(n - 1, 1))
                painter.drawText(x - label_width // 2, h - 15, label_width, 20, Qt.AlignCenter, lb)

    def mouseMoveEvent(self, event):
        if not self._data:
            return
        n = len(self._data)
        pl, pr = 54, 14
        cw = max(1, self.width() - pl - pr)
        rel = (event.position().x() - pl) / cw
        idx = int(round(rel * (n - 1)))
        idx = max(0, min(n - 1, idx))
        label = self._labels[idx] if idx < len(self._labels) else ""
        value = self._data[idx]
        QToolTip.showText(
            event.globalPosition().toPoint(),
            f"{label}\n{self._series_name}: {currency_manager.format(value)}",
            self,
        )

    def leaveEvent(self, event):
        QToolTip.hideText()
        super().leaveEvent(event)


class DonutWidget(QWidget):
    """Donut/pie chart drawn with QPainter."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self._slices = []
        self._center_text = ""
        self._center_sub = ""
        self.setMinimumSize(180, 180)

    def clear(self):
        self._slices = []; self.update()

    def set_data(self, slices, center_text="", center_sub=""):
        self._slices = slices; self._center_text = center_text; self._center_sub = center_sub; self.update()

    def paintEvent(self, event):
        if not self._slices:
            return
        painter = QPainter(self); painter.setRenderHint(QPainter.Antialiasing)
        sz = min(self.width(), self.height()) - 20
        x, y = (self.width() - sz) // 2, (self.height() - sz) // 2
        rect = QRectF(x, y, sz, sz)
        total = sum(s[0] for s in self._slices) or 1
        start = 90 * 16
        for val, color, _ in self._slices:
            span = int(val / total * 360 * 16)
            painter.setPen(Qt.NoPen); painter.setBrush(QBrush(QColor(color)))
            painter.drawPie(rect, start, span); start += span
        # Hole
        isz = sz * 0.55; ix, iy = (self.width() - isz) / 2, (self.height() - isz) / 2
        painter.setBrush(QBrush(QColor("white"))); painter.drawEllipse(QRectF(ix, iy, isz, isz))
        center_size = 16
        while center_size > 10:
            candidate = QFont("Segoe UI", center_size, QFont.Bold)
            if QFontMetrics(candidate).horizontalAdvance(self._center_text) <= isz * 0.82:
                break
            center_size -= 1
        painter.setPen(QColor("#0f172a")); painter.setFont(QFont("Segoe UI", center_size, QFont.Bold))
        painter.drawText(QRectF(ix, iy + isz * 0.25, isz, isz * 0.35), Qt.AlignCenter, self._center_text)
        painter.setPen(QColor("#475569")); painter.setFont(QFont("Segoe UI", 8))
        painter.drawText(QRectF(ix, iy + isz * 0.55, isz, isz * 0.2), Qt.AlignCenter, self._center_sub)


class ClickableFrame(QFrame):
    clicked = Signal()
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton: self.clicked.emit()
        super().mousePressEvent(event)


class ClientAvatar(QWidget):
    """Avatar redondo dibujado con QPainter (QSS border-radius se recortaba en la tabla)."""

    def __init__(self, initials, bg, fg, parent=None):
        super().__init__(parent)
        self._initials = initials
        self._bg = QColor(bg)
        self._fg = QColor(fg)
        self.setFixedSize(28, 28)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(self._bg))
        p.drawEllipse(self.rect().adjusted(1, 1, -1, -1))
        p.setPen(QPen(self._fg))
        font = QFont("Segoe UI", 10, QFont.Bold)
        p.setFont(font)
        p.drawText(self.rect(), Qt.AlignCenter, self._initials)
        p.end()


class StatusPill(QLabel):
    """Badge de estado dibujado con QPainter para que el texto nunca se recorte."""

    def __init__(self, text, bg, fg, parent=None):
        super().__init__(parent)
        self._pill_text = text
        self._bg = QColor(bg)
        self._fg = QColor(fg)
        fm = QFontMetrics(QFont("Segoe UI", 9, QFont.Bold))
        width = fm.horizontalAdvance(text) + 22
        self.setFixedSize(max(86, width), 24)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = self.rect().adjusted(0, 2, 0, -2)
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(self._bg))
        p.drawRoundedRect(rect, 10, 10)
        p.setPen(QPen(self._fg))
        font = QFont("Segoe UI", 9, QFont.Bold)
        p.setFont(font)
        p.drawText(self.rect(), Qt.AlignCenter, self._pill_text)
        p.end()


# ═══════════════════════════════════════════════════════════════════════
#  DIALOGS
# ═══════════════════════════════════════════════════════════════════════

class LowStockDialog(QDialog):
    def __init__(self, parent=None, products=None):
        super().__init__(parent)
        self.setWindowTitle("Productos con Stock Bajo"); self.resize(700, 450)
        self.setStyleSheet("background-color: white;")
        layout = QVBoxLayout(self); layout.setContentsMargins(30,30,30,30); layout.setSpacing(20)
        title = QLabel("Alertas de inventario"); title.setStyleSheet("font-size: 22px; font-weight: 800; color: #1e293b;"); layout.addWidget(title)
        self.table = QTableWidget(len(products), 3)
        self.table.setHorizontalHeaderLabels(["PRODUCTO","SKU","STOCK"]); self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False); self.table.setShowGrid(False); self.table.setObjectName("LowStockTbl")
        self.table.setStyleSheet("QTableWidget#LowStockTbl{border:1px solid #e2e8f0;border-radius:12px;background:white;font-size:14px;} QTableWidget#LowStockTbl::item{padding:12px;border-bottom:1px solid #f1f5f9;} QHeaderView::section{background:#f8fafc;color:#475569;font-weight:bold;font-size:12px;border:none;padding:12px;}")
        for i,p in enumerate(products):
            n=QTableWidgetItem(p.name);n.setForeground(QColor("#2563eb"));self.table.setItem(i,0,n)
            s=QTableWidgetItem(p.sku or p.barcode or "N/A");s.setTextAlignment(Qt.AlignCenter);self.table.setItem(i,1,s)
            stock = p.stock_quantity or 0
            min_stock = p.min_stock if p.min_stock is not None else 5
            st=QTableWidgetItem(str(stock));st.setTextAlignment(Qt.AlignCenter)
            st.setForeground(QColor("#ef4444") if stock<=0 else QColor("#d97706"))
            st.setToolTip(f"Stock mínimo: {min_stock}");self.table.setItem(i,2,st)
        layout.addWidget(self.table)
        btn=QPushButton("Entendido");btn.setStyleSheet("background:#25408f;color:white;border-radius:8px;padding:12px;font-weight:800;font-size:14px;");btn.clicked.connect(self.accept);layout.addWidget(btn)


class ActiveRepairsDialog(QDialog):
    def __init__(self, parent=None, orders=None):
        super().__init__(parent); self.orders=orders or []; self.setWindowTitle("Reparaciones Activas"); self.resize(850,550); self.setStyleSheet("background:white;")
        layout=QVBoxLayout(self);layout.setContentsMargins(30,30,30,30);layout.setSpacing(20)
        title=QLabel("Gestión de Reparaciones");title.setStyleSheet("font-size:22px;font-weight:800;color:#1e293b;");layout.addWidget(title)
        self.table=QTableWidget(len(self.orders),4);self.table.setHorizontalHeaderLabels(["CLIENTE","DETALLE","ESTADO","ACCIONES"])
        self.table.horizontalHeader().setSectionResizeMode(1,QHeaderView.Stretch);self.table.setColumnWidth(2,120);self.table.setColumnWidth(3,160)
        self.table.verticalHeader().setVisible(False);self.table.setShowGrid(False);self.table.setObjectName("RepTbl")
        self.table.setStyleSheet("QTableWidget#RepTbl{border:1px solid #e2e8f0;border-radius:12px;background:white;font-size:14px;} QTableWidget#RepTbl::item{border-bottom:1px solid #f1f5f9;padding:12px;} QHeaderView::section{background:#f8fafc;color:#475569;font-weight:bold;font-size:12px;border:none;padding:12px;}")
        for i,o in enumerate(self.orders):
            self.table.setItem(i,0,QTableWidgetItem(f"#{o.id[:8].upper()}\n{o.customer_name}"))
            d=""
            if o.items:it=o.items[0];d=f"<b>{it.custom_name or 'Equipo'}</b><br/><span style='color:#64748b;'>Falla: {it.fault or 'N/A'}</span>"
            dl=QLabel(d);dl.setStyleSheet("padding:5px;border:none;background:transparent;");dl.setWordWrap(True);self.table.setCellWidget(i,1,dl)
            
            # Status selector (QComboBox)
            st_map = {
                "pending": "PENDIENTE",
                "repair_in_progress": "EN TALLER",
                "ready_to_deliver": "LISTO PARA ENTREGA",
                "completed": "ENTREGADO"
            }
            
            combo = QComboBox()
            combo.addItems(list(st_map.values()))
            current_text = st_map.get(o.status, o.status.upper())
            combo.setCurrentText(current_text)
            
            # Styling
            combo_style = """
                QComboBox {
                    border: 1px solid #cbd5e1; border-radius: 6px; padding: 4px;
                    background: white; font-weight: bold; font-size: 11px; color: #1e293b;
                }
            """
            if o.status == "pending": combo_style += "QComboBox { color: #d97706; background: #fffbe6; }"
            elif o.status == "repair_in_progress": combo_style += "QComboBox { color: #2563eb; background: #eff6ff; }"
            elif o.status == "ready_to_deliver": combo_style += "QComboBox { color: #7c3aed; background: #ede9fe; }"
            combo.setStyleSheet(combo_style)
            
            def inner_update(text, oid=o.id):
                new_st = next((k for k,v in st_map.items() if v == text), "pending")
                self._update_status(oid, new_st)
            
            combo.currentTextChanged.connect(inner_update)
            bw = QWidget(); bl = QHBoxLayout(bw); bl.addWidget(combo); bl.setContentsMargins(5,15,5,15)
            self.table.setCellWidget(i, 2, bw)
            
            # Actions: Ticket & Delete
            btn_info = QPushButton("Ticket")
            btn_info.setStyleSheet("background:#eff6ff;color:#2563eb;border-radius:8px;padding:8px 12px;font-weight:bold;font-size:11px;")
            btn_info.clicked.connect(lambda _, oid=o.id: _show_invoice(self, oid))
            
            btn_delete = QPushButton("Borrar")
            btn_delete.setStyleSheet("background:#fef2f2;color:#ef4444;border-radius:8px;padding:8px 12px;font-weight:bold;font-size:11px;")
            btn_delete.clicked.connect(lambda _, oid=o.id: self.delete_order(oid))
            
            # Show delete only for admins
            is_admin = self.parent().current_user and getattr(self.parent().current_user, 'role', '') == 'admin'
            btn_delete.setVisible(is_admin)

            bww=QWidget();btl=QHBoxLayout(bww);btl.addWidget(btn_info);btl.addWidget(btn_delete);btl.setContentsMargins(5,15,5,15)
            self.table.setCellWidget(i, 3, bww)
            self.table.setRowHeight(i, 80)
        layout.addWidget(self.table)
        btn=QPushButton("Volver");btn.setStyleSheet("background:#25408f;color:white;border-radius:12px;padding:15px;font-weight:800;font-size:14px;");btn.clicked.connect(self.accept);layout.addWidget(btn)

    def _update_status(self, oid, new_status):
        try:
            assert_operational()
        except RuntimeError as exc:
            QMessageBox.warning(self, "ConexiÃ³n requerida", str(exc))
            return
        db=LocalSessionLocal()
        try:
            o=db.query(Order).get(oid)
            if o: 
                if new_status == "completed":
                    reply = QMessageBox.question(
                        self, "Confirmar Entrega",
                        f"¿Está seguro de marcar la orden de {o.customer_name} como ENTREGADA?\n\nEsto cerrará la orden y generará el ticket.",
                        QMessageBox.Yes | QMessageBox.No, QMessageBox.No
                    )
                    if reply == QMessageBox.No:
                        if self.parent(): self.parent().load_data()
                        # Reloading dialog is harder, but the user just cancels the change
                        return

                o.status=new_status
                o.updated_at=datetime.utcnow() # Preserve original line
                if new_status=="completed": _show_invoice(self,o.id)
                db.commit()
                if self.parent(): self.parent().load_data() # Refresh parent after commit
                msg = "Equipo entregado y orden finalizada." if new_status == "completed" else "Equipo marcado como listo para entregar."
                QMessageBox.information(self, "Actualizado", msg)
                self.accept()
        except Exception as e: QMessageBox.critical(self,"Error",str(e))
        finally: db.close()

    def delete_order(self, oid):
        try:
            assert_operational()
        except RuntimeError as exc:
            QMessageBox.warning(self, "ConexiÃ³n requerida", str(exc))
            return
        reply = QMessageBox.question(
            self, "Confirmar", 
            "¿Seguro que desea eliminar esta orden de reparación?\nSe marcará como eliminada y se sincronizará.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            db = LocalSessionLocal()
            try:
                o = db.query(Order).get(oid)
                if o:
                    o.is_deleted = True
                    o.updated_at = datetime.utcnow()
                    db.commit()
                    if self.parent(): self.parent().load_data()
                    self.accept()
                    QMessageBox.information(self, "Eliminada", "Orden eliminada del taller.")
            except Exception as e:
                db.rollback()
                QMessageBox.critical(self, "Error", str(e))
            finally:
                db.close()


# ═══════════════════════════════════════════════════════════════════════
#  DASHBOARD VIEW  – Analytix Style
# ═══════════════════════════════════════════════════════════════════════

class DashboardView(QWidget):
    def __init__(self, current_user=None):
        super().__init__()
        self.current_user = current_user
        self.setStyleSheet("background-color: #f8fafc;")
        self._period = "monthly"

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background-color: transparent; }")

        container = QWidget()
        container.setStyleSheet("background-color: transparent;")
        layout = QVBoxLayout(container)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        # ── HEADER ──────────────────────────────────────────────────────
        header_layout = QHBoxLayout()
        header_text = QVBoxLayout()
        title = QLabel("Resumen general")
        title.setStyleSheet("font-size: 22px; font-weight: 900; color: #0f172a;")
        self.subtitle = QLabel("Cargando información del período...")
        self.subtitle.setStyleSheet("font-size: 12px; color: #475569; margin-top: 2px;")
        self.subtitle.setWordWrap(True)
        header_text.addWidget(title)
        header_text.addWidget(self.subtitle)
        header_layout.addLayout(header_text)

        self.store_filter = None
        # El filtro de sucursal es global en MainWindow.
        header_layout.addStretch()

        # Quick-action button
        btn_new = QToolButton(); btn_new.setText("+ Nuevo Registro"); btn_new.setPopupMode(QToolButton.InstantPopup); btn_new.setCursor(Qt.PointingHandCursor)
        btn_new.setStyleSheet("QToolButton{background:#25408f;color:white;border-radius:8px;padding:11px 22px;font-size:13px;font-weight:bold;} QToolButton::menu-indicator{image:none;} QToolButton:hover{background:#1e3372;}")
        menu = QMenu(self)
        menu.setStyleSheet("QMenu{background:white;border:1px solid #e2e8f0;border-radius:8px;padding:6px;} QMenu::item{padding:10px 20px;color:#1e293b;font-size:13px;border-radius:4px;} QMenu::item:selected{background:#eff6ff;color:#2563eb;}")
        menu.addAction(QAction("Orden de Taller (Reparación)", self, triggered=self._open_repair))
        menu.addAction(QAction("Venta de Equipo (Celular)", self, triggered=self._open_phone_sale))
        menu.addAction(QAction("Recarga Telefónica", self, triggered=self._open_recharge))
        btn_new.setMenu(menu)

        # Estilo unificado para botones secundarios de cabecera
        _secondary_style = (
            "QPushButton{background:white;color:#334155;border:1px solid #cbd5e1;border-radius:8px;"
            "padding:11px 18px;font-weight:bold;font-size:13px;}"
            "QPushButton:hover{background:#f8fafc;border:1px solid #94a3b8;}"
        )

        btn_refresh = QPushButton("Actualizar")
        self.btn_refresh = btn_refresh
        btn_refresh.setToolTip("Recarga los datos del panel.")
        btn_refresh.setCursor(Qt.PointingHandCursor)
        btn_refresh.setStyleSheet(_secondary_style)
        btn_refresh.clicked.connect(self.load_data)
        header_layout.setSpacing(8)
        header_layout.addWidget(btn_refresh); header_layout.addWidget(btn_new)
        layout.addLayout(header_layout)

        # ── CONTEXT ROW: período global + hora de actualización ────────
        context_row = QHBoxLayout()
        context_row.setSpacing(8)
        period_lbl = QLabel("Período")
        period_lbl.setStyleSheet("font-size: 12px; font-weight: 700; color: #475569;")
        self.period_combo = QComboBox()
        self.period_combo.setObjectName("DashPeriod")
        self.period_combo.addItem("Hoy", "today")
        self.period_combo.addItem("Esta semana", "weekly")
        self.period_combo.addItem("Este mes", "monthly")
        self.period_combo.addItem("Este trimestre", "quarterly")
        self.period_combo.addItem("Este año", "yearly")
        self.period_combo.setCurrentIndex(2)
        self.period_combo.setMinimumWidth(160)
        self.period_combo.setCursor(Qt.PointingHandCursor)
        self.period_combo.setStyleSheet(
            "QComboBox{background:white;color:#0f172a;border:1px solid #cbd5e1;border-radius:8px;"
            "padding:7px 12px;font-size:13px;font-weight:700;}"
            "QComboBox:hover{border:1px solid #3b82f6;}"
            "QComboBox QAbstractItemView{background:white;color:#0f172a;border:1px solid #e2e8f0;"
            "selection-background-color:#eff6ff;selection-color:#1d4ed8;padding:4px;}"
        )
        self.period_combo.currentIndexChanged.connect(self._on_period_changed)
        self.updated_label = QLabel("")
        self.updated_label.setStyleSheet("font-size: 12px; color: #64748b; font-weight: 600;")
        context_row.addWidget(period_lbl)
        context_row.addWidget(self.period_combo)
        context_row.addStretch()
        context_row.addWidget(self.updated_label)
        layout.addLayout(context_row)

        # ── ROW 1: 4 Stat Cards in horizontal row ──────────────────────
        self.lbl_total_revenue = QLabel("—")
        self.lbl_total_orders = QLabel("—")
        self.lbl_total_items = QLabel("—")
        self.lbl_avg_ticket = QLabel("—")
        self.badge_revenue = QLabel(""); self.badge_orders = QLabel("")
        self.badge_items = QLabel(""); self.badge_ticket = QLabel("")
        self.hint_revenue = QLabel("Solo completadas")
        self.hint_orders = QLabel("Sin canceladas")
        self.hint_items = QLabel("En ventas cobradas")
        self.hint_ticket = QLabel("Por venta cobrada")

        cards_row = QHBoxLayout(); cards_row.setSpacing(16)
        self.card_revenue = self._stat_card("Ingresos cobrados", self.lbl_total_revenue, self.badge_revenue, "money", "#3b82f6", hint=self.hint_revenue)
        self.card_orders = self._stat_card("Órdenes registradas", self.lbl_total_orders, self.badge_orders, "orders", "#10b981", clickable=True, click_handler=lambda: self._show_orders_info(), hint=self.hint_orders)
        self.card_items = self._stat_card("Artículos vendidos", self.lbl_total_items, self.badge_items, "items", "#8b5cf6", clickable=True, click_handler=lambda: self._show_items_info(), hint=self.hint_items)
        self.card_ticket = self._stat_card("Promedio por venta", self.lbl_avg_ticket, self.badge_ticket, "ticket", "#f59e0b", hint=self.hint_ticket)
        self.card_revenue.setToolTip("Suma de órdenes completadas del período. No incluye pendientes ni canceladas.")
        self.card_ticket.setToolTip("Ingresos cobrados divididos entre las ventas completadas del período.")
        self.card_items.setToolTip("Unidades vendidas en órdenes completadas del período.")
        cards_row.addWidget(self.card_revenue)
        cards_row.addWidget(self.card_orders)
        cards_row.addWidget(self.card_items)
        cards_row.addWidget(self.card_ticket)
        layout.addLayout(cards_row)

        # ── ALERTAS DEL NEGOCIO ────────────────────────────────────────
        self.alert_frame = QFrame()
        self.alert_frame.setObjectName("AlertStrip")
        self.alert_frame.setStyleSheet("#AlertStrip{background:white;border:1px solid #e2e8f0;border-radius:14px;}")
        alert_row = QHBoxLayout(self.alert_frame)
        alert_row.setContentsMargins(16, 10, 16, 10)
        alert_row.setSpacing(10)

        self.alert_title = QLabel("Requiere atención")
        self.alert_title.setStyleSheet("font-size: 13px; font-weight: 800; color: #0f172a;")
        alert_row.addWidget(self.alert_title)

        self.alert_stock = QPushButton("Stock bajo —")
        self.alert_repairs = QPushButton("Reparaciones —")
        self.alert_ready = QPushButton("Listas —")
        for btn in (self.alert_stock, self.alert_repairs, self.alert_ready):
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyleSheet(
                "QPushButton{background:#f8fafc;color:#94a3b8;border:1px solid #e2e8f0;"
                "border-radius:10px;padding:7px 12px;font-size:12px;font-weight:700;}"
            )
            alert_row.addWidget(btn)
        self.alert_stock.clicked.connect(self._show_low_stock)
        self.alert_repairs.clicked.connect(self._show_active_repairs)
        self.alert_ready.clicked.connect(self._show_active_repairs)
        self.alert_stock.setToolTip("Productos con stock igual o por debajo del mínimo.")
        self.alert_repairs.setToolTip("Órdenes de taller pendientes, en reparación o listas.")
        self.alert_ready.setToolTip("Equipos listos para entregar al cliente.")

        self.alert_ok = QLabel("Sin alertas pendientes")
        self.alert_ok.setStyleSheet(
            "background:#f0fdf4;color:#15803d;border:1px solid #bbf7d0;border-radius:10px;"
            "padding:7px 12px;font-size:12px;font-weight:700;"
        )
        self.alert_ok.hide()
        alert_row.addWidget(self.alert_ok)
        alert_row.addStretch()
        layout.addWidget(self.alert_frame)

        # ── ROW 2: Chart + Donut side-by-side ──────────────────────────
        panels = QHBoxLayout(); panels.setSpacing(16)

        # Left: Line Chart
        cp = QFrame(); cp.setObjectName("ChartP"); cp.setStyleSheet("#ChartP{background:white;border-radius:16px;border:1px solid #e2e8f0;}")
        cl = QVBoxLayout(cp); cl.setContentsMargins(20,20,20,20)
        ch_hdr = QHBoxLayout()
        ct_l = QVBoxLayout()
        ct = QLabel("Ingresos cobrados"); ct.setStyleSheet("font-size:16px;font-weight:800;color:#0f172a;")
        self.chart_sub = QLabel("Evolución del período · solo órdenes completadas")
        self.chart_sub.setStyleSheet("font-size:12px;color:#64748b;")
        ct_l.addWidget(ct); ct_l.addWidget(self.chart_sub)
        ch_hdr.addLayout(ct_l); ch_hdr.addStretch()
        chart_header = QWidget()
        chart_header.setStyleSheet("background: transparent;")
        chart_header.setLayout(ch_hdr)
        chart_header.setFixedHeight(52)
        cl.addWidget(chart_header)
        self.line_chart = MiniLineChart(); self.line_chart.setMinimumHeight(160); cl.addWidget(self.line_chart)
        panels.addWidget(cp, stretch=2)

        # Right: Donut
        dp = QFrame(); dp.setObjectName("DonutP"); dp.setStyleSheet("#DonutP{background:white;border-radius:16px;border:1px solid #e2e8f0;}")
        dl = QVBoxLayout(dp); dl.setContentsMargins(20,20,20,20)
        dt = QLabel("Ingresos por tipo"); dt.setStyleSheet("font-size:16px;font-weight:800;color:#0f172a;")
        self.donut_sub = QLabel("Ventas, taller y recargas · solo cobradas")
        self.donut_sub.setStyleSheet("font-size:12px;color:#64748b;")
        dl.addWidget(dt); dl.addWidget(self.donut_sub)
        self.donut = DonutWidget(); dl.addWidget(self.donut)
        self.legend_layout = QVBoxLayout(); self.legend_layout.setSpacing(8); dl.addLayout(self.legend_layout)
        panels.addWidget(dp, stretch=1)
        layout.addLayout(panels)

        # ── ROW 3: Activity Table ──────────────────────────────────────
        tp = QFrame(); tp.setObjectName("TblP"); tp.setStyleSheet("#TblP{background:white;border-radius:16px;border:1px solid #e2e8f0;}")
        self.table_panel = tp
        tl = QVBoxLayout(tp); tl.setContentsMargins(20,20,20,20)
        th = QHBoxLayout()
        tt_l = QVBoxLayout()
        tt = QLabel("Movimientos del período"); tt.setStyleSheet("font-size:16px;font-weight:800;color:#0f172a;")
        self.activity_sub = QLabel("Últimos 10 · ventas, taller y recargas")
        self.activity_sub.setStyleSheet("font-size:12px;color:#64748b;")
        tt_l.addWidget(tt); tt_l.addWidget(self.activity_sub)
        th.addLayout(tt_l); th.addStretch(); tl.addLayout(th)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["CLIENTE", "DETALLE", "MONTO", "ESTADO", "FECHA"])
        for col, align in enumerate([Qt.AlignLeft, Qt.AlignLeft, Qt.AlignRight, Qt.AlignCenter, Qt.AlignCenter]):
            item = self.table.horizontalHeaderItem(col)
            if item:
                item.setTextAlignment(align | Qt.AlignVCenter)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Interactive)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.setColumnWidth(0, 230)
        self.table.setColumnWidth(2, 110)
        self.table.setColumnWidth(3, 120)
        self.table.setColumnWidth(4, 110)
        self.table.setObjectName("DashTbl")
        self.table.setStyleSheet("""
            QTableWidget#DashTbl{border:none;font-size:12px;color:#1e293b;background:white;alternate-background-color:#f8fafc;}
            QHeaderView::section{background:#f8fafc;color:#475569;font-weight:bold;font-size:11px;border:none;border-bottom:2px solid #e2e8f0;padding:8px 10px;}
            QTableWidget#DashTbl::item{padding:0px;border-bottom:1px solid #f1f5f9;color:#0f172a;}
            QTableWidget#DashTbl::item:selected{background:#eff6ff;color:#2563eb;}
        """)
        self.table.verticalHeader().setVisible(False); self.table.setShowGrid(False); self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.table.horizontalHeader().sectionResized.connect(self._on_activity_section_resized)
        tl.addWidget(self.table)
        self._empty = QLabel("No hay movimientos en este período."); self._empty.setAlignment(Qt.AlignCenter)
        self._empty.setStyleSheet("color:#64748b;font-size:15px;padding:30px;"); self._empty.hide(); tl.addWidget(self._empty)
        layout.addWidget(tp)

        layout.addStretch(); scroll.setWidget(container); main_layout.addWidget(scroll)
        self._overlay = LoadingOverlay(self)

        # Skeleton dentro del dashboard: se muestra al iniciar la sesión,
        # cuando la ventana ya es visible (ver start_initial_load).
        self._skeleton = SkeletonScreen(self)
        self._skeleton.setGeometry(self.rect())
        self._skeleton.raise_()
        self._skeleton.hide()
        self._skeleton_shown_at = monotonic()
        self._skeleton_enabled = True

        self._worker = None
        self._load_token = 0
        self._last_data = {}

    # ── Card builder ───────────────────────────────────────────────────
    _card_counter = 0

    def _stat_card(self, title_text, val_label, badge_label, icon, color, clickable=False, click_handler=None, hint=None):
        DashboardView._card_counter += 1
        oid = f"OvCard{DashboardView._card_counter}"
        if clickable:
            card = ClickableFrame(); card.setCursor(Qt.PointingHandCursor)
            if click_handler:
                card.clicked.connect(click_handler)
        else:
            card = QFrame()
        card.setObjectName(oid)
        card.setStyleSheet(f"#{oid}{{background:white;border:1px solid #e2e8f0;border-radius:16px;}} #{oid}:hover{{border:1px solid #3b82f6;}}")
        card.setMinimumHeight(104)
        l = QVBoxLayout(card)
        l.setContentsMargins(14, 14, 14, 14)
        
        h = QHBoxLayout()
        h.setSpacing(12)
        ic = IconBadge(icon, color)
        h.addWidget(ic, alignment=Qt.AlignVCenter)

        info = QVBoxLayout()
        info.setSpacing(2)
        t = QLabel(title_text)
        t.setStyleSheet("font-size: 12px; color: #475569; font-weight: 700; letter-spacing: 0.3px;")
        val_label.setStyleSheet("font-size: 24px; font-weight: 900; color: #0f172a;")
        badge_label.setStyleSheet("font-size: 11px; font-weight: 700; border: none; color: #94a3b8;")

        info.addWidget(t)
        info.addWidget(val_label)
        info.addWidget(badge_label)
        if hint is not None:
            hint.setStyleSheet("font-size: 10px; color: #94a3b8; border: none; background: transparent;")
            hint.setWordWrap(True)
            info.addWidget(hint)
        info.addStretch()

        h.addLayout(info)
        h.addStretch()
        
        l.addLayout(h)
        return card

    def _create_legend_item(self, label, amount, color, total=0):
        pct = (amount / total * 100) if total else 0
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        dot = QLabel()
        dot.setFixedSize(10, 10)
        dot.setStyleSheet(f"background:{color};border-radius:5px;border:none;")
        name = QLabel(label)
        name.setStyleSheet("font-size:12px;color:#334155;font-weight:600;border:none;background:transparent;")
        val = QLabel(f"{pct:.0f}% · {currency_manager.format(amount)}")
        val.setStyleSheet("font-size:12px;color:#0f172a;font-weight:800;border:none;background:transparent;")
        val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        val.setToolTip(f"{label}: {currency_manager.format(amount)} ({pct:.1f}% de los ingresos)")
        row.addWidget(dot, 0, Qt.AlignVCenter)
        row.addWidget(name)
        row.addStretch()
        row.addWidget(val)
        w = QWidget()
        w.setStyleSheet("background: transparent;")
        w.setLayout(row)
        return w

    def _activity_initials(self, name):
        parts = [p for p in re.split(r"\s+", (name or "").strip()) if p]
        chars = []
        for part in parts:
            for ch in part:
                if ch.isalpha():
                    chars.append(ch.upper())
                    break
            if len(chars) == 2:
                break
        return "".join(chars) or "?"

    def _elide_label(self, label, text, width):
        label.setToolTip(text or "")
        label.setText(label.fontMetrics().elidedText(text or "—", Qt.ElideRight, max(60, width)))

    def _fill_activity_row(self, row, o):
        # 0. Cliente
        customer = (o.customer_name or "").strip() or "Sin cliente"
        ini = self._activity_initials(customer)
        nw = QWidget()
        nw.setStyleSheet("background: transparent;")
        nl = QHBoxLayout(nw)
        nl.setContentsMargins(6, 2, 4, 2)
        nl.setSpacing(6)

        bg_c = ["#dbeafe", "#dcfce7", "#fce7f3", "#fef3c7", "#ede9fe"]
        fg_c = ["#1e40af", "#166534", "#9d174d", "#92400e", "#5b21b6"]
        ci = abs(hash(customer)) % 5
        av = ClientAvatar(ini, bg_c[ci], fg_c[ci])

        nm = QLabel()
        nm.setStyleSheet("font-weight:600;color:#0f172a;font-size:12px;border:none;background:transparent;")
        nm._full_text = customer
        self._elide_label(nm, customer, self.table.columnWidth(0) - 56)

        nl.addWidget(av, 0, Qt.AlignVCenter)
        nl.addWidget(nm, 1)
        self.table.setCellWidget(row, 0, nw)

        # 1. Detalle: concepto real + tipo de operación
        items = list(getattr(o, "items", []) or [])
        first = items[0] if items else None
        is_recharge = any(getattr(it, "is_recharge", False) for it in items)
        if o.is_repair:
            type_label, type_color = "Taller", "#db2777"
        elif is_recharge:
            type_label, type_color = "Recarga", "#d97706"
        else:
            type_label, type_color = "Venta", "#2563eb"

        concept = ""
        if first is not None:
            # Los items llegan detached del worker: usar solo columnas cargadas, sin lazy-load.
            product = getattr(first, "__dict__", {}).get("product")
            product_name = getattr(product, "name", None) if product is not None else None
            operator = getattr(first, "operator", None) or ""
            fault = getattr(first, "fault", None) or ""
            concept = (
                getattr(first, "custom_name", None)
                or product_name
                or f"{operator} {fault}".strip()
                or ""
            )
        concept = (concept or "").strip() or type_label

        dw = QWidget()
        dw.setStyleSheet("background: transparent;")
        dl = QVBoxLayout(dw)
        dl.setContentsMargins(8, 4, 8, 4)
        dl.setSpacing(0)
        concept_lbl = QLabel()
        concept_lbl.setStyleSheet("font-size:12px;font-weight:600;color:#0f172a;border:none;background:transparent;")
        self._elide_label(concept_lbl, concept, self.table.columnWidth(1) - 40)
        sub_lbl = QLabel(type_label)
        sub_lbl.setStyleSheet(f"font-size:10px;font-weight:700;color:{type_color};border:none;background:transparent;")
        sub_lbl.setToolTip(f"Orden #{o.id[:8].upper()} · {type_label}")
        dl.addWidget(concept_lbl)
        dl.addWidget(sub_lbl)
        self.table.setCellWidget(row, 1, dw)

        # 2. Monto (alineado a la derecha para comparar de un vistazo)
        amount = QLabel(currency_manager.format_amount(o.total_amount, o.currency))
        amount.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        amount.setStyleSheet("font-size:12px;font-weight:800;color:#0f172a;padding-right:10px;border:none;background:transparent;")
        amount.setToolTip(currency_manager.format_amount(o.total_amount, o.currency))
        aw = QWidget()
        aw.setStyleSheet("background: transparent;")
        al = QHBoxLayout(aw)
        al.setContentsMargins(0, 0, 0, 0)
        al.addWidget(amount)
        self.table.setCellWidget(row, 2, aw)

        # 3. Estado según el tipo de operación
        if o.is_repair:
            st_map = {
                "pending": ("PENDIENTE", "#ffedd5", "#9a3412"),
                "repair_in_progress": ("EN TALLER", "#dbeafe", "#1e40af"),
                "ready_to_deliver": ("LISTO", "#ede9fe", "#5b21b6"),
                "completed": ("ENTREGADO", "#dcfce7", "#065f46"),
                "cancelled": ("CANCELADO", "#f1f5f9", "#475569"),
            }
        else:
            st_map = {
                "pending": ("PENDIENTE", "#ffedd5", "#9a3412"),
                "completed": ("COMPLETADA", "#dcfce7", "#065f46"),
                "cancelled": ("CANCELADA", "#f1f5f9", "#475569"),
                "repair_in_progress": ("EN PROCESO", "#dbeafe", "#1e40af"),
                "ready_to_deliver": ("LISTA", "#ede9fe", "#5b21b6"),
            }
        txt, bg, fg = st_map.get(o.status, ("DESCONOCIDO", "#f1f5f9", "#475569"))
        sw = QWidget()
        sw.setStyleSheet("background: transparent;")
        slay = QHBoxLayout(sw)
        slay.setContentsMargins(6, 6, 6, 6)
        slay.setAlignment(Qt.AlignCenter)
        sb = StatusPill(txt, bg, fg)
        slay.addWidget(sb, 0, Qt.AlignCenter)
        self.table.setCellWidget(row, 3, sw)

        # 4. Fecha en lenguaje natural
        dt = _activity_time_label(o.created_at)
        fl = QLabel(dt)
        fl.setAlignment(Qt.AlignCenter)
        fl.setStyleSheet("color:#64748b;font-size:11px;font-weight:600;border:none;background:transparent;")
        fl.setToolTip(o.created_at.strftime("%d/%m/%Y %H:%M") if o.created_at else "")
        self.table.setCellWidget(row, 4, fl)
        self.table.setRowHeight(row, 46)

    def _on_activity_section_resized(self, index, _old, _new):
        if index == 0:
            self._reelide_activity_names()

    def _reelide_activity_names(self):
        for row in range(self.table.rowCount()):
            widget = self.table.cellWidget(row, 0)
            if not widget:
                continue
            for label in widget.findChildren(QLabel):
                full = getattr(label, "_full_text", None)
                if full:
                    self._elide_label(label, full, self.table.columnWidth(0) - 56)
                    break

    def _on_period_changed(self, _index=None):
        period = self.period_combo.currentData()
        if not period:
            return
        self._period = period
        self.load_data()

    def _store_label(self) -> str:
        store = self._get_store_filter()
        return "Todas las sucursales" if not store else f"Sucursal {store}"

    def _get_store_filter(self):
        """Sucursal efectiva: None significa todas (solo admin)."""
        user = self.current_user
        is_admin = bool(user and getattr(user, "role", "") == "admin")
        if not is_admin:
            return getattr(user, "store_id", None) or "JCEL"
        main_win = self.window()
        if hasattr(main_win, "global_store_filter") and main_win.global_store_filter:
            txt = main_win.global_store_filter.currentText()
            if txt and txt != "Todas":
                return txt
        return None

    def _period_bounds(self, period):
        """Períodos calendario con comparación hasta la fecha.

        Devuelve (inicio_actual, fin_actual, inicio_anterior, fin_anterior).
        Ejemplo: 1–9 de diciembre se compara con 1–9 de noviembre, no con
        el mes anterior completo.
        """
        today = date.today()
        end = datetime.combine(today, time.min) + timedelta(days=1)

        if period == "today":
            start = datetime.combine(today, time.min)
            prev_start = datetime.combine(today - timedelta(days=1), time.min)
            prev_end = start
        elif period == "weekly":
            monday = today - timedelta(days=today.weekday())
            start = datetime.combine(monday, time.min)
            prev_start = start - timedelta(days=7)
            prev_end = end - timedelta(days=7)
        elif period == "quarterly":
            quarter_month = ((today.month - 1) // 3) * 3 + 1
            start = datetime(today.year, quarter_month, 1)
            prev_start = datetime.combine(_add_months(start.date(), -3), time.min)
            span = end - start
            prev_end = min(prev_start + span, start)
        elif period == "yearly":
            start = datetime(today.year, 1, 1)
            prev_start = datetime(today.year - 1, 1, 1)
            span = end - start
            prev_end = min(prev_start + span, start)
        else:  # monthly (valor por defecto)
            start = datetime(today.year, today.month, 1)
            prev_start = datetime.combine(_add_months(start.date(), -1), time.min)
            span = end - start
            prev_end = min(prev_start + span, start)

        return start, end, prev_start, prev_end

    # ── Data Loading ───────────────────────────────────────────────────
    def start_initial_load(self):
        """Llamado por SessionController cuando la ventana ya está visible."""
        if not getattr(self, "_skeleton_enabled", False):
            self.load_data()
            return
        self._skeleton.setGeometry(self.rect())
        self._skeleton.raise_()
        self._skeleton.show()
        self._skeleton_shown_at = monotonic()
        self.load_data()

    def load_data(self):
        """Carga asíncrona del panel; conserva los datos visibles mientras actualiza."""
        store_filter = self._get_store_filter()
        period = self._period
        self._load_token += 1
        token = self._load_token

        if hasattr(self, "btn_refresh"):
            self.btn_refresh.setEnabled(False)
            self.btn_refresh.setText("Actualizando...")
        if not getattr(self, "_skeleton_enabled", False) and hasattr(self, "updated_label"):
            self.updated_label.setText("Actualizando...")

        self._worker = BackgroundLoader(lambda: self._fetch_data(store_filter, period))
        self._worker.loaded.connect(lambda result, t=token: self._on_data_loaded(result, t))
        self._worker.start()

    def _chart_series(self, orders, start, end, to_usd):
        """Agrupa los ingresos según el rango: horas, días, semanas o meses."""
        last_day = (end - timedelta(days=1)).date()
        days = (last_day - start.date()).days + 1

        if days <= 1:
            buckets = [0.0] * 24
            for o in orders:
                if o.created_at:
                    buckets[o.created_at.hour] += to_usd(o)
            return [(f"{h:02d}h", buckets[h]) for h in range(24)]

        if days <= 31:
            current = start.date()
            labels = []
            while current <= last_day:
                labels.append(current)
                current += timedelta(days=1)
            buckets = {d: 0.0 for d in labels}
            for o in orders:
                if o.created_at and o.created_at.date() in buckets:
                    buckets[o.created_at.date()] += to_usd(o)
            return [(_day_label(d), buckets[d]) for d in labels]

        if days <= 120:
            n_weeks = (days + 6) // 7
            buckets = [0.0] * n_weeks
            first = start.date()
            for o in orders:
                if o.created_at:
                    idx = (o.created_at.date() - first).days // 7
                    if 0 <= idx < n_weeks:
                        buckets[idx] += to_usd(o)
            return [(_day_label(first + timedelta(days=7 * i)), buckets[i]) for i in range(n_weeks)]

        labels = []
        year, month = start.year, start.month
        while (year, month) <= (last_day.year, last_day.month):
            labels.append((year, month))
            month += 1
            if month > 12:
                month = 1
                year += 1
        buckets = {key: 0.0 for key in labels}
        for o in orders:
            if o.created_at:
                key = (o.created_at.year, o.created_at.month)
                if key in buckets:
                    buckets[key] += to_usd(o)
        return [(MESES_SHORT[m - 1].lower(), buckets[(y, m)]) for y, m in labels]

    def _fetch_data(self, store_filter, period):
        db = LocalSessionLocal()
        try:
            start, end, prev_start, prev_end = self._period_bounds(period)

            # 1. Querying (Optimized with joinedload)
            from sqlalchemy.orm import joinedload
            q_all = (
                db.query(Order)
                .options(joinedload(Order.items), joinedload(Order.user))
                .filter(
                    Order.status != "cancelled",
                    or_(Order.is_deleted.is_(False), Order.is_deleted.is_(None)),
                )
            )
            if store_filter:
                q_all = q_all.filter(Order.store_id == store_filter)
            all_orders = q_all.all()

            # 2. Filtering actual / previous period
            tw = [o for o in all_orders if o.created_at and start <= o.created_at < end]
            lw = [o for o in all_orders if o.created_at and prev_start <= o.created_at < prev_end]

            tw_completed = [o for o in tw if o.status == "completed"]
            lw_completed = [o for o in lw if o.status == "completed"]
            safe_rate = currency_manager.exchange_rate if currency_manager.exchange_rate and currency_manager.exchange_rate > 0 else 1.0

            def to_usd(order):
                return (order.total_amount or 0) / (safe_rate if order.currency == "NIO" else 1.0)

            # 3. KPI Calculations
            total_rev = sum(to_usd(o) for o in tw_completed)
            total_orders = len(tw)
            total_items = sum(sum((it.quantity or 0) for it in o.items) for o in tw_completed)
            avg_ticket = (total_rev / len(tw_completed)) if tw_completed else 0.0

            rev_lw = sum(to_usd(o) for o in lw_completed)
            lw_count = len(lw)
            lw_items = sum(sum((it.quantity or 0) for it in o.items) for o in lw_completed)
            lw_avg = (rev_lw / len(lw_completed)) if lw_completed else 0

            # 4. Desglose de órdenes del período
            counts = {
                "completed": sum(1 for o in tw if o.status == "completed"),
                "in_shop": sum(1 for o in tw if o.status == "repair_in_progress"),
                "ready": sum(1 for o in tw if o.status == "ready_to_deliver"),
                "pending": sum(1 for o in tw if o.status == "pending"),
            }

            # 5. Ingresos por tipo (solo completadas)
            rev_sales = rev_repairs = rev_recharges = 0.0
            for o in tw_completed:
                value = to_usd(o)
                if o.is_repair:
                    rev_repairs += value
                elif any(getattr(it, "is_recharge", False) for it in o.items):
                    rev_recharges += value
                else:
                    rev_sales += value

            # 6. Activity Table (mismo período que el resto del panel)
            recent = sorted(tw, key=lambda o: o.created_at, reverse=True)[:10]

            # 7. Chart
            chart = self._chart_series(tw_completed, start, end, to_usd)

            # 8. Alertas operativas (no dependen del período)
            low_q = db.query(func.count(Product.id)).filter(
                Product.stock_quantity <= func.coalesce(Product.min_stock, 5),
                or_(Product.is_active == True, Product.is_active.is_(None)),  # noqa: E712
            )
            repairs_q = db.query(func.count(Order.id)).filter(
                Order.is_repair.is_(True),
                Order.status.in_(["pending", "repair_in_progress", "ready_to_deliver"]),
                or_(Order.is_deleted.is_(False), Order.is_deleted.is_(None)),
            )
            ready_q = db.query(func.count(Order.id)).filter(
                Order.is_repair.is_(True),
                Order.status == "ready_to_deliver",
                or_(Order.is_deleted.is_(False), Order.is_deleted.is_(None)),
            )
            if store_filter:
                low_q = low_q.filter(Product.store_id == store_filter)
                repairs_q = repairs_q.filter(Order.store_id == store_filter)
                ready_q = ready_q.filter(Order.store_id == store_filter)

            return {
                "total_rev": total_rev,
                "total_orders": total_orders,
                "total_items": total_items,
                "avg_ticket": avg_ticket,
                "rev_lw": rev_lw,
                "lw_count": lw_count,
                "lw_items": lw_items,
                "lw_avg": lw_avg,
                "recent": recent,
                "chart": chart,
                "donut": (rev_sales, rev_repairs, rev_recharges, total_rev),
                "has_data": bool(tw),
                "counts": counts,
                "alerts": {
                    "low_stock": low_q.scalar() or 0,
                    "repairs": repairs_q.scalar() or 0,
                    "ready": ready_q.scalar() or 0,
                },
                "range_label": _range_label(start, end),
                "prev_label": _short_range_label(prev_start, prev_end),
            }
        finally:
            db.close()

    def _on_data_loaded(self, result, token=None):
        if token is not None and token != self._load_token:
            return  # respuesta de una carga anterior; ya hay otra en curso
        self._overlay.hide_overlay()
        self._hide_skeleton()
        if hasattr(self, "btn_refresh"):
            self.btn_refresh.setEnabled(True)
            self.btn_refresh.setText("Actualizar")
        if isinstance(result, Exception):
            import traceback
            print(f"Error en Dashboard load_data: {result}")
            traceback.print_exc()
            self.updated_label.setText("No se pudieron cargar los datos")
            self.subtitle.setText(f"{self._store_label()} · Revisa la base local e inténtalo de nuevo")
            return
        self._apply_data(result)

    def _hide_skeleton(self):
        """Mantiene el skeleton al menos 450 ms para que la carga se perciba real."""
        if not getattr(self, "_skeleton_enabled", False):
            return
        elapsed = monotonic() - getattr(self, "_skeleton_shown_at", 0.0)
        remaining = max(0, int((0.45 - elapsed) * 1000))
        if remaining > 0:
            QTimer.singleShot(remaining, self._finish_skeleton)
        else:
            self._finish_skeleton()

    def _finish_skeleton(self):
        self._skeleton_enabled = False
        if self._skeleton.isVisible():
            self._skeleton.hide()

    def _apply_data(self, data):
        self._last_data = data
        self.lbl_total_revenue.setText(currency_manager.format(data["total_rev"]))
        self.lbl_total_orders.setText(f"{data['total_orders']:,}")
        self.lbl_total_items.setText(f"{data['total_items']:,}")
        self.lbl_avg_ticket.setText(currency_manager.format(data["avg_ticket"]))

        # Comparación en palabras contra el tramo equivalente anterior
        prev_label = data["prev_label"]

        def set_badge(label, tw_v, lw_v):
            if lw_v > 0:
                p = ((tw_v - lw_v) / lw_v) * 100
                c = "#16a34a" if p >= 0 else "#dc2626"
                label.setText(f"{p:+.1f}% vs {prev_label}")
                label.setStyleSheet(f"font-size:11px;font-weight:700;color:{c};border:none;")
            else:
                label.setText("Sin datos previos")
                label.setStyleSheet("font-size:11px;font-weight:600;color:#94a3b8;border:none;")

        set_badge(self.badge_revenue, data["total_rev"], data["rev_lw"])
        set_badge(self.badge_orders, data["total_orders"], data["lw_count"])
        set_badge(self.badge_items, data["total_items"], data["lw_items"])
        set_badge(self.badge_ticket, data["avg_ticket"], data["lw_avg"])

        counts = data["counts"]
        self.card_orders.setToolTip(
            "Incluye ventas, taller y recargas; excluye canceladas.\n"
            f"Del período: {counts['completed']} completadas · {counts['in_shop']} en taller · "
            f"{counts['ready']} listas · {counts['pending']} pendientes."
        )

        context = f"{self._store_label()} · {data['range_label']} · vs {prev_label}"
        self.subtitle.setText(context)
        self.subtitle.setToolTip(context)
        self.updated_label.setText(f"Actualizado {datetime.now():%H:%M}")

        # Activity Table
        for i in reversed(range(self.table.rowCount())):
            self.table.removeRow(i)
        recent = data["recent"]
        self.table.setRowCount(len(recent))
        self.table.setVisible(bool(recent))
        self._empty.setVisible(not recent)
        for row, o in enumerate(recent):
            self._fill_activity_row(row, o)

        # La tabla crece con su contenido; el scroll es el de la página, no el de la tabla.
        if recent:
            header_h = max(34, self.table.horizontalHeader().sizeHint().height())
            self.table.setFixedHeight(header_h + len(recent) * 46 + 2)
        total_orders = data["total_orders"]
        if not recent:
            self.activity_sub.setText("Sin movimientos en el período")
        elif total_orders > len(recent):
            self.activity_sub.setText(f"Últimos {len(recent)} de {total_orders} movimientos")
        else:
            self.activity_sub.setText(_plural(total_orders, "movimiento en el período", "movimientos en el período"))

        # Line Chart
        self.line_chart.clear()
        chart = data["chart"]
        if chart:
            self.line_chart.add_series(
                "Ingresos cobrados",
                [p[0] for p in chart],
                [p[1] for p in chart],
                "#3b82f6",
            )

        # Donut: ingresos por tipo
        sales, repairs, recharges, total = data["donut"]
        self.donut.clear()
        while self.legend_layout.count():
            it = self.legend_layout.takeAt(0)
            if it.widget():
                w = it.widget()
                w.hide()
                w.setParent(None)
                w.deleteLater()

        slices = []
        if total > 0:
            if sales > 0:
                slices.append((sales, "#3b82f6", "Ventas"))
            if repairs > 0:
                slices.append((repairs, "#db2777", "Taller"))
            if recharges > 0:
                slices.append((recharges, "#d97706", "Recargas"))
            for val, color, label in slices:
                self.legend_layout.addWidget(self._create_legend_item(label, val, color, total))
            self.donut.set_data(slices, currency_manager.format(total), "INGRESOS")
        else:
            self.donut.set_data([(1, "#eef2f7", "")], currency_manager.format(0), "INGRESOS")
            empty_lbl = QLabel("Sin ingresos cobrados en este período")
            empty_lbl.setAlignment(Qt.AlignCenter)
            empty_lbl.setWordWrap(True)
            empty_lbl.setStyleSheet("font-size:12px;color:#94a3b8;font-weight:600;border:none;background:transparent;")
            self.legend_layout.addWidget(empty_lbl)

        self._apply_alerts(data["alerts"])

    def _apply_alerts(self, alerts):
        stock = alerts.get("low_stock", 0)
        repairs = alerts.get("repairs", 0)
        ready = alerts.get("ready", 0)

        def chip(btn, count, text, bg, fg, border, hover):
            if count <= 0:
                btn.hide()
                return
            btn.setText(text)
            btn.setStyleSheet(
                f"QPushButton{{background:{bg};color:{fg};border:1px solid {border};"
                f"border-radius:10px;padding:7px 12px;font-size:12px;font-weight:700;}}"
                f"QPushButton:hover{{background:{hover};}}"
            )
            btn.show()

        chip(
            self.alert_stock,
            stock,
            _plural(stock, "producto con stock bajo", "productos con stock bajo"),
            "#fffbeb", "#b45309", "#fcd34d", "#fef3c7",
        )
        chip(
            self.alert_repairs,
            repairs,
            _plural(repairs, "reparación activa", "reparaciones activas"),
            "#eff6ff", "#1d4ed8", "#bfdbfe", "#dbeafe",
        )
        chip(
            self.alert_ready,
            ready,
            _plural(ready, "lista para entregar", "listas para entregar"),
            "#f5f3ff", "#6d28d9", "#ddd6fe", "#ede9fe",
        )
        self.alert_ok.setVisible(stock <= 0 and repairs <= 0)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "_overlay") and self._overlay.isVisible():
            self._overlay.setGeometry(self.rect())
        if getattr(self, "_skeleton", None) is not None and self._skeleton.isVisible():
            self._skeleton.setGeometry(self.rect())
        if hasattr(self, "table"):
            self._reelide_activity_names()

    # ── Interactive card clicks ────────────────────────────────────────
    def _show_active_repairs(self):
        db = LocalSessionLocal()
        try:
            store_filter = self._get_store_filter()
            q = db.query(Order).filter(
                Order.status.in_(["pending", "repair_in_progress", "ready_to_deliver"]),
                Order.is_repair.is_(True),
                or_(Order.is_deleted.is_(False), Order.is_deleted.is_(None)),
            )
            if store_filter:
                q = q.filter(Order.store_id == store_filter)
            orders = q.all()
            if not orders:
                QMessageBox.information(self, "Taller Libre", "No hay reparaciones activas.")
                return
            if ActiveRepairsDialog(self, orders=orders).exec() == QDialog.Accepted:
                self.load_data()
        finally:
            db.close()

    def _show_low_stock(self):
        db = LocalSessionLocal()
        try:
            store_filter = self._get_store_filter()
            q = db.query(Product).filter(
                Product.stock_quantity <= func.coalesce(Product.min_stock, 5),
                or_(Product.is_active == True, Product.is_active.is_(None)),  # noqa: E712
            )
            if store_filter:
                q = q.filter(Product.store_id == store_filter)
            prods = q.all()
            if not prods:
                QMessageBox.information(self, "Stock OK", "No hay alertas.")
                return
            LowStockDialog(self, products=prods).exec()
        finally:
            db.close()

    # ── Quick action dialogs ──────────────────────────────────────────
    def _open_repair(self):
        store_id = getattr(self.current_user, 'store_id', 'JCEL')
        main_win = self.window()
        if hasattr(main_win, "global_store_filter") and main_win.global_store_filter:
            txt = main_win.global_store_filter.currentText()
            if txt != "Todas":
                store_id = txt
        
        dlg = NewOrderDialog(self, is_repair=True, store_id=store_id)
        if dlg.exec() == QDialog.Accepted and dlg.result_data:
            oid = _create_order(dlg.result_data, force_status="pending", store_id=store_id)
            self.load_data(); _show_invoice(self, oid)

    def _open_phone_sale(self):
        store_id = getattr(self.current_user, 'store_id', 'JCEL')
        main_win = self.window()
        if hasattr(main_win, "global_store_filter") and main_win.global_store_filter:
            txt = main_win.global_store_filter.currentText()
            if txt != "Todas":
                store_id = txt
        
        dlg = NewOrderDialog(self, category_filter=list(POS_EQUIPMENT_CATEGORIES), store_id=store_id)
        if dlg.exec() == QDialog.Accepted and dlg.result_data:
            oid = _create_order(dlg.result_data, force_status="completed", store_id=store_id)
            self.load_data(); _show_invoice(self, oid)

    def _open_recharge(self):
        try:
            assert_operational()
        except RuntimeError as exc:
            QMessageBox.warning(self, "ConexiÃ³n requerida", str(exc))
            return
        dlg = RechargeDialog(self)
        if dlg.exec() == QDialog.Accepted and dlg.result_data:
            db = LocalSessionLocal()
            try:
                d = dlg.result_data
                store_id = getattr(self.current_user, 'store_id', 'JCEL')
                main_win = self.window()
                if hasattr(main_win, "global_store_filter") and main_win.global_store_filter:
                    txt = main_win.global_store_filter.currentText()
                    if txt != "Todas":
                        store_id = txt
                
                vp = db.query(Product).filter(Product.sku == "RECARGA01", Product.store_id == store_id).first()
                if not vp:
                    vp = Product(
                        id=str(uuid.uuid4()), name="Recarga de Saldo", sku="RECARGA01", 
                        price=0.0, stock_quantity=99999, category="general", store_id=store_id
                    )
                    db.add(vp); db.commit()
                
                oid = str(uuid.uuid4())
                db.add(Order(
                    id=oid, user_id=getattr(self.current_user, "id", None), 
                    customer_name="Cliente de Recarga", status="completed", 
                    payment_method=d["payment_method"], total_amount=d["unit_price"], 
                    store_id=store_id, currency=d["currency"],
                    seller_name=d.get("seller_name"),
                ))
                db.add(OrderItem(
                    id=str(uuid.uuid4()), order_id=oid, product_id=vp.id,
                    custom_name=f"{d['operator']} - {d['package_name']}",
                    quantity=1, unit_price=d["unit_price"], is_recharge=True, 
                    operator=d["operator"], phone_number=d["phone"]
                ))
                db.commit(); self.load_data(); _show_invoice(self, oid)
            except Exception as e: db.rollback(); QMessageBox.critical(self, "Error", str(e))
            finally: db.close()

    # ── Quick Dialogs for Stat Cards ──────────────────────────────────
    def _show_orders_info(self):
        db = LocalSessionLocal()
        try:
            store_filter = self._get_store_filter()
            q = (
                db.query(Order)
                .filter(
                    Order.status != "cancelled",
                    or_(Order.is_deleted.is_(False), Order.is_deleted.is_(None)),
                )
                .order_by(Order.created_at.desc())
            )
            if store_filter:
                q = q.filter(Order.store_id == store_filter)
            orders = q.limit(50).all()
            
            d = QDialog(self)
            d.setWindowTitle("Última Actividad de Órdenes")
            d.setMinimumSize(760, 500)
            d.setStyleSheet("""
                QDialog {
                    background-color: #f8fafc;
                }
                QLabel#OrdersInfoTitle {
                    font-size: 20px;
                    font-weight: 800;
                    color: #0f172a;
                }
                QLabel#OrdersInfoSub {
                    font-size: 12px;
                    color: #64748b;
                }
                QFrame#OrdersInfoCard {
                    background: white;
                    border: 1px solid #e2e8f0;
                    border-radius: 14px;
                }
                QTableWidget#OrdersInfoTable {
                    border: none;
                    background: white;
                    color: #0f172a;
                    font-size: 14px;
                    gridline-color: #f1f5f9;
                    alternate-background-color: #f8fafc;
                    selection-background-color: #eff6ff;
                    selection-color: #1d4ed8;
                }
                QTableWidget#OrdersInfoTable::item {
                    border-bottom: 1px solid #f1f5f9;
                    padding: 10px;
                }
                QHeaderView::section {
                    background: #f8fafc;
                    color: #475569;
                    font-weight: 700;
                    font-size: 11px;
                    text-transform: uppercase;
                    border: none;
                    border-bottom: 2px solid #e2e8f0;
                    padding: 10px;
                }
                QPushButton#OrdersInfoCloseBtn {
                    background: #25408f;
                    color: white;
                    border: none;
                    border-radius: 10px;
                    padding: 10px 16px;
                    font-weight: 700;
                    min-width: 110px;
                }
                QPushButton#OrdersInfoCloseBtn:hover {
                    background: #1e3372;
                }
            """)

            l = QVBoxLayout(d)
            l.setContentsMargins(24, 24, 24, 24)
            l.setSpacing(12)

            lbl = QLabel("Actividad reciente de órdenes")
            lbl.setObjectName("OrdersInfoTitle")
            sub = QLabel("Máximo 50 registros")
            sub.setObjectName("OrdersInfoSub")
            l.addWidget(lbl)
            l.addWidget(sub)

            card = QFrame()
            card.setObjectName("OrdersInfoCard")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(12, 12, 12, 12)

            t = QTableWidget(len(orders), 4)
            t.setObjectName("OrdersInfoTable")
            t.setHorizontalHeaderLabels(["ID / Ref", "Cliente", "Total", "Hora"])
            t.setAlternatingRowColors(True)
            t.verticalHeader().setVisible(False)
            t.setShowGrid(False)
            t.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
            t.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
            t.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
            t.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
            for i, o in enumerate(orders):
                t.setItem(i, 0, QTableWidgetItem(f"#{o.id[:8].upper()}"))
                t.setItem(i, 1, QTableWidgetItem(o.customer_name))
                t.setItem(i, 2, QTableWidgetItem(currency_manager.format_amount(o.total_amount, o.currency)))
                t.setItem(i, 3, QTableWidgetItem(o.created_at.strftime("%H:%M")))
                t.setRowHeight(i, 40)
            t.setEditTriggers(QTableWidget.NoEditTriggers)
            card_layout.addWidget(t)
            l.addWidget(card)

            btn = QPushButton("Cerrar")
            btn.setObjectName("OrdersInfoCloseBtn")
            btn.clicked.connect(d.accept)
            l.addWidget(btn, alignment=Qt.AlignRight)
            d.exec()
        finally: db.close()

    def _show_items_info(self):
        db = LocalSessionLocal()
        try:
            store_filter = self._get_store_filter()
            q = (
                db.query(OrderItem, Order)
                .join(Order)
                .filter(
                    Order.status != "cancelled",
                    or_(Order.is_deleted.is_(False), Order.is_deleted.is_(None)),
                )
                .order_by(Order.created_at.desc())
            )
            if store_filter:
                q = q.filter(Order.store_id == store_filter)
            items = q.limit(50).all()
            
            d = QDialog(self)
            d.setWindowTitle("Historial de Items")
            d.setMinimumSize(760, 500)
            d.setStyleSheet("""
                QDialog { background-color: #f8fafc; }
                QLabel#ItemsInfoTitle { font-size: 20px; font-weight: 800; color: #0f172a; }
                QLabel#ItemsInfoSub { font-size: 12px; color: #64748b; }
                QFrame#ItemsInfoCard {
                    background: white;
                    border: 1px solid #e2e8f0;
                    border-radius: 14px;
                }
                QTableWidget#ItemsInfoTable {
                    border: none;
                    background: white;
                    color: #0f172a;
                    font-size: 14px;
                    gridline-color: #f1f5f9;
                    alternate-background-color: #f8fafc;
                    selection-background-color: #eff6ff;
                    selection-color: #1d4ed8;
                }
                QTableWidget#ItemsInfoTable::item {
                    border-bottom: 1px solid #f1f5f9;
                    padding: 10px;
                }
                QHeaderView::section {
                    background: #f8fafc;
                    color: #475569;
                    font-weight: 700;
                    font-size: 11px;
                    text-transform: uppercase;
                    border: none;
                    border-bottom: 2px solid #e2e8f0;
                    padding: 10px;
                }
                QPushButton#ItemsInfoCloseBtn {
                    background: #25408f;
                    color: white;
                    border: none;
                    border-radius: 10px;
                    padding: 10px 16px;
                    font-weight: 700;
                    min-width: 110px;
                }
                QPushButton#ItemsInfoCloseBtn:hover {
                    background: #1e3372;
                }
            """)
            l = QVBoxLayout(d)
            l.setContentsMargins(24,24,24,24)
            l.setSpacing(12)
            lbl = QLabel("Historial de items")
            lbl.setObjectName("ItemsInfoTitle")
            sub = QLabel("Máximo 50 registros")
            sub.setObjectName("ItemsInfoSub")
            l.addWidget(lbl)
            l.addWidget(sub)

            card = QFrame()
            card.setObjectName("ItemsInfoCard")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(12, 12, 12, 12)
            t = QTableWidget(len(items), 4); t.setHorizontalHeaderLabels(["Producto", "Cantidad", "Precio Unit.", "Fecha"])
            t.setObjectName("ItemsInfoTable")
            t.setAlternatingRowColors(True)
            t.verticalHeader().setVisible(False)
            t.setShowGrid(False)
            t.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
            t.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
            t.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
            t.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
            for i, (oi, o) in enumerate(items):
                t.setItem(i, 0, QTableWidgetItem(oi.custom_name or (oi.product.name if getattr(oi, 'product', None) else "Desc. manual")))
                t.setItem(i, 1, QTableWidgetItem(str(oi.quantity)))
                t.setItem(i, 2, QTableWidgetItem(currency_manager.format_amount(oi.unit_price, o.currency)))
                t.setItem(i, 3, QTableWidgetItem(o.created_at.strftime("%H:%M")))
                t.setRowHeight(i, 40)
            t.setEditTriggers(QTableWidget.NoEditTriggers)
            card_layout.addWidget(t)
            l.addWidget(card)
            btn = QPushButton("Cerrar")
            btn.setObjectName("ItemsInfoCloseBtn")
            btn.clicked.connect(d.accept)
            l.addWidget(btn, alignment=Qt.AlignRight)
            d.exec()
        finally: db.close()

