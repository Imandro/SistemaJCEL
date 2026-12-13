"""Generación e impresión de etiquetas para inventario (sin dependencias externas)."""

import html

from PySide6.QtCore import QMarginsF, QSettings
from PySide6.QtGui import QPageLayout, QPageSize, QTextDocument
from PySide6.QtPrintSupport import QPrinter, QPrinterInfo

from app.core.config import settings
from app.utils.currency import currency_manager


def _page_css(columns: int, compact: bool = False) -> str:
    width = max(1, min(int(columns), 4))
    pct = f"{100 / width:.2f}%"
    name_size = "9pt" if compact else "11pt"
    body_size = "8pt" if compact else "9pt"
    pad = "4px" if compact else "6px"
    return f"""
@page {{ margin: 8mm; }}
body {{ font-family: sans-serif; font-size: {body_size}; }}
table {{ width: 100%; border-collapse: collapse; table-layout: fixed; }}
td {{ border: 1px dashed #94a3b8; padding: {pad}; vertical-align: top; width: {pct}; }}
.label {{ font-size: {body_size}; line-height: 1.25; overflow-wrap: anywhere; word-break: break-word; }}
.name {{ font-size: {name_size}; font-weight: 700; color: #0f172a; margin-bottom: 3px; }}
.meta {{ color: #0f172a; }}
.code {{ font-family: monospace; color: #334155; font-size: 7.5pt; }}
.store {{ color: #64748b; font-size: 7.5pt; }}
"""


def _label_cell(product):
    name = html.escape(str(product.name or ""))
    price = currency_manager.format(product.price or 0)
    sku = html.escape(str(product.sku or "")) or "—"
    barcode = html.escape(str(product.barcode or "")) or "—"
    imei = html.escape(str(product.imei or "")) or None
    store = html.escape(str(product.store_id or ""))
    brand = html.escape(str(getattr(product, "brand", "") or ""))
    bits = [f'<div class="name">{name}</div>']
    if brand:
        bits.append(f'<div class="store">{brand}</div>')
    bits.append(f'<div class="meta"><b>{price}</b></div>')
    bits.append(f'<div class="code">SKU: {sku}</div>')
    bits.append(f'<div class="code">Cód. Barras: {barcode}</div>')
    if imei:
        bits.append(f'<div class="code">IMEI: {imei}</div>')
    bits.append(f'<div class="store">{store}</div>')
    return f'<td><div class="label">{"".join(bits)}</div></td>'


def labels_html(products, columns=3, compact=False):
    columns = max(1, min(int(columns), 4))
    cells = [_label_cell(p) for p in products]
    rows = []
    for start in range(0, len(cells), columns):
        row = cells[start:start + columns]
        while len(row) < columns:
            row.append("<td></td>")
        rows.append("<tr>" + "".join(row) + "</tr>")
    css = _page_css(columns, compact=compact)
    return f"<html><head><style>{css}</style></head><body><table>{''.join(rows)}</table></body></html>"


def _make_labels_printer(*, for_pdf: bool, path: str | None = None) -> QPrinter:
    printer = QPrinter(QPrinter.HighResolution)
    printer.setPageSize(QPageSize(QPageSize.A4))
    printer.setPageLayout(
        QPageLayout(QPageSize(QPageSize.A4), QPageLayout.Portrait, QMarginsF(8, 8, 8, 8))
    )
    if for_pdf:
        printer.setOutputFormat(QPrinter.PdfFormat)
        if path:
            printer.setOutputFileName(str(path))
    else:
        qs = QSettings(settings.APP_NAME, "Settings")
        name = str(qs.value("default_printer_name", "") or "").strip()
        if name:
            available = {p.printerName() for p in QPrinterInfo.availablePrinters()}
            if name in available:
                printer.setPrinterName(name)
        try:
            copies = int(qs.value("print_copies", 1))
        except (TypeError, ValueError):
            copies = 1
        try:
            printer.setCopyCount(max(1, min(copies, 20)))
        except Exception:
            pass
    return printer


def render_labels_pdf(products, path, columns=3, compact=False):
    """Renderiza una hoja de etiquetas en `path` (PDF). Devuelve la ruta."""
    document = QTextDocument()
    document.setHtml(labels_html(products, columns=columns, compact=compact))

    printer = _make_labels_printer(for_pdf=True, path=path)
    document.print_(printer)
    return path


def print_labels(products, parent=None, columns=3, compact=False, force_dialog=False):
    """Imprime etiquetas. Devuelve True si se envió a imprimir."""
    from PySide6.QtPrintSupport import QPrintDialog

    document = QTextDocument()
    document.setHtml(labels_html(products, columns=columns, compact=compact))
    printer = _make_labels_printer(for_pdf=False)

    qs = QSettings(settings.APP_NAME, "Settings")
    use_dialog = force_dialog or qs.value("print_use_dialog", False, type=bool)
    if use_dialog:
        dlg = QPrintDialog(printer, parent)
        if dlg.exec() != QPrintDialog.Accepted:
            return False

    document.print_(printer)
    name = (printer.printerName() or "").strip()
    if name:
        qs.setValue("default_printer_name", name)
        qs.sync()
    return True
