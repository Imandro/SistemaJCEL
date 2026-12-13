"""Iconos vectoriales del sidebar, dibujados con QPainter (sin emojis ni dependencias)."""

from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QBrush, QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

SIZE = 24
IDLE = "#64748b"
ACTIVE = "#60a5fa"


def make_icon(kind, color=IDLE):
    pix = QPixmap(SIZE, SIZE)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    pen = QPen(QColor(color))
    pen.setWidthF(1.7)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)

    if kind == "dashboard":
        for x, y in ((3, 3), (13, 3), (3, 13), (13, 13)):
            p.drawRoundedRect(QRectF(x, y, 8, 8), 2, 2)
    elif kind == "inventory":
        p.drawRoundedRect(QRectF(3, 6, 18, 15), 2, 2)
        p.drawLine(3, 10, 21, 10)
        p.drawLine(12, 6, 12, 10)
        p.drawLine(8, 6, 12, 3)
        p.drawLine(16, 6, 12, 3)
    elif kind == "cellphone":
        p.drawRoundedRect(QRectF(7, 2, 10, 20), 2.5, 2.5)
        p.drawLine(10, 4, 14, 4)
        p.drawEllipse(QRectF(11.2, 18.6, 1.6, 1.6))
    elif kind == "recharge":
        p.drawRoundedRect(QRectF(7, 2, 10, 20), 2.5, 2.5)
        p.drawLine(10, 4, 14, 4)
        path = QPainterPath()
        path.moveTo(13.5, 8)
        path.lineTo(9.5, 13)
        path.lineTo(12.5, 13)
        path.lineTo(10.5, 18)
        path.lineTo(15, 12)
        path.lineTo(12, 12)
        path.closeSubpath()
        p.drawPath(path)
    elif kind == "repair":
        p.drawEllipse(QRectF(2, 2, 13, 13))
        p.drawLine(13, 13, 21, 21)
        p.drawLine(19, 19, 22, 16)
        p.drawLine(16, 19, 19, 22)
    elif kind == "stats":
        p.drawLine(4, 20, 20, 20)
        p.drawLine(4, 20, 4, 4)
        for x, h in ((8, 8), (13, 13), (18, 17)):
            p.drawRoundedRect(QRectF(x, 20 - h, 3, h), 1, 1)
    elif kind == "settings":
        p.drawEllipse(QRectF(9, 9, 6, 6))
        for i in range(8):
            import math
            a = i * 45.0
            x1 = 12 + 8 * math.cos(math.radians(a))
            y1 = 12 + 8 * math.sin(math.radians(a))
            x2 = 12 + 11 * math.cos(math.radians(a))
            y2 = 12 + 11 * math.sin(math.radians(a))
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
    elif kind == "help":
        p.drawEllipse(QRectF(2, 2, 20, 20))
        path = QPainterPath()
        path.moveTo(9, 9)
        path.arcTo(QRectF(8, 6, 8, 8), 180, 150)
        p.drawPath(path)
        p.drawEllipse(QRectF(10.8, 16.4, 2.4, 2.4))
    elif kind == "sync":
        p.drawArc(QRectF(3, 3, 18, 18), 40, 280)
        p.drawArc(QRectF(3, 3, 18, 18), 220, 80)
        triangle = QPolygonF([
            QPointF(19, 8), QPointF(22, 12), QPointF(16, 12),
        ])
        p.setBrush(QBrush(QColor(color)))
        p.setPen(Qt.NoPen)
        p.drawPolygon(triangle)
    elif kind == "logout":
        p.drawRoundedRect(QRectF(3, 4, 11, 16), 2, 2)
        p.drawLine(9, 12, 21, 12)
        p.drawLine(17, 8, 21, 12)
        p.drawLine(17, 16, 21, 12)
    elif kind == "exit":
        p.drawEllipse(QRectF(3, 3, 18, 18))
        p.drawLine(9, 9, 15, 15)
        p.drawLine(15, 9, 9, 15)
    else:
        p.drawEllipse(QRectF(4, 4, 16, 16))

    p.end()
    return QIcon(pix)


ICONS = {
    "dashboard": "dashboard",
    "inventory": "inventory",
    "cellphones": "cellphone",
    "cellphone_sales": "cellphone",
    "recharges": "recharge",
    "repairs": "repair",
    "stats": "stats",
    "settings": "settings",
    "help": "help",
    "sync": "sync",
    "logout": "logout",
    "exit": "exit",
}


def nav_icon(kind, color=IDLE):
    return make_icon(ICONS.get(kind, kind), color)
