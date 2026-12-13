"""QR payloads and printable stickers for physical device units."""

from __future__ import annotations

import io
import json
import os
from pathlib import Path
from typing import Any

QR_PREFIX = "jcel-device:"


def _safe(value: Any) -> str | None:
    text = str(value).strip() if value is not None else ""
    return text or None


def _tests(value: Any) -> dict[str, bool] | None:
    """Keep the functional checklist in the QR payload when it is valid JSON."""
    if not value:
        return None
    if isinstance(value, dict):
        parsed = value
    else:
        try:
            parsed = json.loads(value)
        except (TypeError, ValueError):
            return None
    if not isinstance(parsed, dict):
        return None
    return {str(key): bool(item) for key, item in parsed.items()}


def build_payload(device, product) -> str:
    """Return a compact payload readable by the native app and web dashboard."""
    data = {
        "v": 1,
        "type": "device",
        "token": device.qr_token,
        "name": _safe(getattr(product, "name", None)),
        "brand": _safe(getattr(product, "brand", None)),
        "imei1": _safe(device.imei1),
        "imei2": _safe(device.imei2),
        "serial": _safe(device.serial_number),
        "storage": _safe(device.storage),
        "color": _safe(device.color),
        "battery": device.battery_health,
        "condition": _safe(device.condition_grade),
        "condition_notes": _safe(device.condition_notes),
        "functional_tests": _tests(device.functional_tests),
        "carrier": _safe(device.carrier),
        "unlocked": bool(device.is_unlocked),
        "activation_lock": bool(device.activation_lock),
        "accessories": _safe(device.accessories),
        "status": _safe(device.status),
        "warranty": _safe(device.warranty_period),
        "location": _safe(device.location),
        "sale_price": device.sale_price,
    }
    compact = {key: value for key, value in data.items() if value not in (None, "")}
    return QR_PREFIX + json.dumps(compact, ensure_ascii=False, separators=(",", ":"))


def parse_payload(raw: str | None) -> dict[str, Any] | None:
    """Parse a QR payload or a direct token without touching the database."""
    text = (raw or "").strip()
    if not text:
        return None
    if text.startswith("jcel://device/"):
        token = text.rsplit("/", 1)[-1].strip()
        return {"type": "device", "token": token} if token else None
    if text.startswith(QR_PREFIX):
        text = text[len(QR_PREFIX) :]
    try:
        value = json.loads(text)
    except (TypeError, ValueError):
        # A raw token is useful with simple handheld scanners.
        return {"type": "device", "token": text} if len(text) >= 16 else None
    if not isinstance(value, dict) or value.get("type") not in (None, "device"):
        return None
    token = str(value.get("token") or "").strip()
    return {**value, "type": "device", "token": token} if token else None


def extract_device_token(raw: str | None) -> str | None:
    parsed = parse_payload(raw)
    return parsed.get("token") if parsed else None


def _qr_image(device, product):
    try:
        import qrcode
    except ImportError as exc:  # friendly error if an old venv was not upgraded
        raise RuntimeError("Falta la dependencia qrcode. Ejecute: pip install -r requirements.txt") from exc
    qr = qrcode.QRCode(version=None, box_size=10, border=3, error_correction=qrcode.constants.ERROR_CORRECT_M)
    qr.add_data(build_payload(device, product))
    qr.make(fit=True)
    return qr.make_image(fill_color="black", back_color="white").convert("RGB")


def save_qr_png(device, product, path: str | os.PathLike[str]) -> str:
    """Save the QR plus a small device name below it for compact stickers."""
    from PIL import Image, ImageDraw, ImageFont

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    qr_image = _qr_image(device, product)
    caption = str(getattr(product, "name", "Equipo") or "Equipo")
    try:
        font = ImageFont.load_default()
    except Exception:
        font = None
    canvas = Image.new("RGB", (qr_image.width, qr_image.height + 42), "white")
    canvas.paste(qr_image, (0, 0))
    draw = ImageDraw.Draw(canvas)
    clipped = caption if len(caption) <= 34 else caption[:31] + "..."
    bbox = draw.textbbox((0, 0), clipped, font=font)
    draw.text(((canvas.width - (bbox[2] - bbox[0])) / 2, qr_image.height + 10), clipped, fill="black", font=font)
    canvas.save(target, format="PNG")
    return str(target)


def render_sticker_pdf(device, product, path: str | os.PathLike[str], width_mm: float = 50, height_mm: float = 30) -> str:
    """Render one compact sticker with the QR and a small device name below it."""
    from PySide6.QtCore import QMarginsF, QRectF, QSizeF, Qt
    from PySide6.QtGui import QFont, QFontMetrics, QImage, QPainter, QPen
    from PySide6.QtGui import QPageLayout, QPageSize
    from PySide6.QtPrintSupport import QPrinter

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    pil_image = _qr_image(device, product)
    buffer = io.BytesIO()
    pil_image.save(buffer, format="PNG")
    image = QImage.fromData(buffer.getvalue(), "PNG")
    if image.isNull():
        raise RuntimeError("No se pudo preparar la imagen QR")

    printer = QPrinter(QPrinter.HighResolution)
    printer.setOutputFormat(QPrinter.PdfFormat)
    printer.setOutputFileName(str(target))
    page_size = QPageSize(QSizeF(float(width_mm), float(height_mm)), QPageSize.Millimeter)
    printer.setPageLayout(QPageLayout(page_size, QPageLayout.Portrait, QMarginsF(0, 0, 0, 0)))

    painter = QPainter(printer)
    try:
        page = printer.pageRect(QPrinter.DevicePixel)
        margin = max(5, int(min(page.width(), page.height()) * 0.04))
        label = str(getattr(product, "name", "Equipo") or "Equipo")
        imei = str(getattr(device, "imei1", "") or "")
        caption = label if not imei else f"{label} · {imei[-6:]}"
        qr_size = min(page.width() - 2 * margin, int(page.height() * 0.72))
        qr_rect = QRectF(
            page.left() + (page.width() - qr_size) / 2,
            page.top() + margin,
            qr_size,
            qr_size,
        )
        painter.drawImage(qr_rect, image)
        painter.setPen(QPen())
        font = QFont("Arial", max(5, int(page.height() * 0.08)))
        font.setBold(True)
        painter.setFont(font)
        text_rect = QRectF(page.left() + margin, qr_rect.bottom() + 2, page.width() - 2 * margin, page.height() - qr_rect.bottom() - margin)
        caption = QFontMetrics(font).elidedText(caption, Qt.TextElideMode.ElideRight, int(text_rect.width()))
        painter.drawText(text_rect, int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter), caption)
    finally:
        painter.end()
    return str(target)
