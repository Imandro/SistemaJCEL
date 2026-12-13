"""Desktop management for individual used/refurbished phone units."""

from __future__ import annotations

import json
import os
import re
import uuid

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    QHeaderView,
    QScrollArea,
)
from sqlalchemy import or_
from sqlalchemy.orm import joinedload

from app.core.database import LocalSessionLocal
from app.models.device_unit import DeviceUnit
from app.models.product import Product
from app.services.device_qr import render_sticker_pdf, save_qr_png
from app.services.inventory import record_stock_movement
from app.services.offline_policy import assert_operational


ACTIVE_STOCK_STATUSES = {"available", "reserved", "repair"}
STATUS_LABELS = {
    "available": "Disponible",
    "reserved": "Reservado",
    "sold": "Vendido",
    "repair": "En reparación",
    "archived": "Archivado",
}
STATUS_KEYS = list(STATUS_LABELS)


def _clean(value: str | None) -> str | None:
    value = (value or "").strip()
    return value or None


def _slug(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]+", "_", value).strip("_") or "equipo"


class DeviceUnitDialog(QDialog):
    def __init__(self, parent=None, device: DeviceUnit | None = None, store_id: str | None = None):
        super().__init__(parent)
        self.device = device
        self.result_data = None
        self.setWindowTitle("Editar teléfono" if device else "Registrar teléfono seminuevo")
        self.resize(620, 680)
        self.setStyleSheet(
            "QDialog{background:#f8fafc;} QLabel{color:#1e293b;font-weight:600;}"
            "QLineEdit,QComboBox,QSpinBox{background:white;color:#0f172a;border:1px solid #cbd5e1;"
            "border-radius:6px;padding:7px;} QPushButton{border-radius:7px;padding:8px 14px;font-weight:700;}"
        )
        layout = QVBoxLayout(self)
        title = QLabel("Ficha del equipo físico")
        title.setStyleSheet("font-size:20px;font-weight:900;color:#0f172a;")
        layout.addWidget(title)
        hint = QLabel("Guarda los datos antes de generar el QR del sticker.")
        hint.setStyleSheet("color:#64748b;font-size:12px;font-weight:400;")
        layout.addWidget(hint)

        form_widget = QWidget()
        form = QFormLayout(form_widget)
        form.setSpacing(9)
        self.product_combo = QComboBox()
        self.imei1 = QLineEdit(); self.imei1.setPlaceholderText("IMEI principal")
        self.imei2 = QLineEdit(); self.imei2.setPlaceholderText("IMEI secundario (opcional)")
        self.serial = QLineEdit(); self.serial.setPlaceholderText("Número de serie")
        self.storage = QLineEdit(); self.storage.setPlaceholderText("128 GB, 256 GB, etc.")
        self.color = QLineEdit(); self.color.setPlaceholderText("Color")
        self.battery = QSpinBox(); self.battery.setRange(0, 100); self.battery.setSuffix(" %")
        self.battery.setSpecialValueText("Sin registrar")
        self.condition = QComboBox(); self.condition.addItems(["", "Nuevo", "Excelente", "Bueno", "Regular", "Detalles"])
        self.status = QComboBox()
        for key, label in STATUS_LABELS.items():
            self.status.addItem(label, key)
        self.carrier = QLineEdit(); self.carrier.setPlaceholderText("Operador o libre")
        self.unlocked = QCheckBox("Equipo desbloqueado / liberado")
        self.activation_lock = QCheckBox("Tiene bloqueo de activación")
        self.accessories = QLineEdit(); self.accessories.setPlaceholderText("Cargador, cable, caja...")
        self.warranty = QLineEdit(); self.warranty.setPlaceholderText("Ej. 30 días")
        self.location = QLineEdit(); self.location.setPlaceholderText("Vitrina, estante...")
        self.sale_price = QLineEdit(); self.sale_price.setPlaceholderText("Opcional: precio específico de esta unidad")
        self.condition_notes = QLineEdit(); self.condition_notes.setPlaceholderText("Rayones, pantalla, tapa, etc.")
        self.notes = QLineEdit(); self.notes.setPlaceholderText("Notas internas")
        tests_widget = QWidget()
        tests_layout = QGridLayout(tests_widget)
        tests_layout.setContentsMargins(0, 0, 0, 0)
        self.test_checks = {}
        for index, label in enumerate(("Pantalla", "Táctil", "Cámaras", "Audio", "Carga", "Biometría", "Wi‑Fi", "Red móvil")):
            check = QCheckBox(label)
            self.test_checks[label] = check
            tests_layout.addWidget(check, index // 4, index % 4)

        selected_store = store_id or getattr(getattr(parent, "current_user", None), "store_id", "JCEL")
        db = LocalSessionLocal()
        try:
            products = db.query(Product).filter(Product.category == "cellphone").order_by(Product.name).all()
            if device and device.product_id not in {p.id for p in products}:
                current_product = db.query(Product).filter(Product.id == device.product_id).first()
                if current_product:
                    products.insert(0, current_product)
            for product in products:
                self.product_combo.addItem(
                    f"{product.brand + ' · ' if product.brand else ''}{product.name}",
                    product.id,
                )
        finally:
            db.close()

        form.addRow("Modelo / catálogo:", self.product_combo)
        form.addRow("IMEI 1:", self.imei1)
        form.addRow("IMEI 2:", self.imei2)
        form.addRow("Serial:", self.serial)
        form.addRow("Almacenamiento:", self.storage)
        form.addRow("Color:", self.color)
        form.addRow("Salud de batería:", self.battery)
        form.addRow("Condición:", self.condition)
        form.addRow("Notas cosméticas:", self.condition_notes)
        form.addRow("Pruebas funcionales:", tests_widget)
        form.addRow("Operador:", self.carrier)
        form.addRow("Estado:", self.status)
        form.addRow("", self.unlocked)
        form.addRow("", self.activation_lock)
        form.addRow("Accesorios:", self.accessories)
        form.addRow("Garantía:", self.warranty)
        form.addRow("Ubicación:", self.location)
        form.addRow("Precio de venta:", self.sale_price)
        form.addRow("Notas internas:", self.notes)
        form_scroll = QScrollArea()
        form_scroll.setWidgetResizable(True)
        form_scroll.setFrameShape(QScrollArea.NoFrame)
        form_scroll.setWidget(form_widget)
        layout.addWidget(form_scroll, 1)

        buttons = QHBoxLayout()
        buttons.addStretch()
        cancel = QPushButton("Cancelar"); cancel.setStyleSheet("background:#f1f5f9;color:#475569;")
        save = QPushButton("Guardar ficha"); save.setStyleSheet("background:#25408f;color:white;")
        cancel.clicked.connect(self.reject)
        save.clicked.connect(self._validate)
        buttons.addWidget(cancel); buttons.addWidget(save)
        layout.addLayout(buttons)

        if device:
            idx = self.product_combo.findData(device.product_id)
            if idx >= 0: self.product_combo.setCurrentIndex(idx)
            self.imei1.setText(device.imei1 or "")
            self.imei2.setText(device.imei2 or "")
            self.serial.setText(device.serial_number or "")
            self.storage.setText(device.storage or "")
            self.color.setText(device.color or "")
            if device.battery_health is not None: self.battery.setValue(int(device.battery_health))
            self.condition.setCurrentText(device.condition_grade or "")
            self.condition_notes.setText(device.condition_notes or "")
            self.carrier.setText(device.carrier or "")
            self.status.setCurrentIndex(max(0, self.status.findData(device.status or "available")))
            self.unlocked.setChecked(bool(device.is_unlocked))
            self.activation_lock.setChecked(bool(device.activation_lock))
            self.accessories.setText(device.accessories or "")
            self.warranty.setText(device.warranty_period or "")
            self.location.setText(device.location or "")
            self.sale_price.setText("" if device.sale_price is None else str(device.sale_price))
            self.notes.setText(device.notes or "")
            try:
                saved_tests = json.loads(device.functional_tests or "{}")
            except (TypeError, ValueError):
                saved_tests = {}
            for label, check in self.test_checks.items():
                check.setChecked(bool(saved_tests.get(label)))
        elif selected_store:
            self.status.setCurrentIndex(max(0, self.status.findData("available")))

    def _validate(self):
        if self.product_combo.currentData() is None:
            QMessageBox.warning(self, "Modelo requerido", "Agrega primero el modelo al catálogo de celulares.")
            return
        imei1 = _clean(self.imei1.text())
        imei2 = _clean(self.imei2.text())
        serial = _clean(self.serial.text())
        if not imei1 and not serial:
            QMessageBox.warning(self, "Identificador requerido", "Escribe al menos el IMEI 1 o el número de serie.")
            return
        for value, label in ((imei1, "IMEI 1"), (imei2, "IMEI 2")):
            if value and (not value.isdigit() or len(value) not in (14, 15, 16)):
                QMessageBox.warning(self, label, "Usa solo números (14 a 16 dígitos).")
                return
        try:
            sale_price = float((self.sale_price.text() or "0").replace(",", "."))
        except ValueError:
            QMessageBox.warning(self, "Precio", "El precio de venta debe ser numérico.")
            return
        if sale_price < 0:
            QMessageBox.warning(self, "Precio", "El precio de venta no puede ser negativo.")
            return
        self.result_data = {
            "product_id": self.product_combo.currentData(),
            "imei1": imei1, "imei2": imei2, "serial_number": serial,
            "storage": _clean(self.storage.text()), "color": _clean(self.color.text()),
            "battery_health": self.battery.value() or None,
            "condition_grade": _clean(self.condition.currentText()),
            "condition_notes": _clean(self.condition_notes.text()),
            "carrier": _clean(self.carrier.text()),
            "status": self.status.currentData() or "available",
            "is_unlocked": self.unlocked.isChecked(),
            "activation_lock": self.activation_lock.isChecked(),
            "accessories": _clean(self.accessories.text()),
            "warranty_period": _clean(self.warranty.text()),
            "location": _clean(self.location.text()),
            "sale_price": sale_price or None,
            "notes": _clean(self.notes.text()),
            "functional_tests": json.dumps(
                {label: check.isChecked() for label, check in self.test_checks.items()},
                ensure_ascii=False,
            ),
        }
        self.accept()


class DeviceQrDialog(QDialog):
    def __init__(self, device: DeviceUnit, product: Product, parent=None):
        super().__init__(parent)
        self.device = device
        self.product = product
        self.setWindowTitle("QR del teléfono")
        self.resize(360, 470)
        layout = QVBoxLayout(self)
        title = QLabel(product.name)
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size:18px;font-weight:900;color:#0f172a;")
        layout.addWidget(title)
        self.preview = QLabel("QR")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMinimumSize(260, 260)
        self.preview.setStyleSheet("background:white;border:1px solid #e2e8f0;border-radius:8px;")
        layout.addWidget(self.preview)
        caption = QLabel(f"{device.imei1 or device.serial_number or 'Sin IMEI'}\n{device.battery_health or '—'}% · {device.condition_grade or 'Sin condición'}")
        caption.setAlignment(Qt.AlignCenter)
        caption.setStyleSheet("color:#475569;font-size:12px;")
        layout.addWidget(caption)
        row = QHBoxLayout()
        png = QPushButton("Descargar PNG"); png.setStyleSheet("background:#25408f;color:white;")
        pdf = QPushButton("Descargar PDF"); pdf.setStyleSheet("background:#047857;color:white;")
        close = QPushButton("Cerrar"); close.setStyleSheet("background:#f1f5f9;color:#475569;")
        png.clicked.connect(self._save_png); pdf.clicked.connect(self._save_pdf); close.clicked.connect(self.accept)
        row.addWidget(png); row.addWidget(pdf); row.addWidget(close)
        layout.addLayout(row)
        self._load_preview()

    def _load_preview(self):
        try:
            import tempfile
            path = os.path.join(tempfile.gettempdir(), f"jcel_qr_{self.device.id}.png")
            save_qr_png(self.device, self.product, path)
            pix = QPixmap(path)
            self.preview.setPixmap(pix.scaled(260, 260, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        except Exception as exc:
            self.preview.setText(f"No se pudo generar el QR:\n{exc}")

    def _basename(self):
        return _slug(self.product.name) + "_" + _slug(self.device.imei1 or self.device.serial_number or self.device.id[:8])

    def _save_png(self):
        path, _ = QFileDialog.getSaveFileName(self, "Guardar QR PNG", self._basename() + ".png", "Imagen PNG (*.png)")
        if not path: return
        try:
            save_qr_png(self.device, self.product, path)
            QMessageBox.information(self, "QR guardado", "La imagen PNG está lista para imprimir.")
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))

    def _save_pdf(self):
        path, _ = QFileDialog.getSaveFileName(self, "Guardar sticker PDF", self._basename() + ".pdf", "PDF (*.pdf)")
        if not path: return
        try:
            render_sticker_pdf(self.device, self.product, path)
            QMessageBox.information(self, "Sticker guardado", "El PDF del sticker está listo para imprimir.")
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))


class DeviceUnitsDialog(QDialog):
    def __init__(self, parent=None, current_user=None):
        super().__init__(parent)
        self.current_user = current_user
        self._rows: list[DeviceUnit] = []
        self.setWindowTitle("Teléfonos seminuevos")
        self.resize(1060, 640)
        self.setStyleSheet("QDialog{background:#f8fafc;} QLineEdit{background:white;color:#0f172a;border:1px solid #cbd5e1;border-radius:7px;padding:8px;} QPushButton{border-radius:7px;padding:8px 12px;font-weight:700;}")
        layout = QVBoxLayout(self)
        header = QHBoxLayout()
        title = QLabel("Unidades físicas")
        title.setStyleSheet("font-size:22px;font-weight:900;color:#0f172a;")
        self.search = QLineEdit(); self.search.setPlaceholderText("Buscar IMEI, serial, modelo o estado...")
        header.addWidget(title); header.addStretch(); header.addWidget(self.search, 1)
        add = QPushButton("+ Registrar teléfono"); add.setStyleSheet("background:#25408f;color:white;")
        refresh = QPushButton("Actualizar"); refresh.setStyleSheet("background:white;color:#1e293b;border:1px solid #cbd5e1;")
        header.addWidget(refresh); header.addWidget(add)
        layout.addLayout(header)
        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(["MODELO", "IMEI / SERIAL", "BATERÍA", "CONDICIÓN", "ESTADO", "SUCURSAL", "UBICACIÓN", "QR"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for col in range(1, 8): self.table.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeToContents)
        self.table.verticalHeader().setVisible(False); self.table.setSelectionBehavior(QTableWidget.SelectRows); self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        layout.addWidget(self.table, 1)
        actions = QHBoxLayout()
        self.edit_btn = QPushButton("Editar ficha"); self.edit_btn.setEnabled(False); self.edit_btn.setStyleSheet("background:white;color:#1e293b;border:1px solid #cbd5e1;")
        self.qr_btn = QPushButton("Generar QR"); self.qr_btn.setEnabled(False); self.qr_btn.setStyleSheet("background:#047857;color:white;")
        close = QPushButton("Cerrar"); close.setStyleSheet("background:#f1f5f9;color:#475569;")
        actions.addWidget(self.edit_btn); actions.addWidget(self.qr_btn); actions.addStretch(); actions.addWidget(close)
        layout.addLayout(actions)
        self.search.textChanged.connect(self.load_data)
        refresh.clicked.connect(self.load_data); add.clicked.connect(self.add_device); self.edit_btn.clicked.connect(self.edit_device); self.qr_btn.clicked.connect(self.show_qr); close.clicked.connect(self.accept)
        self.table.itemSelectionChanged.connect(self._selection_changed); self.table.doubleClicked.connect(lambda *_: self.edit_device())
        self.load_data()

    def _store_filter(self):
        if self.current_user and getattr(self.current_user, "role", "") != "admin":
            return getattr(self.current_user, "store_id", "JCEL")
        # The dialog is top-level, so ``self.window()`` is the dialog itself.
        # Walk the parent chain to find the main window's admin branch filter.
        parent = self.parentWidget()
        while parent is not None:
            combo = getattr(parent, "global_store_filter", None)
            if combo and combo.currentText() != "Todas":
                return combo.currentText()
            parent = parent.parentWidget()
        return None

    def load_data(self):
        db = LocalSessionLocal()
        try:
            query = db.query(DeviceUnit).options(joinedload(DeviceUnit.product))
            store = self._store_filter()
            if store: query = query.filter(DeviceUnit.store_id == store)
            term = self.search.text().strip()
            if term:
                like = f"%{term}%"
                query = query.join(Product).filter(or_(Product.name.ilike(like), DeviceUnit.imei1.ilike(like), DeviceUnit.imei2.ilike(like), DeviceUnit.serial_number.ilike(like), DeviceUnit.status.ilike(like)))
            self._rows = query.order_by(DeviceUnit.created_at.desc()).all()
            self.table.setRowCount(len(self._rows))
            for row, d in enumerate(self._rows):
                self.table.setItem(row, 0, QTableWidgetItem(d.product.name if d.product else "—"))
                self.table.setItem(row, 1, QTableWidgetItem(d.imei1 or d.serial_number or "—"))
                self.table.setItem(row, 2, QTableWidgetItem("—" if d.battery_health is None else f"{d.battery_health}%"))
                self.table.setItem(row, 3, QTableWidgetItem(d.condition_grade or "—"))
                self.table.setItem(row, 4, QTableWidgetItem(STATUS_LABELS.get(d.status, d.status)))
                self.table.setItem(row, 5, QTableWidgetItem(d.store_id or "—"))
                self.table.setItem(row, 6, QTableWidgetItem(d.location or "—"))
                self.table.setItem(row, 7, QTableWidgetItem("Disponible" if d.qr_token else "—"))
                self.table.setRowHeight(row, 40)
        except Exception as exc:
            QMessageBox.critical(self, "Error", f"No se pudo cargar teléfonos:\n{exc}")
        finally:
            db.close()

    def _selection_changed(self):
        enabled = self.table.currentRow() >= 0
        self.edit_btn.setEnabled(enabled); self.qr_btn.setEnabled(enabled)

    def _selected(self):
        row = self.table.currentRow()
        return self._rows[row] if 0 <= row < len(self._rows) else None

    def add_device(self):
        dlg = DeviceUnitDialog(self, store_id=self._store_filter() or getattr(self.current_user, "store_id", "JCEL"))
        if dlg.exec() == QDialog.Accepted: self._persist(dlg.result_data)

    def edit_device(self):
        device = self._selected()
        if not device: return
        db = LocalSessionLocal()
        try:
            current = db.query(DeviceUnit).filter(DeviceUnit.id == device.id).first()
        finally: db.close()
        if not current: return
        dlg = DeviceUnitDialog(self, current, store_id=current.store_id)
        if dlg.exec() == QDialog.Accepted: self._persist(dlg.result_data, current.id)

    def _duplicate(self, db, data, exclude_id=None):
        values = [data.get("imei1"), data.get("imei2"), data.get("serial_number")]
        values = [v for v in values if v]
        if not values: return None
        filters = [getattr(DeviceUnit, field).in_(values) for field in ("imei1", "imei2", "serial_number")]
        query = db.query(DeviceUnit).filter(or_(*filters))
        if exclude_id: query = query.filter(DeviceUnit.id != exclude_id)
        return query.first()

    def _persist(self, data, device_id=None):
        try:
            assert_operational()
        except RuntimeError as exc:
            QMessageBox.warning(self, "Conexión requerida", str(exc))
            return
        db = LocalSessionLocal()
        try:
            duplicate = self._duplicate(db, data, device_id)
            if duplicate:
                QMessageBox.warning(self, "Identificador duplicado", "Ese IMEI o serial ya pertenece a otro teléfono.")
                return
            product = db.query(Product).filter(Product.id == data["product_id"]).first()
            if not product: raise ValueError("El modelo seleccionado ya no existe.")
            store = self._store_filter() or getattr(self.current_user, "store_id", None) or product.store_id or "JCEL"
            if device_id:
                device = db.query(DeviceUnit).filter(DeviceUnit.id == device_id).first()
                if not device: raise ValueError("La unidad ya no existe.")
                before_active = device.status in ACTIVE_STOCK_STATUSES
                old_product_id = device.product_id
                for key, value in data.items():
                    if hasattr(device, key): setattr(device, key, value)
                device.store_id = store
                after_active = device.status in ACTIVE_STOCK_STATUSES
                if old_product_id != device.product_id: raise ValueError("No se puede cambiar el modelo de una unidad existente.")
                if before_active != after_active:
                    delta = 1 if after_active else -1
                    old_stock = product.stock_quantity or 0
                    product.stock_quantity = max(0, old_stock + delta)
                    record_stock_movement(db, product, delta, "entrada" if delta > 0 else "salida", reason="Cambio de estado de equipo", user_id=getattr(self.current_user, "id", None), qty_before=old_stock, qty_after=product.stock_quantity)
            else:
                device = DeviceUnit(id=str(uuid.uuid4()), store_id=store, **data)
                db.add(device)
                db.flush()
                if device.status in ACTIVE_STOCK_STATUSES:
                    old_stock = product.stock_quantity or 0
                    product.stock_quantity = old_stock + 1
                    record_stock_movement(db, product, 1, "entrada", reason="Alta de teléfono seminuevo", user_id=getattr(self.current_user, "id", None), qty_before=old_stock, qty_after=product.stock_quantity)
            db.commit()
            self.load_data()
            if not device_id:
                DeviceQrDialog(device, product, self).exec()
        except Exception as exc:
            db.rollback(); QMessageBox.critical(self, "Error", f"No se pudo guardar la ficha:\n{exc}")
        finally:
            db.close()

    def show_qr(self):
        device = self._selected()
        if device and device.product: DeviceQrDialog(device, device.product, self).exec()
