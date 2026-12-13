"""
InvoiceDialog
=============
Generates and displays a professional digital invoice with the JCEL logo.
Supports printing via QPrinter and PDF export.
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QTextEdit, QSizePolicy, QMessageBox, QFrame, QScrollArea,
    QWidget, QInputDialog,
)
from PySide6.QtPrintSupport import QPrinter, QPrintDialog, QPrinterInfo
from PySide6.QtCore import Qt, QSettings, QMarginsF, QSizeF
from PySide6.QtGui import QTextDocument, QPageSize, QPageLayout

from typing import Optional

from app.utils.currency import currency_manager
from app.core.config import settings
from pathlib import Path
from datetime import datetime, timezone
from html import escape as _escape

# ──────────────────────────────────────────────────────────────────────────────
# Invoice Dialog Helpers
# ──────────────────────────────────────────────────────────────────────────────

from app.utils.paths import get_base_path


def _thermal_paper_width_mm() -> int:
    qsettings = QSettings(settings.APP_NAME, "Settings")
    width = qsettings.value("thermal_paper_width_mm", 58, type=int)
    return 80 if width == 80 else 58

def _logo_tag(max_width: str = "120px", height: str = "auto") -> str:
    """Return an <img> tag with the logo embedded as base64, or nothing.

    QTextDocument ignora max-width en CSS, así que calculamos ancho/alto
    explícitos (atributos width/height) para que el logo no ensanche el
    ticket de 58 mm.
    """
    import os
    logo_path = os.path.join(get_base_path(), "app", "assets", "logo.png")

    if os.path.exists(logo_path):
        import base64
        with open(logo_path, "rb") as f:
            data = f.read()
        b64 = base64.b64encode(data).decode()

        out_w, out_h = None, None
        try:
            from PySide6.QtGui import QImage

            img = QImage.fromData(data)
            if not img.isNull() and img.width() > 0 and img.height() > 0:
                max_w = int(str(max_width).lower().replace("px", "")) if "px" in str(max_width) else img.width()
                if "px" in str(height):
                    max_h = int(str(height).lower().replace("px", ""))
                else:
                    max_h = round(img.height() * max_w / img.width())
                scale = min(max_w / img.width(), max_h / img.height(), 1.0)
                out_w = max(1, round(img.width() * scale))
                out_h = max(1, round(img.height() * scale))
        except Exception:
            pass

        dims = f'width="{out_w}" height="{out_h}" ' if out_w and out_h else ""
        return (
            f'<img src="data:image/png;base64,{b64}" {dims}'
            f'class="logo-img" style="height:{height};max-width:{max_width};'
            f'object-fit:contain;display:block;margin:0 auto 8px;" alt="Logo" />'
        )
    return f'<div class="wordmark">JCEL</div>'


def _resolve_seller_display(order) -> Optional[str]:
    """Optional custom seller name, else logged-in user; omit when nothing to show."""
    if not order:
        return None
    custom = (getattr(order, "seller_name", None) or "").strip()
    if custom:
        return custom
    u = getattr(order, "user", None)
    if u is not None:
        fn = (getattr(u, "full_name", None) or "").strip()
        if fn:
            return fn
        un = getattr(u, "username", None)
        if un:
            return str(un).strip()
    return None


def _display_datetime(value) -> datetime:
    """Convierte created_at (UTC naive) a hora local para mostrarla en el recibo.

    Las órdenes guardan `datetime.utcnow()`; imprimir ese valor tal cual
    adelantaría la fecha/hora del ticket. Si no hay fecha, usa ahora.
    """
    if not value:
        return datetime.now()
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc).astimezone().replace(tzinfo=None)
    return value.astimezone().replace(tzinfo=None)


def _configure_thermal_printer(printer, width_mm: int):
    """Aplica ancho y márgenes de papel térmico (58/80 mm) a un QPrinter."""
    page_size = QPageSize(QSizeF(width_mm, 297), QPageSize.Millimeter)
    side_margin = 2.0 if width_mm == 58 else 3.0
    printer.setPageSize(page_size)
    printer.setPageLayout(
        QPageLayout(
            page_size,
            QPageLayout.Portrait,
            QMarginsF(side_margin, 3.0, side_margin, 8.0),
        )
    )


def _document_for_print(html_text: str, is_thermal: bool, width_mm: int) -> QTextDocument:
    """QTextDocument listo para imprimir; el ancho térmico se fuerza solo ahí."""
    doc = QTextDocument()
    doc.setHtml(html_text)
    if is_thermal:
        # 58 mm ≈ 164 pt y 80 mm ≈ 220 pt a 72 dpi.
        target_pt = 164 if width_mm == 58 else 220
        doc.setTextWidth(target_pt)
        doc.setPageSize(QSizeF(target_pt, -1))
    return doc


def _printer_settings() -> dict:
    qs = QSettings(settings.APP_NAME, "Settings")
    name = str(qs.value("default_printer_name", "") or "").strip()
    try:
        copies = int(qs.value("print_copies", 1))
    except (TypeError, ValueError):
        copies = 1
    use_dialog = qs.value("print_use_dialog", False, type=bool)
    return {
        "name": name,
        "copies": max(1, min(copies, 20)),
        "use_dialog": bool(use_dialog),
    }


def _remember_printer(printer: QPrinter):
    qs = QSettings(settings.APP_NAME, "Settings")
    name = (printer.printerName() or "").strip()
    if name:
        qs.setValue("default_printer_name", name)
    qs.sync()


def _apply_printer_defaults(printer: QPrinter, copies: int | None = None):
    cfg = _printer_settings()
    name = cfg["name"]
    if name:
        available = {p.printerName() for p in QPrinterInfo.availablePrinters()}
        if name in available:
            printer.setPrinterName(name)
    if copies is None:
        copies = cfg["copies"]
    try:
        printer.setCopyCount(max(1, min(int(copies), 20)))
    except Exception:
        pass
    return cfg


def _build_html(order, items) -> str:
    qsettings = QSettings(settings.APP_NAME, "Settings")
    is_thermal = qsettings.value("use_thermal_printer", False, type=bool)
    logo_w = "80px" if is_thermal else "160px"
    logo_h = "20px" if is_thermal else "48px"
    logo = _logo_tag(max_width=logo_w, height=logo_h)
    order_date = _display_datetime(getattr(order, "created_at", None)).strftime("%d/%m/%Y %I:%M %p")
    invoice_num = f"FAC-{order.id[:8].upper()}"

    is_recharge = any(getattr(i, "is_recharge", False) for i in items)
    is_repair = bool(getattr(order, "is_repair", False))

    if is_repair:
        doc_title = "Comprobante de retiro"
    elif is_recharge:
        doc_title = "Recarga telefónica"
    else:
        doc_title = "Factura"

    rows_html = ""
    subtotal = 0.0
    for item in items:
        line_total = item.unit_price * item.quantity
        subtotal += line_total

        attrs = []
        if getattr(item, "color", None):
            attrs.append(f"Color: {_escape(str(item.color))}")
        if getattr(item, "storage", None):
            attrs.append(_escape(str(item.storage)))
        if getattr(item, "battery_health", None):
            attrs.append(f"Bat: {_escape(str(item.battery_health))}")
        if getattr(item, "condition", None):
            attrs.append(f"Cond: {_escape(str(item.condition))}")
        if getattr(item, "imei_serial", None):
            attrs.append(f"IMEI/Serie: {_escape(str(item.imei_serial))}")
        if getattr(item, "passcode", None):
            attrs.append(f"Contraseña: {_escape(str(item.passcode))}")
        if getattr(item, "accessories", None):
            attrs.append(f"Accesorios: {_escape(str(item.accessories))}")
        if getattr(item, "fault", None):
            attrs.append(f"Falla: {_escape(str(item.fault))}")
        if getattr(item, "is_recharge", False):
            attrs.append(f"Operador: {_escape(str(getattr(item, 'operator', 'N/A')))}")
            attrs.append(f"Tel: {_escape(str(getattr(item, 'phone_number', 'N/A')))}")
        if getattr(item, "warranty_period", None):
            attrs.append(f"Garantía: {_escape(str(item.warranty_period))}")

        attr_html = ""
        if attrs:
            attr_html = (
                f"<div class=\"la line-attrs\">{' · '.join(attrs)}</div>"
            )

        product_name = getattr(item, "custom_name", None)
        if not product_name:
            product_name = (
                item.product.name
                if hasattr(item, "product") and item.product
                else getattr(item, "name", "Producto")
            )
        product_name = _escape(str(product_name))

        rows_html += f"""
        <tr>
            <td class="cq col-qty">{item.quantity}</td>
            <td class="cd col-desc">
                <div class="ln line-name">{product_name}</div>
                {attr_html}
            </td>
            <td class="ca col-amt">{currency_manager.format_amount(line_total, order.currency)}</td>
        </tr>"""

    total = float(order.total_amount) if hasattr(order, "total_amount") and order.total_amount is not None else subtotal
    payment = _escape(str(getattr(order, "payment_method", "Efectivo") or "Efectivo"))
    advance = float(getattr(order, "advance_payment", 0) or 0)
    balance = max(0.0, total - advance)
    is_completed = (getattr(order, "status", "") or "") == "completed"
    currency = getattr(order, "currency", "NIO") or "NIO"

    subtotal_str = currency_manager.format_amount(subtotal, currency)
    total_str = currency_manager.format_amount(total, currency)
    advance_str = currency_manager.format_amount(advance, currency)
    balance_str = currency_manager.format_amount(balance, currency)
    show_advance = advance > 0
    show_balance = is_repair and not is_completed and balance > 0

    qsettings = QSettings(settings.APP_NAME, "Settings")
    is_thermal = qsettings.value("use_thermal_printer", False, type=bool)
    store_name = _escape(str(qsettings.value("store_name", "JCEL") or "JCEL"))
    store_address = _escape(str(qsettings.value(
        "store_address", "De la alcaldía municipal 1c al sur, Somoto 34000"
    )))
    store_phone = _escape(str(qsettings.value("store_phone", "8424 3312")))
    store_ruc = _escape(str(qsettings.value("store_ruc", "3213005790001C")))
    footer_note = _escape(str(qsettings.value("receipt_footer_note", "Gracias por preferirnos") or "Gracias por preferirnos"))
    customer = _escape(str(getattr(order, "customer_name", "") or "Sin cliente"))
    store_id = _escape(str(getattr(order, "store_id", "") or "—"))
    status_label = _escape(
        str(getattr(order, "status", "completed") or "completed").replace("_", " ").title()
    )

    thermal_width_mm = _thermal_paper_width_mm()
    page_pad = "12px 8px 18px" if is_thermal and thermal_width_mm == 58 else ("14px 12px 20px" if is_thermal else "36px 32px 48px")
    page_max = "220px" if is_thermal and thermal_width_mm == 58 else ("300px" if is_thermal else "400px")
    fs_meta = "11px" if is_thermal else "12px"
    fs_small = "10px" if is_thermal else "11px"
    fs_amount = "9px" if is_thermal and thermal_width_mm == 58 else "10px" if is_thermal else "12px"

    seller = _resolve_seller_display(order)
    seller_row = ""
    seller_tr = ""
    if seller:
        seller_esc = _escape(seller)
        seller_row = f"""
    <div class="meta-row">
      <span class="meta-k">Vendedor</span>
      <span class="meta-v">{seller_esc}</span>
    </div>"""
        seller_tr = (
            f'<tr><td class="mk">Vendedor</td>'
            f'<td class="mv">{seller_esc}</td></tr>'
        )

    notice_block = ""
    if getattr(order, "is_repair", False):
        notice_block = """
    <div class="nt notice">
      Sin este comprobante no se entregará el equipo.
    </div>"""

    thermal_advance_line = (
        f'<tr><td class="sk">Abono</td><td class="sv">{advance_str}</td></tr>'
        if show_advance else ""
    )
    thermal_balance_line = (
        f'<tr><td class="sk">Saldo pendiente</td><td class="sv">{balance_str}</td></tr>'
        if show_balance else ""
    )
    a4_advance_line = (
        f'<div class="sum-row"><span>Abono</span><span>{advance_str}</span></div>'
        if show_advance else ""
    )
    a4_balance_line = (
        f'<div class="sum-row"><span>Saldo pendiente</span><span>{balance_str}</span></div>'
        if show_balance else ""
    )

    if is_thermal:
        html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  * {{ margin:0; padding:0; box-sizing:border-box; }}
  body {{
    font-family: 'Consolas', 'Courier New', monospace;
    font-size: 10px;
    color: #000;
    background: #fff;
    padding: 0;
    line-height: 1.2;
  }}
  .sheet {{ width: 100%; }}
  .center {{ text-align: center; }}
  .hdr {{ border-bottom: 1px dashed #000; padding-bottom: 1px; margin-bottom: 1px; text-align:center; }}
  .hdr img {{ max-width: 60px !important; height: auto !important; max-height: 20px !important; }}
  .sn {{ font-weight: bold; font-size: 13px; }}
  .si {{ font-size: 10px; line-height: 1.2; }}
  .dt {{ font-weight: bold; text-transform: uppercase; font-size: 11px; margin: 3px 0; text-align:center; }}
  .meta {{ width: 100%; border-collapse: collapse; margin-bottom: 2px; font-size: 10px; }}
  .meta td {{ padding: 1px 0; vertical-align: top; line-height: 1.2; }}
  .mk {{ padding-right: 6px; }}
  .mv {{ text-align: right; }}
  .tbl {{ width: 100%; border-collapse: collapse; margin: 1px 0; table-layout: fixed; }}
  .tbl th {{ text-align: left; font-size: 11px; border-bottom: 1px dashed #000; padding: 2px 0; }}
  .tbl th.r {{ text-align: right; }}
  .tbl td {{ padding: 4px 0; vertical-align: top; font-size: 11px; border-bottom: 1px dotted #ccc; }}
  .tbl .cq {{ width: 15%; text-align: center; padding-right: 4px; }}
  .tbl .cd {{ width: 55%; padding-right: 4px; }}
  .tbl .ca {{ width: 30%; text-align: right; white-space: nowrap; padding-left: 2px; font-size: {fs_amount}; }}
  .tbl .ln {{ font-weight: bold; font-size: 11px; }}
  .tbl .la {{ font-size: 9px; color: #333; }}
  .tbl .ln, .tbl .la {{ overflow-wrap: anywhere; word-break: break-word; }}
  .tb {{ margin-top: 4px; border-top: 1px dashed #000; padding-top: 4px; text-align: right; }}
  .sums {{ width: 100%; border-collapse: collapse; font-size: 10px; margin-bottom: 1px; }}
  .sums td {{ padding: 1px 0; }}
  .sv {{ text-align: right; }}
  .tl {{ font-size: 11px; font-weight: bold; margin-top: 2px; }}
  .ta {{ font-size: 18px; font-weight: 900; }}
  .ft {{ text-align:center; margin-top: 6px; font-size: 10px; }}
  .nt {{ margin-top: 4px; font-size: 10px; border: 1px dashed #000; padding: 3px; }}
</style>
</head>
<body>
  <div class="sheet">
    <div class="hdr">
      {logo}
      <div class="sn">{store_name}</div>
      <div class="si">RUC {store_ruc}</div>
      <div class="si">{store_address} · Tel. {store_phone}</div>
    </div>
    <div class="dt">{doc_title}</div>
    <table class="meta">
      <tr><td class="mk">Doc</td><td class="mv">{invoice_num}</td></tr>
      <tr><td class="mk">Fecha</td><td class="mv">{order_date}</td></tr>
      <tr><td class="mk">Pago</td><td class="mv">{payment}</td></tr>
      <tr><td class="mk">Cliente</td><td class="mv">{customer}</td></tr>
      <tr><td class="mk">Sucursal</td><td class="mv">{store_id}</td></tr>
      {seller_tr}
    </table>
    <table class="tbl">
      <thead><tr>
        <th class="cq">Ud</th>
        <th class="cd">Artículo</th>
        <th class="r ca">Imp</th>
      </tr></thead>
      <tbody>{rows_html}</tbody>
    </table>
    <div class="tb">
      <table class="sums" width="100%">
        <tr><td class="sk">Subtotal</td><td class="sv">{subtotal_str}</td></tr>
        {thermal_advance_line}
        {thermal_balance_line}
      </table>
      <div class="tl">TOTAL</div>
      <div class="ta">{total_str}</div>
    </div>
    {notice_block}
    <div class="ft">{footer_note}</div>
  </div>
</body>
</html>"""
        return html

    html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  * {{ margin:0; padding:0; box-sizing:border-box; }}
  body {{
    font-family: 'SF Pro Text', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto,
      'Helvetica Neue', Arial, sans-serif;
    font-size: {fs_meta};
    color: #1d1d1f;
    background: #f5f5f7;
    -webkit-font-smoothing: antialiased;
    text-align: center;
  }}
  .sheet {{
    max-width: {page_max};
    margin: 0 auto;
    background: #ffffff;
    padding: {page_pad};
    text-align: left;
    border-radius: 12px;
    box-shadow: 0 1px 3px rgba(0,0,0,0.06);
  }}
  .wordmark {{
    font-size: 22px;
    font-weight: 600;
    letter-spacing: -0.02em;
    color: #1d1d1f;
    text-align: center;
    margin-bottom: 8px;
  }}
  .store-block {{
    text-align: center;
    margin-bottom: 20px;
    padding-bottom: 18px;
    border-bottom: 1px solid #e8e8ed;
  }}
  .store-name {{
    font-size: 15px;
    font-weight: 600;
    letter-spacing: -0.01em;
    color: #1d1d1f;
    margin-bottom: 4px;
  }}
  .store-ruc {{
    font-size: {fs_small};
    color: #86868b;
    margin-bottom: 6px;
  }}
  .store-addr {{
    font-size: {fs_small};
    color: #6e6e73;
    line-height: 1.45;
  }}
  .doc-title {{
    text-align: center;
    font-size: {"13px" if is_thermal else "15px"};
    font-weight: 600;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    color: #1d1d1f;
    margin: 0 0 18px;
    padding-bottom: 14px;
    border-bottom: 1px solid #e8e8ed;
  }}
  .meta-row {{
    display: table;
    width: 100%;
    font-size: {fs_meta};
    margin-bottom: 8px;
    line-height: 1.35;
  }}
  .meta-k {{
    display: table-cell;
    width: 38%;
    color: #86868b;
    font-weight: 500;
    vertical-align: top;
    padding-right: 8px;
  }}
  .meta-v {{
    display: table-cell;
    color: #1d1d1f;
    font-weight: 500;
    text-align: right;
    vertical-align: top;
  }}
  .lines {{
    width: 100%;
    border-collapse: collapse;
    margin: 18px 0 8px;
    font-size: {fs_meta};
  }}
  .lines th {{
    text-align: left;
    font-size: {fs_small};
    font-weight: 600;
    color: #86868b;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    padding: 8px 0 10px;
    border-bottom: 1px solid #e8e8ed;
  }}
  .lines th.amt {{ text-align: right; }}
  .lines td {{
    padding: 12px 0;
    vertical-align: top;
    border-bottom: 1px solid #f5f5f7;
  }}
  .col-qty {{
    width: 14%;
    text-align: center;
    color: #6e6e73;
    font-weight: 500;
  }}
  .line-name {{ font-weight: 600; color: #1d1d1f; }}
  .line-attrs {{
    font-size: {fs_small};
    color: #86868b;
    margin-top: 4px;
    line-height: 1.4;
  }}
  .col-amt {{
    text-align: right;
    font-weight: 600;
    color: #1d1d1f;
    white-space: nowrap;
  }}
  .total-bar {{
    margin-top: 20px;
    padding-top: 16px;
    border-top: 1px solid #e8e8ed;
    text-align: right;
  }}
  .total-label {{
    font-size: {fs_small};
    color: #86868b;
    font-weight: 500;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    margin-bottom: 4px;
  }}
  .total-amt {{
    font-size: {"20px" if is_thermal else "24px"};
    font-weight: 600;
    letter-spacing: -0.02em;
    color: #1d1d1f;
  }}
  .sum-row {{
    display: table;
    width: 100%;
    font-size: {fs_meta};
    color: #6e6e73;
    margin-bottom: 6px;
  }}
  .sum-row span {{ display: table-cell; }}
  .sum-row span:last-child {{ text-align: right; color: #1d1d1f; font-weight: 500; }}
  .line-name, .line-attrs {{ overflow-wrap: anywhere; word-break: break-word; }}
  .footer {{
    text-align: center;
    font-size: {fs_small};
    color: #86868b;
    margin-top: 24px;
    line-height: 1.5;
  }}
  .notice {{
    margin-top: 20px;
    padding: 12px 14px;
    background: #fffbeb;
    border-radius: 10px;
    font-size: {fs_small};
    color: #92400e;
    line-height: 1.45;
    text-align: left;
    font-weight: 500;
  }}
</style>
</head>
<body>
  <div class="sheet">
    <div class="store-block">
      {logo}
      <div class="store-name">{store_name}</div>
      <div class="store-ruc">RUC {store_ruc}</div>
      <div class="store-addr">{store_address}<br>Tel. {store_phone}</div>
    </div>

    <div class="doc-title">{doc_title}</div>

    <div class="meta-row">
      <span class="meta-k">Documento</span>
      <span class="meta-v">{invoice_num}</span>
    </div>
    <div class="meta-row">
      <span class="meta-k">Fecha</span>
      <span class="meta-v">{order_date}</span>
    </div>
    <div class="meta-row">
      <span class="meta-k">Pago</span>
      <span class="meta-v">{payment}</span>
    </div>
    <div class="meta-row">
      <span class="meta-k">Cliente</span>
      <span class="meta-v">{customer}</span>
    </div>
    <div class="meta-row">
      <span class="meta-k">Sucursal</span>
      <span class="meta-v">{store_id}</span>
    </div>
    <div class="meta-row">
      <span class="meta-k">Estado</span>
      <span class="meta-v">{status_label}</span>
    </div>{seller_row}

    <table class="lines">
      <thead>
        <tr>
          <th style="width:14%;text-align:center;">Cant.</th>
          <th>Artículo</th>
          <th class="amt" style="width:32%;">Importe</th>
        </tr>
      </thead>
      <tbody>{rows_html}
      </tbody>
    </table>

    <div class="total-bar">
      <div class="sum-row"><span>Subtotal</span><span>{subtotal_str}</span></div>
      {a4_advance_line}
      {a4_balance_line}
      <div class="total-label">Total</div>
      <div class="total-amt">{total_str}</div>
    </div>
    {notice_block}
    <div class="footer">{footer_note}</div>
  </div>
</body>
</html>"""
    return html

def _build_warranty_html(order, items) -> str:
    logo = _logo_tag(max_width="180px", height="48px")
    order_date = _display_datetime(getattr(order, "created_at", None)).strftime("%d/%m/%Y")

    qsettings = QSettings(settings.APP_NAME, "Settings")
    store_name = _escape(str(qsettings.value("store_name", "JCEL") or "JCEL"))
    store_address = _escape(str(qsettings.value("store_address", "Somoto, Madriz")))
    store_phone = _escape(str(qsettings.value("store_phone", "8424 3312")))

    seller = _resolve_seller_display(order)
    seller_line = ""
    if seller:
        seller_line = f"<div class=\"kv\"><span class=\"k\">Atendido por</span><span class=\"v\">{_escape(seller)}</span></div>"

    warranty_items = ""
    for item in items:
        if getattr(item, "warranty_period", None):
            prod_name = (
                item.product.name
                if hasattr(item, "product") and item.product
                else getattr(item, "name", "Producto")
            )
            warranty_items += (
                f"<li><strong>{_escape(str(prod_name))}</strong> — "
                f"{_escape(str(item.warranty_period))}</li>"
            )

    if not warranty_items:
        warranty_items = "<li>No se especificó garantía para los productos de esta orden.</li>"

    html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  * {{ margin:0; padding:0; box-sizing:border-box; }}
  body {{
    font-family: 'SF Pro Text', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto,
      'Helvetica Neue', Arial, sans-serif;
    font-size: 13px;
    color: #1d1d1f;
    padding: 48px 56px;
    line-height: 1.55;
    max-width: 720px;
    margin: 0 auto;
    -webkit-font-smoothing: antialiased;
  }}
  .header {{ text-align: center; margin-bottom: 36px; padding-bottom: 28px; border-bottom: 1px solid #e8e8ed; }}
  .title {{ font-size: 22px; font-weight: 600; letter-spacing: -0.02em; color: #1d1d1f; margin-top: 12px; }}
  .sub {{ font-size: 12px; color: #86868b; margin-top: 6px; }}
  .section {{ margin-bottom: 28px; }}
  .section-title {{
    font-weight: 600;
    font-size: 13px;
    color: #1d1d1f;
    margin-bottom: 10px;
    letter-spacing: -0.01em;
  }}
  .card {{
    background: #f5f5f7;
    padding: 18px 20px;
    border-radius: 12px;
    border: 1px solid #e8e8ed;
  }}
  .kv {{ display: flex; justify-content: space-between; gap: 16px; margin-bottom: 8px; font-size: 13px; }}
  .k {{ color: #86868b; font-weight: 500; }}
  .v {{ color: #1d1d1f; font-weight: 500; text-align: right; }}
  .terms {{ font-size: 11px; color: #6e6e73; text-align: justify; line-height: 1.5; }}
  .signature {{ margin-top: 48px; display: table; width: 100%; }}
  .sig-cell {{ display: table-cell; width: 50%; text-align: center; padding: 0 12px; }}
  .sig-line {{ border-top: 1px solid #d2d2d7; padding-top: 10px; font-size: 11px; color: #86868b; }}
  .footer {{ margin-top: 40px; text-align: center; font-size: 11px; color: #86868b; }}
  ul {{ padding-left: 18px; margin: 0; }}
  li {{ margin-bottom: 6px; color: #1d1d1f; }}
</style>
</head>
<body>
    <div class="header">
    {logo}
    <div class="title">Certificado de garantía</div>
    <div class="sub">{store_name} · {store_phone}</div>
  </div>

  <div class="section">
    <div class="section-title">Cliente y venta</div>
    <div class="card">
      <div class="kv"><span class="k">Cliente</span><span class="v">{_escape(str(getattr(order, "customer_name", "") or "Sin cliente"))}</span></div>
      <div class="kv"><span class="k">Fecha</span><span class="v">{order_date}</span></div>
      <div class="kv"><span class="k">Factura</span><span class="v">FAC-{order.id[:8].upper()}</span></div>
      {seller_line}
    </div>
  </div>

  <div class="section">
    <div class="section-title">Cobertura</div>
    <div class="card">
      <ul>{warranty_items}</ul>
    </div>
  </div>

  <div class="section">
    <div class="section-title">Términos</div>
    <div class="card terms">
      1. La garantía cubre defectos de fabricación y mano de obra en uso normal.<br>
      2. Queda sin efecto ante golpes, humedad, sellos rotos o reparación por terceros.<br>
      3. Presente este certificado y la factura original para cualquier reclamo.<br>
      4. Accesorios no cubiertos salvo indicación expresa.<br>
      5. Diagnóstico: 48 a 72 horas hábiles.
    </div>
  </div>

  <div class="signature">
    <div class="sig-cell"><div class="sig-line">Vendedor</div></div>
    <div class="sig-cell"><div class="sig-line">Cliente</div></div>
  </div>

  <div class="footer">{store_address} · Venta del {order_date}</div>
</body>
</html>"""
    return html

class InvoiceDialog(QDialog):
    def __init__(self, parent=None, order=None, items=None):
        super().__init__(parent)
        self.setWindowTitle("Factura Digital")
        self.resize(920, 860)
        self.setStyleSheet("""
            QDialog { background: #f1f5f9; color: #0f172a; }
            QLabel { color: #1e293b; }
            QTextEdit {
                background: #ffffff;
                color: #0f172a;
                border: 1px solid #dbe3ef;
                border-radius: 10px;
                selection-background-color: #bfdbfe;
                selection-color: #1e3a8a;
            }
            QScrollArea { background: transparent; border: none; }
        """)
        self.order = order
        self.items = items or (order.items if order and hasattr(order, "items") else [])

        qsettings = QSettings(settings.APP_NAME, "Settings")
        self.is_thermal = qsettings.value("use_thermal_printer", False, type=bool)
        self.thermal_width_mm = _thermal_paper_width_mm()
        self.html = _build_html(self.order, self.items)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # ── TOOLBAR ──
        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(16, 12, 16, 12)
        toolbar.setSpacing(10)

        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        self.lbl = QLabel("Vista previa de factura")
        self.lbl.setStyleSheet("font-size:15px; font-weight:800; color:#0f172a;")
        mode = f"Térmica {self.thermal_width_mm} mm" if self.is_thermal else "Hoja A4"
        cfg = _printer_settings()
        printer_name = cfg["name"] or "Impresora predeterminada del sistema"
        self.sub_lbl = QLabel(f"{mode} · {printer_name} · {cfg['copies']} copia(s)")
        self.sub_lbl.setStyleSheet("font-size:12px; color:#64748b; font-weight:500;")
        title_box.addWidget(self.lbl)
        title_box.addWidget(self.sub_lbl)

        def style_btn(btn, bg, fg, border=None, hover=None):
            border_css = f"border: 1px solid {border};" if border else "border: none;"
            hover_bg = hover or bg
            btn.setStyleSheet(
                f"QPushButton {{ background:{bg}; color:{fg}; {border_css} border-radius:8px; "
                f"padding:9px 14px; font-weight:700; }}"
                f"QPushButton:hover {{ background:{hover_bg}; }}"
            )

        self.btn_print = QPushButton("Imprimir")
        style_btn(self.btn_print, "#1d4ed8", "white", hover="#1e40af")
        self.btn_print.clicked.connect(self.print_invoice)

        self.btn_print_direct = QPushButton("Imprimir directo")
        style_btn(self.btn_print_direct, "#2563eb", "white", hover="#1d4ed8")
        self.btn_print_direct.setToolTip("Imprime usando la impresora y copias guardadas en Configuración")
        self.btn_print_direct.clicked.connect(self.print_direct)

        self.btn_both = QPushButton("Factura + Garantía")
        style_btn(self.btn_both, "#7c3aed", "white", hover="#6d28d9")
        self.btn_both.setToolTip("Imprime la factura y luego el certificado de garantía")
        self.btn_both.clicked.connect(self.print_invoice_and_warranty)

        self.btn_pdf = QPushButton("Guardar PDF")
        style_btn(self.btn_pdf, "#ecfdf5", "#047857", border="#a7f3d0", hover="#d1fae5")
        self.btn_pdf.clicked.connect(self.save_pdf)

        self.btn_warranty = QPushButton("Certificado Garantía")
        style_btn(self.btn_warranty, "#fffbeb", "#b45309", border="#fde68a", hover="#fef3c7")
        self.btn_warranty.clicked.connect(self.print_warranty)

        self.btn_warranty_pdf = QPushButton("Garantía PDF")
        style_btn(self.btn_warranty_pdf, "#fff7ed", "#c2410c", border="#fed7aa", hover="#ffedd5")
        self.btn_warranty_pdf.clicked.connect(self.save_warranty_pdf)

        btn_close = QPushButton("Cerrar")
        style_btn(btn_close, "#ffffff", "#475569", border="#cbd5e1", hover="#f8fafc")
        btn_close.clicked.connect(self.reject)

        toolbar.addLayout(title_box)
        toolbar.addStretch()
        toolbar.addWidget(self.btn_pdf)
        toolbar.addWidget(self.btn_warranty_pdf)
        toolbar.addWidget(self.btn_warranty)
        toolbar.addWidget(self.btn_both)
        toolbar.addWidget(self.btn_print_direct)
        toolbar.addWidget(self.btn_print)
        toolbar.addWidget(btn_close)

        toolbar_widget = QLabel()
        toolbar_widget.setStyleSheet("background:#f8fafc; border-bottom:1px solid #e2e8f0;")
        toolbar_widget.setFixedHeight(1)

        # ── PREVIEW (ancho real aproximado) ──
        self.preview = QTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setHtml(self.html)
        self.preview.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Expanding)
        self._apply_preview_width()

        preview_wrap = QWidget()
        preview_wrap.setStyleSheet("background:#e8edf3;")
        wrap_layout = QHBoxLayout(preview_wrap)
        wrap_layout.setContentsMargins(28, 24, 28, 24)
        wrap_layout.addStretch()
        wrap_layout.addWidget(self.preview)
        wrap_layout.addStretch()

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(preview_wrap)

        layout.addLayout(toolbar)
        layout.addWidget(toolbar_widget)
        layout.addWidget(scroll)

        cfg = _printer_settings()
        target = cfg["name"] or "impresora predeterminada"
        self.btn_print_direct.setToolTip(
            f"Imprime directo en: {target} ({cfg['copies']} copia(s))"
        )

    def _apply_preview_width(self):
        if self.is_thermal:
            px = 340 if self.thermal_width_mm == 58 else 430
        else:
            px = 820
        self.preview.setFixedWidth(px)
        # Forzar ancho del documento para que la vista previa coincida con el ticket.
        doc = self.preview.document()
        if self.is_thermal:
            target_pt = 164 if self.thermal_width_mm == 58 else 220
            doc.setTextWidth(target_pt)
        else:
            doc.setTextWidth(0)  # ancho automático dentro del widget A4 preview

    def _is_cash_payment(self) -> bool:
        method = str(getattr(self.order, "payment_method", "") or "").strip().lower()
        return method in {"cash", "efectivo", ""}

    def _ask_cash_received(self, total: float, currency: str) -> float | None:
        """Pregunta efectivo recibido (opcional) y devuelve el monto o None."""
        if not self._is_cash_payment():
            return None
        symbol = currency_manager.get_symbol()
        display_total = currency_manager.convert_to_current(total, currency)
        amount, ok = QInputDialog.getDouble(
            self,
            "Efectivo recibido",
            f"Total a cobrar: {currency_manager.format_amount(total, currency)}\n"
            f"Efectivo recibido ({symbol}) (0 = omitir):",
            0.0,
            0.0,
            99999999.0,
            2,
        )
        if not ok or amount <= 0:
            return None
        return float(amount)

    def _html_for_print(self) -> str:
        """HTML a imprimir; agrega cambio en efectivo solo si el usuario lo indica."""
        total = float(getattr(self.order, "total_amount", 0) or 0)
        currency = getattr(self.order, "currency", "NIO") or "NIO"
        received = self._ask_cash_received(total, currency)
        if received is None:
            return self.html

        symbol = currency_manager.get_symbol()
        display_total = currency_manager.convert_to_current(total, currency)
        received_str = f"{symbol}{received:,.2f}"
        change = max(0.0, received - display_total)
        change_str = f"{symbol}{change:,.2f}"

        extra_thermal = (
            f'<tr><td class="sk">Efectivo recibido</td><td class="sv">{received_str}</td></tr>'
            f'<tr><td class="sk">Cambio</td><td class="sv">{change_str}</td></tr>'
        )
        extra_a4 = (
            f'<div class="sum-row"><span>Efectivo recibido</span><span>{received_str}</span></div>'
            f'<div class="sum-row"><span>Cambio</span><span>{change_str}</span></div>'
        )

        html = self.html
        # Insertar antes del total (térmico) o antes de la etiqueta Total (A4).
        thermal_marker = '      </table>\n      <div class="tl">TOTAL</div>'
        a4_marker = '      <div class="total-label">Total</div>'
        if thermal_marker in html:
            html = html.replace(
                thermal_marker,
                f"{extra_thermal}\n{thermal_marker}",
                1,
            )
        elif a4_marker in html:
            html = html.replace(a4_marker, f"{extra_a4}\n      {a4_marker.strip()}", 1)
        return html

    def _make_printer(self, *, for_pdf: bool = False) -> QPrinter:
        printer = QPrinter(QPrinter.HighResolution)
        if self.is_thermal:
            _configure_thermal_printer(printer, self.thermal_width_mm)
        else:
            printer.setPageSize(QPageSize(QPageSize.A4))
        if not for_pdf:
            _apply_printer_defaults(printer)
        return printer

    def _print_html(self, html: str, *, force_dialog: bool = False) -> bool:
        cfg = _printer_settings()
        printer = self._make_printer(for_pdf=False)
        use_dialog = force_dialog or cfg["use_dialog"]
        if use_dialog:
            dlg = QPrintDialog(printer, self)
            if dlg.exec() != QPrintDialog.Accepted:
                return False
        try:
            doc = _document_for_print(html, self.is_thermal, self.thermal_width_mm)
            doc.print_(printer)
            _remember_printer(printer)
            return True
        except Exception as exc:  # noqa: BLE001 - informar sin cerrar el diálogo
            QMessageBox.critical(self, "Error de impresión", f"No se pudo imprimir:\n{exc}")
            return False

    def print_invoice(self):
        self._print_html(self._html_for_print(), force_dialog=True)

    def print_direct(self):
        self._print_html(self._html_for_print(), force_dialog=False)

    def print_invoice_and_warranty(self):
        html = self._html_for_print()
        if not self._print_html(html, force_dialog=_printer_settings()["use_dialog"]):
            return
        # Imprimir garantía después.
        warranty_html = _build_warranty_html(self.order, self.items)
        cfg = _printer_settings()
        printer = QPrinter(QPrinter.HighResolution)
        printer.setPageSize(QPageSize(QPageSize.A4))
        _apply_printer_defaults(printer)
        if cfg["use_dialog"]:
            dlg = QPrintDialog(printer, self)
            if dlg.exec() != QPrintDialog.Accepted:
                return
        try:
            doc = QTextDocument()
            doc.setHtml(warranty_html)
            doc.print_(printer)
            _remember_printer(printer)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "Error de impresión", f"No se pudo imprimir la garantía:\n{exc}")

    def save_pdf(self):
        from PySide6.QtWidgets import QFileDialog
        invoice_num = f"FAC-{self.order.id[:8].upper()}" if self.order else "Factura"
        path, _ = QFileDialog.getSaveFileName(
            self, "Guardar Factura como PDF",
            str(Path.home() / "Desktop" / f"{invoice_num}.pdf"),
            "PDF (*.pdf)"
        )
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"

        printer = self._make_printer(for_pdf=True)
        printer.setOutputFormat(QPrinter.PdfFormat)
        printer.setOutputFileName(path)
        try:
            doc = _document_for_print(self.html, self.is_thermal, self.thermal_width_mm)
            doc.print_(printer)
        except Exception as exc:  # noqa: BLE001 - informar sin cerrar el diálogo
            QMessageBox.critical(self, "Error al guardar PDF", f"No se pudo generar el PDF:\n{exc}")
            return
        QMessageBox.information(self, "Guardado", f"Factura guardada:\n{path}")

    def print_warranty(self):
        warranty_html = _build_warranty_html(self.order, self.items)
        cfg = _printer_settings()
        printer = QPrinter(QPrinter.HighResolution)
        printer.setPageSize(QPageSize(QPageSize.A4))
        _apply_printer_defaults(printer)
        if cfg["use_dialog"]:
            dlg = QPrintDialog(printer, self)
            if dlg.exec() != QPrintDialog.Accepted:
                return
        try:
            doc = QTextDocument()
            doc.setHtml(warranty_html)
            doc.print_(printer)
            _remember_printer(printer)
        except Exception as exc:  # noqa: BLE001 - informar sin cerrar el diálogo
            QMessageBox.critical(self, "Error de impresión", f"No se pudo imprimir la garantía:\n{exc}")

    def save_warranty_pdf(self):
        from PySide6.QtWidgets import QFileDialog
        invoice_num = f"FAC-{self.order.id[:8].upper()}" if self.order else "Garantia"
        path, _ = QFileDialog.getSaveFileName(
            self, "Guardar Garantía como PDF",
            str(Path.home() / "Desktop" / f"Garantia-{invoice_num}.pdf"),
            "PDF (*.pdf)"
        )
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"

        warranty_html = _build_warranty_html(self.order, self.items)
        printer = QPrinter(QPrinter.HighResolution)
        printer.setPageSize(QPageSize(QPageSize.A4))
        printer.setOutputFormat(QPrinter.PdfFormat)
        printer.setOutputFileName(path)
        try:
            doc = QTextDocument()
            doc.setHtml(warranty_html)
            doc.print_(printer)
        except Exception as exc:  # noqa: BLE001 - informar sin cerrar el diálogo
            QMessageBox.critical(self, "Error al guardar PDF", f"No se pudo generar la garantía:\n{exc}")
            return
        QMessageBox.information(self, "Guardado", f"Garantía guardada:\n{path}")
