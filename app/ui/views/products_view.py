import os
import shutil
import uuid
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QTableWidget,
    QTableWidgetItem, QHeaderView, QMessageBox, QDialog, QFormLayout,
    QLineEdit, QLabel, QFrame, QComboBox, QFileDialog, QCheckBox, QTextEdit,
    QGridLayout, QMenu, QScrollArea, QApplication, QInputDialog
)
from PySide6.QtGui import QPixmap, QIcon, QColor, QBrush, QKeySequence, QShortcut
from PySide6.QtCore import Qt, QTimer, QSize
from datetime import datetime
from app.utils.i18n import t
from app.core.database import LocalSessionLocal
from app.models.product import Product
from app.models.order import OrderItem
from app.models.device_unit import DeviceUnit
from app.models.stock_movement import StockMovement
from app.services.inventory import record_stock_movement
from app.services.inventory_csv import export_products_csv
from app.ui.inventory_csv_dialog import ImportCsvDialog
from app.ui.label_printer import render_labels_pdf, print_labels as print_labels_direct
from app.utils.currency import currency_manager
from app.ui.no_wheel_spinbox import NoWheelDoubleSpinBox, NoWheelSpinBox
from app.ui.loading import LoadingOverlay, BackgroundLoader
from app.ui.toast import show_toast
from app.ui.skeleton import SkeletonViewMixin
from app.ui.views.device_units_view import DeviceUnitsDialog
from app.services.offline_policy import assert_operational

from app.utils.paths import get_uploads_dir

# Ensure an uploads directory exists in a safe location
UPLOADS_DIR = get_uploads_dir()

DIALOG_STYLE = """
    QDialog { background-color: #f8fafc; }
    QLabel { color: #1e293b; font-weight: bold; font-size: 13px; }
    QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {
        background-color: white; color: #1e293b; 
        border: 1px solid #cbd5e1; border-radius: 4px; padding: 6px;
        selection-background-color: #3b82f6; selection-color: white;
    }
    QComboBox QAbstractItemView {
        background-color: white; color: #1e293b;
        selection-background-color: #3b82f6; selection-color: white;
    }
"""

CATEGORY_CHOICES = [
    ("General", "general"),
    ("Celular", "cellphone"),
    ("Repuesto", "spare_part"),
    ("Accesorio", "accessory"),
]

class ProductDialog(QDialog):
    def __init__(self, parent=None, product=None):
        super().__init__(parent)
        self.setWindowTitle("Producto")
        self.resize(640, 620)
        self.setStyleSheet(DIALOG_STYLE)
        
        self.product = product
        self.result_data = None
        self.current_image_path = product.image_path if product else None

        # Force text colors directly on the app instance so it cannot be overridden by OS dark mode themes
        input_style = "color: #1e293b; background-color: white; border: 1px solid #cbd5e1; padding: 4px; border-radius: 4px;"
        
        main_layout = QHBoxLayout(self)
        
        # --- Left Side: Image Picker ---
        left_layout = QVBoxLayout()
        self.img_label = QLabel("Sin imagen")
        self.img_label.setAlignment(Qt.AlignCenter)
        self.img_label.setFixedSize(140, 140)
        self.img_label.setStyleSheet("border: 1px dashed #94a3b8; background-color: #f1f5f9; color: #64748b; border-radius: 8px;")
        
        self.btn_img = QPushButton("Seleccionar Foto")
        self.btn_img.setStyleSheet("background-color: white; color: #475569; border: 1px solid #cbd5e1; border-radius: 6px; padding: 6px; font-weight:bold;")
        self.btn_img.clicked.connect(self._pick_image)
        
        self.btn_clear_img = QPushButton("Quitar Foto")
        self.btn_clear_img.setStyleSheet("background-color: #fee2e2; color: #dc2626; border: 1px solid #fecaca; border-radius: 6px; padding: 6px; font-weight:bold;")
        self.btn_clear_img.clicked.connect(self._clear_image)
        
        left_layout.addWidget(self.img_label)
        left_layout.addWidget(self.btn_img)
        left_layout.addWidget(self.btn_clear_img)
        left_layout.addStretch()
        main_layout.addLayout(left_layout)
        
        # --- Right Side: Form ---
        right_layout = QVBoxLayout()
        form_layout = QFormLayout()

        self.name_input = QLineEdit()
        self.sku_input = QLineEdit()
        self.barcode_input = QLineEdit()
        self.barcode_input.setPlaceholderText("Escanear código aquí...")
        self.barcode_input.setStyleSheet("background-color: #f8fafc; border: 2px dashed #10b981; font-weight: bold;")
        self.imei_input = QLineEdit()

        self.category_input = QComboBox()
        for label, key in CATEGORY_CHOICES:
            self.category_input.addItem(label, key)

        self.price_input = NoWheelDoubleSpinBox()
        self.price_input.setMaximum(999999.99)
        self.purchase_price_input = NoWheelDoubleSpinBox()
        self.purchase_price_input.setMaximum(999999.99)
        self.stock_input = NoWheelSpinBox()
        self.stock_input.setMaximum(999999)

        self.currency_input = QComboBox()
        self.currency_input.addItems(["NIO", "USD"])

        # Store selection for admins
        self.store_input = QComboBox()
        self.store_input.addItems(["JCEL", "JCEL 2", "JCEL 3"])
        self.store_input.setObjectName("StoreSelector")

        self.brand_input = QLineEdit()
        self.brand_input.setPlaceholderText("Apple, Samsung, Genérico...")
        self.supplier_input = QLineEdit()
        self.supplier_input.setPlaceholderText("Proveedor / distribuidor")
        self.location_input = QLineEdit()
        self.location_input.setPlaceholderText("Estante, bodega, vitrina...")

        self.min_stock_input = NoWheelSpinBox()
        self.min_stock_input.setRange(0, 999999)
        self.min_stock_input.setValue(5)
        self.min_stock_input.setToolTip("Cantidad mínima antes de alertar bajo stock.")

        self.active_check = QCheckBox("Producto activo (visible en inventario)")
        self.active_check.setChecked(True)

        self.notes_input = QTextEdit()
        self.notes_input.setPlaceholderText("Notas internas del producto...")
        self.notes_input.setMaximumHeight(64)

        if product:
            self.name_input.setText(product.name)
            self.sku_input.setText(product.sku or "")
            self.barcode_input.setText(product.barcode or "")
            self.imei_input.setText(product.imei or "")
            self.category_input.setCurrentIndex(max(0, self.category_input.findData(product.category or "general")))
            self.price_input.setValue(product.price)
            self.purchase_price_input.setValue(product.purchase_price or 0.0)
            self.stock_input.setValue(product.stock_quantity)
            self.store_input.setCurrentText(product.store_id)
            self.currency_input.setCurrentText(product.currency or "NIO")
            self.brand_input.setText(product.brand or "")
            self.supplier_input.setText(product.supplier or "")
            self.location_input.setText(product.location or "")
            self.min_stock_input.setValue(product.min_stock if product.min_stock is not None else 5)
            self.active_check.setChecked(product.is_active if product.is_active is not None else True)
            self.notes_input.setPlainText(product.notes or "")
        else:
            # Default branch from global context
            main_win = self.window()
            if hasattr(main_win, "global_store_filter") and main_win.global_store_filter:
                txt = main_win.global_store_filter.currentText()
                if txt != "Todas":
                    self.store_input.setCurrentText(txt)
            elif getattr(parent, 'current_user', None):
                self.store_input.setCurrentText(parent.current_user.store_id)

        # Admin only can change store / archive state
        is_admin = bool(getattr(parent, 'current_user', None) and parent.current_user.role == "admin")
        self.store_input.setEnabled(is_admin)
        self.active_check.setEnabled(is_admin)

        for w in (self.name_input, self.sku_input, self.barcode_input, self.imei_input, 
                  self.category_input, self.price_input, self.purchase_price_input, self.stock_input,
                  self.store_input, self.currency_input, self.brand_input, self.supplier_input,
                  self.location_input, self.min_stock_input, self.notes_input):
            w.setStyleSheet(input_style)
        self.active_check.setStyleSheet("color: #1e293b; font-size: 12px; font-weight: 600;")

        form_layout.addRow("Nombre:", self.name_input)
        form_layout.addRow("Tipo de Prod. (Categoría):", self.category_input)
        form_layout.addRow("Marca:", self.brand_input)
        form_layout.addRow("SKU:", self.sku_input)
        form_layout.addRow("Cód Barras:", self.barcode_input)
        form_layout.addRow("IMEI:", self.imei_input)
        form_layout.addRow("Proveedor:", self.supplier_input)
        form_layout.addRow("Ubicación:", self.location_input)
        form_layout.addRow(f"Precio Compra ({currency_manager.get_symbol()}):", self.purchase_price_input)
        form_layout.addRow(f"Precio Venta:", self.price_input)
        form_layout.addRow("Moneda:", self.currency_input)
        form_layout.addRow("Stock:", self.stock_input)
        form_layout.addRow("Stock mínimo:", self.min_stock_input)
        form_layout.addRow("Sucursal:", self.store_input)
        form_layout.addRow("", self.active_check)
        form_layout.addRow("Notas:", self.notes_input)
        
        form_widget = QWidget()
        form_widget.setStyleSheet("background: transparent;")
        form_widget.setLayout(form_layout)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        scroll.setWidget(form_widget)
        right_layout.addWidget(scroll, stretch=1)

        # Buttons
        btn_layout = QHBoxLayout()
        save_btn = QPushButton("Guardar")
        save_btn.setStyleSheet("background-color: #25408f; color: white; border-radius: 6px; padding: 8px 18px; font-weight: bold;")
        cancel_btn = QPushButton("Cancelar")
        cancel_btn.setStyleSheet("background-color: #f1f5f9; color: #475569; border-radius: 6px; padding: 8px 14px;")

        save_btn.clicked.connect(self.validate_and_accept)
        cancel_btn.clicked.connect(self.reject)

        btn_layout.addStretch()
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(save_btn)
        right_layout.addLayout(btn_layout)
        
        main_layout.addLayout(right_layout)
        
        self._update_preview()

    def _pick_image(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar Foto", "", "Imágenes (*.png *.jpg *.jpeg *.webp)"
        )
        if file_path:
            filename = os.path.basename(file_path)
            new_path = os.path.join(UPLOADS_DIR, f"{uuid.uuid4().hex[:8]}_{filename}")
            try:
                shutil.copy2(file_path, new_path)
                self.current_image_path = new_path
                self._update_preview()
            except Exception as e:
                QMessageBox.warning(self, "Error", f"No se pudo copiar la imagen: {e}")

    def _clear_image(self):
        self.current_image_path = None
        self._update_preview()

    def _update_preview(self):
        if self.current_image_path and os.path.exists(self.current_image_path):
            pix = QPixmap(self.current_image_path)
            self.img_label.setPixmap(pix.scaled(140, 140, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            self.img_label.clear()
            self.img_label.setText("Sin foto")

    def validate_and_accept(self):
        name = self.name_input.text().strip()
        if not name:
            QMessageBox.warning(self, "Error", "El nombre es obligatorio")
            return

        if self.price_input.value() < self.purchase_price_input.value():
            reply = QMessageBox.question(
                self,
                "Precio menor al costo",
                "El precio de venta es menor al precio de compra.\n¿Deseas guardar de todas formas?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if reply != QMessageBox.Yes:
                return

        def _clean(val):
            v = val.strip()
            return v if v else None

        self.result_data = {
            "name": name,
            "sku": _clean(self.sku_input.text()),
            "barcode": _clean(self.barcode_input.text()),
            "imei": _clean(self.imei_input.text()),
            "category": self.category_input.currentData() or "general",
            "brand": _clean(self.brand_input.text()),
            "supplier": _clean(self.supplier_input.text()),
            "location": _clean(self.location_input.text()),
            "notes": self.notes_input.toPlainText().strip() or None,
            "price": self.price_input.value(),
            "purchase_price": self.purchase_price_input.value(),
            "stock_quantity": self.stock_input.value(),
            "min_stock": self.min_stock_input.value(),
            "is_active": self.active_check.isChecked(),
            "currency": self.currency_input.currentText(),
            "image_path": self.current_image_path,
            "store_id": self.store_input.currentText()
        }
        super().accept()


class StockAdjustDialog(QDialog):
    """Registra un movimiento de stock auditado para uno o varios productos."""

    TYPES = [
        ("Entrada", "entrada"),
        ("Salida", "salida"),
        ("Conteo físico (fijar)", "conteo"),
    ]

    def __init__(self, products, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Movimiento de stock")
        self.resize(680, 470)
        self.setStyleSheet(DIALOG_STYLE)
        self.products = products
        self._rows = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)

        title = QLabel("Movimiento de inventario")
        title.setStyleSheet("font-size: 20px; font-weight: 900; color: #0f172a;")
        subtitle = QLabel("Cada movimiento queda registrado en el historial (auditoría).")
        subtitle.setStyleSheet("font-size: 12px; color: #64748b; font-weight: normal;")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        controls = QHBoxLayout()
        controls.setSpacing(10)
        controls.addWidget(QLabel("Tipo:"))
        self.type_combo = QComboBox()
        for label, key in self.TYPES:
            self.type_combo.addItem(label, key)
        self.type_combo.setStyleSheet("QComboBox { background: white; color: #1e293b; border: 1px solid #cbd5e1; border-radius: 6px; padding: 6px; }")
        controls.addWidget(self.type_combo)

        controls.addWidget(QLabel("Motivo:"))
        self.reason_combo = QComboBox()
        self.reason_combo.setEditable(True)
        self.reason_combo.addItems([
            "Compra a proveedor", "Devolución de cliente", "Corrección de inventario",
            "Daño / pérdida", "Inventario inicial", "Otro",
        ])
        self.reason_combo.setStyleSheet("QComboBox { background: white; color: #1e293b; border: 1px solid #cbd5e1; border-radius: 6px; padding: 6px; }")
        controls.addWidget(self.reason_combo, stretch=1)
        layout.addLayout(controls)

        self.table = QTableWidget(len(products), 3)
        self.table.setHorizontalHeaderLabels(["PRODUCTO", "STOCK ACTUAL", "CANTIDAD"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionMode(QTableWidget.NoSelection)
        self.table.setStyleSheet("""
            QTableWidget { border: 1px solid #e2e8f0; border-radius: 10px; background: white; color: #1e293b; }
            QHeaderView::section { background: #f8fafc; color: #475569; font-weight: bold; padding: 10px; border: none; border-bottom: 1px solid #e2e8f0; }
            QTableWidget::item { padding: 10px; border-bottom: 1px solid #f1f5f9; }
        """)

        for row, product in enumerate(products):
            self.table.setItem(row, 0, QTableWidgetItem(product.name))
            current = QTableWidgetItem(str(product.stock_quantity or 0))
            current.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 1, current)

            spin = NoWheelSpinBox()
            spin.setRange(0, 999999)
            spin.setValue(0)
            spin.setAlignment(Qt.AlignCenter)
            spin.setStyleSheet("QSpinBox { background: white; color: #1e293b; border: 1px solid #cbd5e1; border-radius: 6px; padding: 4px; }")
            self.table.setCellWidget(row, 2, spin)
            self._rows.append((product, spin))
            self.table.setRowHeight(row, 48)

        layout.addWidget(self.table, stretch=1)
        self.type_combo.currentIndexChanged.connect(self._on_type_changed)

        btn_layout = QHBoxLayout()
        cancel_btn = QPushButton("Cancelar")
        cancel_btn.setStyleSheet("background-color: #f1f5f9; color: #475569; border-radius: 6px; padding: 8px 14px;")
        apply_btn = QPushButton("Aplicar movimiento")
        apply_btn.setStyleSheet("background-color: #25408f; color: white; border-radius: 6px; padding: 8px 18px; font-weight: bold;")
        cancel_btn.clicked.connect(self.reject)
        apply_btn.clicked.connect(self._validate)
        btn_layout.addStretch()
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(apply_btn)
        layout.addLayout(btn_layout)

    def _on_type_changed(self):
        is_count = self.type_combo.currentData() == "conteo"
        self.table.setHorizontalHeaderLabels(
            ["PRODUCTO", "STOCK ACTUAL", "STOCK FINAL" if is_count else "CANTIDAD"]
        )
        for product, spin in self._rows:
            if is_count and spin.value() == 0:
                spin.setValue(product.stock_quantity or 0)
            elif not is_count:
                spin.setValue(0)

    def _validate(self):
        if not self.movement_type():
            return
        if not any(self._delta(product, spin) != 0 for product, spin in self._rows):
            QMessageBox.warning(self, "Sin cambios", "Indica al menos una cantidad que modifique el stock.")
            return
        self.accept()

    def movement_type(self):
        return self.type_combo.currentData()

    def reason(self):
        return self.reason_combo.currentText().strip() or None

    def _delta(self, product, spin):
        before = product.stock_quantity or 0
        kind = self.movement_type()
        if kind == "entrada":
            return spin.value()
        if kind == "salida":
            return -spin.value()
        # conteo: el spin es el stock final
        return spin.value() - before

    def changes(self):
        result = []
        for product, spin in self._rows:
            before = product.stock_quantity or 0
            kind = self.movement_type()
            if kind == "conteo":
                after = spin.value()
                delta = after - before
            else:
                delta = self._delta(product, spin)
                after = max(0, before + delta)
                delta = after - before
            if delta == 0:
                continue
            result.append({
                "product": product,
                "delta": delta,
                "qty_before": before,
                "qty_after": after,
                "movement_type": kind,
                "reason": self.reason(),
            })
        return result


class StockMovementDialog(QDialog):
    """Kardex/historial de movimientos de un producto."""

    TYPE_LABELS = {
        "entrada": "Entrada",
        "salida": "Salida",
        "ajuste": "Ajuste",
        "conteo": "Conteo",
    }

    def __init__(self, product, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Historial de stock · {product.name}")
        self.resize(820, 520)
        self.setStyleSheet(DIALOG_STYLE)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(12)

        title = QLabel("Historial de movimientos")
        title.setStyleSheet("font-size: 20px; font-weight: 900; color: #0f172a;")
        subtitle = QLabel(f"{product.name} · Stock actual: {product.stock_quantity or 0}")
        subtitle.setStyleSheet("font-size: 12px; color: #64748b; font-weight: normal;")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        table = QTableWidget()
        table.setColumnCount(8)
        table.setHorizontalHeaderLabels(
            ["FECHA", "TIPO", "CANT.", "ANTES", "DESPUÉS", "MOTIVO", "USUARIO", "REF."]
        )
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        table.horizontalHeader().setSectionResizeMode(5, QHeaderView.Stretch)
        table.verticalHeader().setVisible(False)
        table.setShowGrid(False)
        table.setEditTriggers(QTableWidget.NoEditTriggers)
        table.setSelectionBehavior(QTableWidget.SelectRows)
        table.setStyleSheet("""
            QTableWidget { border: 1px solid #e2e8f0; border-radius: 10px; background: white; color: #1e293b; }
            QHeaderView::section { background: #f8fafc; color: #475569; font-weight: bold; padding: 10px; border: none; border-bottom: 1px solid #e2e8f0; }
            QTableWidget::item { padding: 8px; border-bottom: 1px solid #f1f5f9; }
        """)

        db = LocalSessionLocal()
        try:
            from app.models.user import User
            rows = (
                db.query(StockMovement, User.username)
                .outerjoin(User, StockMovement.user_id == User.id)
                .filter(StockMovement.product_id == product.id)
                .order_by(StockMovement.created_at.desc())
                .all()
            )
            table.setRowCount(len(rows))
            for row, (mv, username) in enumerate(rows):
                fecha = mv.created_at.strftime("%d/%m/%Y %H:%M") if mv.created_at else "—"
                table.setItem(row, 0, QTableWidgetItem(fecha))
                table.setItem(row, 1, QTableWidgetItem(self.TYPE_LABELS.get(mv.movement_type, mv.movement_type)))
                sign = "+" if mv.quantity > 0 else ""
                table.setItem(row, 2, QTableWidgetItem(f"{sign}{mv.quantity}"))
                table.setItem(row, 3, QTableWidgetItem(str(mv.qty_before)))
                table.setItem(row, 4, QTableWidgetItem(str(mv.qty_after)))
                table.setItem(row, 5, QTableWidgetItem(mv.reason or "—"))
                table.setItem(row, 6, QTableWidgetItem(username or "Sistema"))
                table.setItem(row, 7, QTableWidgetItem(mv.reference or "—"))
                table.setRowHeight(row, 36)
        finally:
            db.close()

        layout.addWidget(table, stretch=1)

        close_btn = QPushButton("Cerrar")
        close_btn.setStyleSheet("background-color: #f1f5f9; color: #475569; border-radius: 6px; padding: 8px 16px;")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignRight)


class BatchAddDialog(QDialog):
    """Crea varios productos en una sola operación."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Agregar lote de productos")
        self.resize(860, 520)
        self.setStyleSheet(DIALOG_STYLE)
        self._rows = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)

        title = QLabel("Agregar varios productos")
        title.setStyleSheet("font-size: 20px; font-weight: 900; color: #0f172a;")
        subtitle = QLabel("Completa las filas y presiona Guardar. Deja filas vacías para ignorarlas.")
        subtitle.setStyleSheet("font-size: 12px; color: #64748b; font-weight: normal;")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        self.table = QTableWidget(3, 5)
        self.table.setHorizontalHeaderLabels(["NOMBRE", "CATEGORÍA", "SKU", "PRECIO", "STOCK"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setStyleSheet("""
            QTableWidget { border: 1px solid #e2e8f0; border-radius: 10px; background: white; color: #1e293b; }
            QHeaderView::section { background: #f8fafc; color: #475569; font-weight: bold; padding: 10px; border: none; border-bottom: 1px solid #e2e8f0; }
            QTableWidget::item { padding: 8px; border-bottom: 1px solid #f1f5f9; }
        """)
        categories = CATEGORY_CHOICES
        for row in range(self.table.rowCount()):
            self._setup_row(row, categories)
        layout.addWidget(self.table, stretch=1)

        row_btns = QHBoxLayout()
        add_row_btn = QPushButton("+ Fila")
        add_row_btn.setStyleSheet("background-color: white; color: #2563eb; border: 1px solid #bfdbfe; border-radius: 6px; padding: 6px 12px; font-weight: bold;")
        add_row_btn.clicked.connect(self._add_row)
        remove_row_btn = QPushButton("- Fila")
        remove_row_btn.setStyleSheet("background-color: white; color: #dc2626; border: 1px solid #fecaca; border-radius: 6px; padding: 6px 12px; font-weight: bold;")
        remove_row_btn.clicked.connect(self._remove_row)
        row_btns.addWidget(add_row_btn)
        row_btns.addWidget(remove_row_btn)
        row_btns.addStretch()
        layout.addLayout(row_btns)

        btn_layout = QHBoxLayout()
        cancel_btn = QPushButton("Cancelar")
        cancel_btn.setStyleSheet("background-color: #f1f5f9; color: #475569; border-radius: 6px; padding: 8px 14px;")
        save_btn = QPushButton("Guardar lote")
        save_btn.setStyleSheet("background-color: #25408f; color: white; border-radius: 6px; padding: 8px 18px; font-weight: bold;")
        cancel_btn.clicked.connect(self.reject)
        save_btn.clicked.connect(self._validate)
        btn_layout.addStretch()
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(save_btn)
        layout.addLayout(btn_layout)

    def _setup_row(self, row, categories):
        category_combo = QComboBox()
        for label, key in categories:
            category_combo.addItem(label, key)
        category_combo.setStyleSheet("QComboBox { background: white; color: #1e293b; border: 1px solid #cbd5e1; border-radius: 4px; padding: 4px; }")
        self.table.setCellWidget(row, 1, category_combo)

        price_spin = NoWheelDoubleSpinBox()
        price_spin.setRange(0, 999999.99)
        price_spin.setValue(0.0)
        price_spin.setStyleSheet("QDoubleSpinBox { background: white; color: #1e293b; border: 1px solid #cbd5e1; border-radius: 4px; padding: 4px; }")
        self.table.setCellWidget(row, 3, price_spin)

        stock_spin = NoWheelSpinBox()
        stock_spin.setRange(0, 999999)
        stock_spin.setValue(0)
        stock_spin.setStyleSheet("QSpinBox { background: white; color: #1e293b; border: 1px solid #cbd5e1; border-radius: 4px; padding: 4px; }")
        self.table.setCellWidget(row, 4, stock_spin)

        for col in (0, 2):
            item = QTableWidgetItem("")
            item.setForeground(QColor("#1e293b"))
            self.table.setItem(row, col, item)

    def _add_row(self):
        row = self.table.rowCount()
        self.table.insertRow(row)
        categories = CATEGORY_CHOICES
        self._setup_row(row, categories)
        self.table.setRowHeight(row, 40)

    def _remove_row(self):
        if self.table.rowCount() > 1:
            self.table.removeRow(self.table.rowCount() - 1)

    def _validate(self):
        rows = self.rows_data()
        if not rows:
            QMessageBox.warning(self, "Error", "Agrega al menos un producto con nombre.")
            return
        self.accept()

    def rows_data(self):
        result = []
        for row in range(self.table.rowCount()):
            name_item = self.table.item(row, 0)
            name = name_item.text().strip() if name_item else ""
            if not name:
                continue
            sku_item = self.table.item(row, 2)
            sku = sku_item.text().strip() if sku_item else None
            if not sku:
                sku = None
            category_combo = self.table.cellWidget(row, 1)
            category = (category_combo.currentData() if category_combo else None) or "general"
            price_spin = self.table.cellWidget(row, 3)
            price = price_spin.value() if price_spin else 0.0
            stock_spin = self.table.cellWidget(row, 4)
            stock = stock_spin.value() if stock_spin else 0
            result.append({
                "name": name,
                "category": category,
                "sku": sku,
                "price": price,
                "stock_quantity": stock,
            })
        return result


class ProductDetailDialog(QDialog):
    """Ficha completa del producto con su historial de movimientos."""

    TYPE_LABELS = {
        "entrada": "Entrada",
        "salida": "Salida",
        "ajuste": "Ajuste",
        "conteo": "Conteo",
    }

    def __init__(self, product, parent=None, show_financials=True):
        super().__init__(parent)
        self.setWindowTitle(f"Ficha · {product.name}")
        self.resize(900, 640)
        self.setStyleSheet(DIALOG_STYLE)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)

        title = QLabel(product.name)
        title.setStyleSheet("font-size: 22px; font-weight: 900; color: #0f172a;")
        layout.addWidget(title)

        status_text, status_color = _status_info(product)
        badge = QLabel(f"  {status_text}  ")
        badge.setStyleSheet(
            f"color: {status_color}; background: transparent; border: 1px solid {status_color};"
            "border-radius: 9px; font-size: 11px; font-weight: 800; padding: 3px 8px;"
        )
        badge.setFixedWidth(110)
        badge.setAlignment(Qt.AlignCenter)
        layout.addWidget(badge, alignment=Qt.AlignLeft)

        cat_label = {
            "cellphone": "Celular",
            "spare_part": "Repuesto",
            "accessory": "Accesorio",
            "general": "General",
        }.get(product.category, product.category or "General")

        stock = product.stock_quantity or 0
        min_stock = product.min_stock if product.min_stock is not None else 5
        margin = "—"
        if product.price and product.price > 0 and product.purchase_price:
            margin = f"{((product.price - product.purchase_price) / product.price) * 100:.1f}%"

        fields = [
            ("Categoría", cat_label),
            ("Marca", product.brand or "—"),
            ("SKU", product.sku or "—"),
            ("Código de barras", product.barcode or "—"),
            ("IMEI / Serial", product.imei or "—"),
            ("Proveedor", product.supplier or "—"),
            ("Ubicación", product.location or "—"),
            ("Sucursal", product.store_id or "—"),
            ("Stock actual", str(stock)),
            ("Stock mínimo", str(min_stock)),
        ]
        if show_financials:
            fields.extend([
                ("Costo", currency_manager.format(product.purchase_price or 0)),
                ("Precio de venta", currency_manager.format(product.price or 0)),
                ("Margen", margin),
            ])
        fields.append(("Moneda", product.currency or "NIO"))

        grid = QGridLayout()
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(2)
        for index, (label, value) in enumerate(fields):
            block = index // 2
            col = (index % 2) * 2
            lbl = QLabel(label.upper())
            lbl.setStyleSheet("color: #94a3b8; font-size: 10px; font-weight: 800; letter-spacing: 0.5px;")
            val = QLabel(str(value))
            val.setStyleSheet("color: #0f172a; font-size: 13px; font-weight: 600; padding-bottom: 6px;")
            val.setWordWrap(True)
            grid.addWidget(lbl, block * 2, col)
            grid.addWidget(val, block * 2 + 1, col)

        grid_container = QFrame()
        grid_container.setStyleSheet("QFrame { background: white; border: 1px solid #e2e8f0; border-radius: 10px; }")
        grid_container.setLayout(grid)
        grid.setContentsMargins(18, 16, 18, 16)
        layout.addWidget(grid_container)

        if product.notes:
            notes_lbl = QLabel(f"Notas: {product.notes}")
            notes_lbl.setWordWrap(True)
            notes_lbl.setStyleSheet("color: #475569; font-size: 12px; background: #f8fafc; border-radius: 8px; padding: 10px;")
            layout.addWidget(notes_lbl)

        history_title = QLabel("Historial de movimientos")
        history_title.setStyleSheet("font-size: 14px; font-weight: 800; color: #0f172a; margin-top: 6px;")
        layout.addWidget(history_title)

        table = QTableWidget()
        table.setColumnCount(8)
        table.setHorizontalHeaderLabels(
            ["FECHA", "TIPO", "CANT.", "ANTES", "DESPUÉS", "MOTIVO", "USUARIO", "REF."]
        )
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        table.horizontalHeader().setSectionResizeMode(5, QHeaderView.Stretch)
        table.verticalHeader().setVisible(False)
        table.setShowGrid(False)
        table.setEditTriggers(QTableWidget.NoEditTriggers)
        table.setSelectionBehavior(QTableWidget.SelectRows)
        table.setStyleSheet("""
            QTableWidget { border: 1px solid #e2e8f0; border-radius: 10px; background: white; color: #1e293b; }
            QHeaderView::section { background: #f8fafc; color: #475569; font-weight: bold; padding: 9px; border: none; border-bottom: 1px solid #e2e8f0; }
            QTableWidget::item { padding: 7px; border-bottom: 1px solid #f1f5f9; }
        """)

        db = LocalSessionLocal()
        try:
            from app.models.user import User

            rows = (
                db.query(StockMovement, User.username)
                .outerjoin(User, StockMovement.user_id == User.id)
                .filter(StockMovement.product_id == product.id)
                .order_by(StockMovement.created_at.desc())
                .limit(100)
                .all()
            )
            table.setRowCount(len(rows))
            for row, (mv, username) in enumerate(rows):
                fecha = mv.created_at.strftime("%d/%m/%Y %H:%M") if mv.created_at else "—"
                table.setItem(row, 0, QTableWidgetItem(fecha))
                table.setItem(row, 1, QTableWidgetItem(self.TYPE_LABELS.get(mv.movement_type, mv.movement_type)))
                sign = "+" if mv.quantity > 0 else ""
                table.setItem(row, 2, QTableWidgetItem(f"{sign}{mv.quantity}"))
                table.setItem(row, 3, QTableWidgetItem(str(mv.qty_before)))
                table.setItem(row, 4, QTableWidgetItem(str(mv.qty_after)))
                table.setItem(row, 5, QTableWidgetItem(mv.reason or "—"))
                table.setItem(row, 6, QTableWidgetItem(username or "Sistema"))
                table.setItem(row, 7, QTableWidgetItem(mv.reference or "—"))
                table.setRowHeight(row, 32)
        finally:
            db.close()

        layout.addWidget(table, stretch=1)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        close_btn = QPushButton("Cerrar")
        close_btn.setStyleSheet("background-color: #f1f5f9; color: #475569; border-radius: 6px; padding: 8px 18px; font-weight: bold;")
        close_btn.clicked.connect(self.accept)
        btn_row.addWidget(close_btn)
        layout.addLayout(btn_row)


def _status_info(product):
    """Devuelve (texto, color) del estado operativo del producto."""
    if product.is_active is False:
        return "Archivado", "#64748b"
    stock = product.stock_quantity or 0
    min_stock = product.min_stock if product.min_stock is not None else 5
    if stock <= 0:
        return "Sin stock", "#dc2626"
    if stock <= min_stock:
        return "Bajo stock", "#d97706"
    return "Disponible", "#047857"


def _detect_brand(name):
    lowered = (name or "").lower()
    for token, brand in (
        ("iphone", "Apple"), ("apple", "Apple"), ("ipad", "Apple"), ("macbook", "Apple"),
        ("samsung", "Samsung"), ("galaxy", "Samsung"),
        ("xiaomi", "Xiaomi"), ("redmi", "Xiaomi"), ("poco", "Xiaomi"),
        ("motorola", "Motorola"), ("moto ", "Motorola"),
        ("huawei", "Huawei"), ("honor", "Honor"), ("zte", "ZTE"),
        ("tecno", "Tecno"), ("infinix", "Infinix"), ("realme", "Realme"),
        ("oppo", "Oppo"), ("nokia", "Nokia"),
    ):
        if token in lowered:
            return brand
    return ""


class ProductsView(SkeletonViewMixin, QWidget):
    SKELETON_KIND = "products"

    PAGE_SIZE = 25

    CATEGORY_LABELS = {
        "cellphone": "Celular",
        "spare_part": "Repuesto",
        "accessory": "Accesorio",
        "general": "General",
    }

    def __init__(self, current_user=None):
        super().__init__()
        self.current_user = current_user
        self._products = []
        self._total = 0
        self.page = 0
        self._reload_pending = False
        self._loader = None
        self._load_generation = 0

        self.setStyleSheet("""
            background-color: #f8fafc;
            QComboBox QAbstractItemView {
                background-color: white; color: #1e293b;
                selection-background-color: #3b82f6; selection-color: white;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(12)

        layout.addLayout(self._build_header())
        layout.addWidget(self._build_filters())
        layout.addWidget(self._build_summary())
        layout.addWidget(self._build_table(), stretch=1)

        self._overlay = LoadingOverlay(self, "Cargando productos")

        self._init_skeleton()

        self.load_data()
    # ------------------------------------------------------------------ UI
    def _btn(self, text, kind="ghost"):
        styles = {
            "primary": "background-color: #25408f; color: white; border: none; border-radius: 8px; padding: 9px 16px; font-weight: bold; font-size: 13px;",
            "ghost": "background-color: white; color: #1e293b; border: 1px solid #cbd5e1; border-radius: 8px; padding: 9px 16px; font-weight: bold; font-size: 13px;",
            "green": "background-color: #ecfdf5; color: #047857; border: 1px solid #a7f3d0; border-radius: 8px; padding: 9px 16px; font-weight: bold; font-size: 13px;",
            "violet": "background-color: #f5f3ff; color: #6d28d9; border: 1px solid #ddd6fe; border-radius: 8px; padding: 9px 16px; font-weight: bold; font-size: 13px;",
            "amber": "background-color: #fffbeb; color: #b45309; border: 1px solid #fde68a; border-radius: 8px; padding: 9px 16px; font-weight: bold; font-size: 13px;",
            "red": "background-color: #fef2f2; color: #dc2626; border: 1px solid #fecaca; border-radius: 8px; padding: 9px 16px; font-weight: bold; font-size: 13px;",
        }
        button = QPushButton(text)
        button.setCursor(Qt.PointingHandCursor)
        button.setStyleSheet(styles.get(kind, styles["ghost"]))
        return button

    def _build_header(self):
        header = QHBoxLayout()
        titles = QVBoxLayout()
        title = QLabel("Inventario")
        title.setStyleSheet("font-size: 28px; font-weight: 900; color: #0f172a;")
        subtitle = QLabel("Catálogo de equipos, repuestos y accesorios con control de stock auditado")
        subtitle.setStyleSheet("font-size: 13px; color: #64748b;")
        titles.addWidget(title)
        titles.addWidget(subtitle)
        header.addLayout(titles)
        header.addStretch()

        self.btn_refresh = self._btn("Actualizar")
        self.btn_import = self._btn("Importar")
        self.btn_export = self._btn("Exportar")
        self.btn_batch = self._btn("+ Lote", "violet")
        self.btn_devices = self._btn("Teléfonos", "green")
        self.btn_add = self._btn("+ Nuevo producto", "primary")

        self.btn_refresh.clicked.connect(self.load_data)
        self.btn_import.clicked.connect(self.import_csv)
        self.btn_export.clicked.connect(self.export_csv)
        self.btn_batch.clicked.connect(self.add_batch)
        self.btn_devices.clicked.connect(self.open_device_units)
        self.btn_add.clicked.connect(self.add_product)

        header.addWidget(self.btn_refresh)
        header.addWidget(self.btn_import)
        header.addWidget(self.btn_export)
        header.addWidget(self.btn_batch)
        header.addWidget(self.btn_devices)
        header.addWidget(self.btn_add)
        return header

    def _build_filters(self):
        container = QFrame()
        container.setStyleSheet("QFrame#Filters { background: white; border: 1px solid #e2e8f0; border-radius: 10px; }")
        container.setObjectName("Filters")
        row = QHBoxLayout(container)
        row.setContentsMargins(14, 12, 14, 12)
        row.setSpacing(10)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Buscar por nombre, marca, SKU, IMEI o código de barras...")
        self.search_input.setStyleSheet(
            "padding: 9px 12px; border-radius: 7px; border: 1px solid #cbd5e1;"
            "background-color: #f8fafc; color: #1e293b; font-size: 13px;"
        )
        self.search_input.setClearButtonEnabled(True)
        row.addWidget(self.search_input, stretch=2)

        self.category_filter = QComboBox()
        for label, key in (
            ("Todas las categorías", None),
            ("Celulares", "cellphone"),
            ("Repuestos", "spare_part"),
            ("Accesorios", "accessory"),
            ("General", "general"),
        ):
            self.category_filter.addItem(label, key)
        self._style_combo(self.category_filter)
        row.addWidget(self.category_filter)

        self.status_filter = QComboBox()
        for label, key in (
            ("Todos los estados", None),
            ("Activos", "active"),
            ("Bajo stock", "low"),
            ("Sin stock", "out"),
            ("Con stock", "in"),
            ("Archivados", "archived"),
        ):
            self.status_filter.addItem(label, key)
        self._style_combo(self.status_filter)
        row.addWidget(self.status_filter)

        self.order_filter = QComboBox()
        for label, key in (
            ("Nombre A-Z", "name"),
            ("Nombre Z-A", "name_desc"),
            ("Precio: menor a mayor", "price_asc"),
            ("Precio: mayor a menor", "price_desc"),
            ("Stock: menor a mayor", "stock_asc"),
            ("Stock: mayor a menor", "stock_desc"),
            ("Más recientes", "recent"),
        ):
            self.order_filter.addItem(label, key)
        self._style_combo(self.order_filter)
        row.addWidget(self.order_filter)

        self.search_timer = QTimer(self)
        self.search_timer.setSingleShot(True)
        self.search_timer.timeout.connect(self._on_filters_changed)
        self.search_input.textChanged.connect(lambda: self.search_timer.start(300))
        self.search_input.returnPressed.connect(self._on_filters_changed)
        self.category_filter.currentIndexChanged.connect(self._on_filters_changed)
        self.status_filter.currentIndexChanged.connect(self._on_filters_changed)
        self.order_filter.currentIndexChanged.connect(self._on_filters_changed)

        self.btn_clear_filters = self._btn("Limpiar filtros")
        self.btn_clear_filters.setMinimumHeight(36)
        self.btn_clear_filters.setEnabled(False)
        self.btn_clear_filters.clicked.connect(self._clear_filters)
        row.addWidget(self.btn_clear_filters)

        self._search_shortcut = QShortcut(QKeySequence("Ctrl+F"), self)
        self._search_shortcut.activated.connect(
            lambda: (self.search_input.setFocus(), self.search_input.selectAll())
        )

        return container

    def _build_summary(self):
        """Compact, real-time inventory landmarks above the table."""
        container = QFrame()
        container.setObjectName("InventorySummary")
        container.setStyleSheet(
            "#InventorySummary { background:#ffffff; border:1px solid #e2e8f0; "
            "border-radius:10px; }"
        )
        row = QHBoxLayout(container)
        row.setContentsMargins(12, 10, 12, 10)
        row.setSpacing(8)
        self.summary_values = {}
        cards = [
            ("total", "Resultados", "#1d4ed8"),
            ("active", "Activos", "#047857"),
            ("low", "Bajo stock", "#b45309"),
            ("out", "Sin stock", "#dc2626"),
        ]
        if self._is_admin():
            cards.append(("retail_value", "Valor venta", "#6d28d9"))
        for key, label, color in cards:
            card = QFrame()
            card.setObjectName("InventorySummaryCard")
            card.setStyleSheet(
                f"#InventorySummaryCard {{ background:#f8fafc; border-left:3px solid {color}; "
                "border-radius:6px; }}"
            )
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(10, 7, 10, 7)
            card_layout.setSpacing(1)
            caption = QLabel(label.upper())
            caption.setStyleSheet("color:#64748b; font-size:10px; font-weight:800; letter-spacing:0.4px;")
            value = QLabel("—")
            value.setStyleSheet(f"color:{color}; font-size:18px; font-weight:900;")
            card_layout.addWidget(caption)
            card_layout.addWidget(value)
            row.addWidget(card, 1)
            self.summary_values[key] = value
        return container

    def _clear_filters(self):
        for widget in (self.search_input, self.category_filter, self.status_filter, self.order_filter):
            widget.blockSignals(True)
        try:
            self.search_input.clear()
            self.category_filter.setCurrentIndex(0)
            self.status_filter.setCurrentIndex(0)
            self.order_filter.setCurrentIndex(0)
        finally:
            for widget in (self.search_input, self.category_filter, self.status_filter, self.order_filter):
                widget.blockSignals(False)
        self._on_filters_changed()

    def _update_summary_cards(self, summary):
        summary = summary or {}
        values = {
            "total": f"{self._total:,}",
            "active": f"{summary.get('active', 0):,}",
            "low": f"{summary.get('low', 0):,}",
            "out": f"{summary.get('out', 0):,}",
            "retail_value": currency_manager.format(summary.get("retail_value", 0)),
        }
        for key, label in self.summary_values.items():
            label.setText(values.get(key, "—"))

    def _style_combo(self, combo):
        combo.setStyleSheet(
            "QComboBox { background: white; color: #1e293b; border: 1px solid #cbd5e1;"
            "border-radius: 7px; padding: 8px 10px; font-size: 13px; min-width: 130px; }"
        )

    def _build_table(self):
        container = QFrame()
        container.setObjectName("ProductsContainer")
        container.setStyleSheet("#ProductsContainer { background-color: white; border-radius: 12px; border: 1px solid #e2e8f0; }")
        table_layout = QVBoxLayout(container)
        table_layout.setContentsMargins(16, 14, 16, 14)
        table_layout.setSpacing(10)

        actions = QHBoxLayout()
        actions.setSpacing(8)

        self.btn_view = self._btn("Ver ficha")
        self.btn_edit = self._btn("Editar")
        self.btn_stock = self._btn("Ajustar stock", "green")
        self.btn_bulk = self._btn("Acciones masivas")
        self.btn_archive = self._btn("Archivar", "amber")
        self.btn_activate = self._btn("Restaurar")
        self.btn_delete = self._btn("Eliminar", "red")
        for button in (
            self.btn_view, self.btn_edit, self.btn_stock,
            self.btn_archive, self.btn_activate, self.btn_delete,
            self.btn_bulk,
        ):
            button.setEnabled(False)
            actions.addWidget(button)

        self.btn_view.clicked.connect(self.view_product)
        self.btn_edit.clicked.connect(self.edit_product)
        self.btn_stock.clicked.connect(self.adjust_stock)
        self.btn_archive.clicked.connect(lambda: self._set_active(False))
        self.btn_activate.clicked.connect(lambda: self._set_active(True))
        self.btn_delete.clicked.connect(self.delete_product)

        bulk_menu = QMenu(self.btn_bulk)
        act_category = bulk_menu.addAction("Cambiar categoría")
        act_price = bulk_menu.addAction("Ajustar precio %")
        act_min = bulk_menu.addAction("Fijar stock mínimo")
        act_margin = bulk_menu.addAction("Fijar margen % (admin)")
        act_labels = bulk_menu.addAction("Etiquetas PDF")
        act_category.triggered.connect(self._bulk_change_category)
        act_price.triggered.connect(self._bulk_adjust_price)
        act_min.triggered.connect(self._bulk_set_min_stock)
        act_margin.triggered.connect(self._bulk_set_margin)
        act_labels.triggered.connect(self.print_labels)
        self.btn_bulk.setMenu(bulk_menu)

        actions.addStretch()
        self.count_label = QLabel("")
        self.count_label.setStyleSheet("color: #64748b; font-size: 12px; font-weight: 600;")
        actions.addWidget(self.count_label)
        table_layout.addLayout(actions)

        self.table = QTableWidget()
        self.table.setColumnCount(11)
        self.table.setHorizontalHeaderLabels([
            "FOTO", "PRODUCTO", "CATEGORÍA", "SKU / IMEI", "STOCK",
            "MÍN.", "COSTO", "PRECIO", "MARGEN", "SUCURSAL", "ESTADO",
        ])
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        for column in range(11):
            if column != 1:
                header.setSectionResizeMode(column, QHeaderView.ResizeToContents)
        header.setMinimumSectionSize(58)
        self.table.setStyleSheet("""
            QTableWidget { border: none; gridline-color: #f1f5f9; font-size: 13px; color: #1e293b; background-color: white; alternate-background-color: #fbfdff; }
            QTableWidget::item { padding: 10px 8px; border-bottom: 1px solid #f1f5f9; color: #0f172a; }
            QTableWidget::item:selected { background-color: #eff6ff; color: #1d4ed8; font-weight: bold; }
            QHeaderView::section {
                background-color: #f8fafc; color: #64748b; font-weight: bold; font-size: 11px;
                border: none; border-bottom: 1px solid #e2e8f0; padding: 10px 8px; text-align: left;
            }
        """)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setWordWrap(False)
        self.table.setFocusPolicy(Qt.StrongFocus)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.ExtendedSelection)
        self.table.setIconSize(QSize(44, 44))
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._show_context_menu)
        self.table.itemSelectionChanged.connect(self._on_select)
        self.table.doubleClicked.connect(self.view_product)

        # Costo/margen solo para administradores
        if not self._is_admin():
            self.table.setColumnHidden(6, True)
            self.table.setColumnHidden(8, True)
            self.btn_archive.setVisible(False)
            self.btn_activate.setVisible(False)
            self.btn_delete.setVisible(False)

        table_layout.addWidget(self.table, stretch=1)

        self.empty_state = QLabel("No hay productos que coincidan con los filtros.")
        self.empty_state.setAlignment(Qt.AlignCenter)
        self.empty_state.setStyleSheet("color: #94a3b8; font-size: 14px; font-weight: 600; padding: 30px;")
        self.empty_state.setVisible(False)
        table_layout.addWidget(self.empty_state)

        footer = QHBoxLayout()
        self.range_label = QLabel("")
        self.range_label.setStyleSheet("color: #94a3b8; font-size: 12px;")
        footer.addWidget(self.range_label)
        footer.addStretch()

        self.btn_prev = QPushButton("Anterior")
        self.btn_next = QPushButton("Siguiente")
        for button in (self.btn_prev, self.btn_next):
            button.setCursor(Qt.PointingHandCursor)
            button.setStyleSheet(
                "background: white; color: #334155; border: 1px solid #cbd5e1;"
                "border-radius: 6px; padding: 6px 12px; font-weight: bold; font-size: 12px;"
            )
        self.page_label = QLabel("Página 1")
        self.page_label.setStyleSheet("color: #475569; font-size: 12px; font-weight: 700; padding: 0 6px;")
        self.btn_prev.clicked.connect(self._go_prev)
        self.btn_next.clicked.connect(self._go_next)
        footer.addWidget(self.btn_prev)
        footer.addWidget(self.page_label)
        footer.addWidget(self.btn_next)
        table_layout.addLayout(footer)

        return container

    # ------------------------------------------------------------- helpers
    def _is_admin(self):
        return bool(self.current_user and getattr(self.current_user, "role", "") == "admin")

    def _user_id(self):
        return getattr(self.current_user, "id", None) if self.current_user else None

    def _current_store_filter(self):
        if not self._is_admin():
            return getattr(self.current_user, "store_id", "JCEL")
        main_win = self.window()
        if hasattr(main_win, "global_store_filter") and main_win.global_store_filter:
            text = main_win.global_store_filter.currentText()
            if text != "Todas":
                return text
        return None

    def _on_filters_changed(self, *_):
        self.page = 0
        if hasattr(self, "btn_clear_filters"):
            self.btn_clear_filters.setEnabled(bool(
                self.search_input.text().strip()
                or self.category_filter.currentData()
                or self.status_filter.currentData()
                or self.order_filter.currentData() != "name"
            ))
        self.load_data()

    def _go_prev(self):
        if self.page > 0:
            self.page -= 1
            self.load_data()

    def _go_next(self):
        if (self.page + 1) * self.PAGE_SIZE < self._total:
            self.page += 1
            self.load_data()

    # -------------------------------------------------------------- loading
    def load_data(self):
        self._load_generation += 1
        generation = self._load_generation
        if self._loader is not None and self._loader.isRunning():
            self._reload_pending = True
            return

        filters = {
            "store_filter": self._current_store_filter(),
            "search_text": self.search_input.text().strip(),
            "category": self.category_filter.currentData(),
            "status": self.status_filter.currentData(),
            "order_key": self.order_filter.currentData(),
            "offset": self.page * self.PAGE_SIZE,
            "limit": self.PAGE_SIZE,
        }
        self.show_skeleton("Cargando inventario...")
        self._overlay.show_overlay("Cargando productos")
        self._loader = BackgroundLoader(lambda: self._fetch_products(**filters))
        self._loader.loaded.connect(lambda result, gen=generation: self._on_products_loaded(gen, result))
        self._loader.start()

    def _fetch_products(self, store_filter, search_text, category, status, order_key, offset, limit):
        from sqlalchemy import func, or_
        from types import SimpleNamespace

        db = LocalSessionLocal()
        try:
            query = db.query(Product)
            if store_filter:
                query = query.filter(Product.store_id == store_filter)

            if search_text:
                like = f"%{search_text}%"
                query = query.filter(or_(
                    Product.name.ilike(like),
                    Product.sku.ilike(like),
                    Product.barcode.ilike(like),
                    Product.imei.ilike(like),
                    Product.brand.ilike(like),
                    Product.supplier.ilike(like),
                    Product.location.ilike(like),
                    Product.notes.ilike(like),
                    Product.id.in_(
                        db.query(DeviceUnit.product_id).filter(or_(
                            DeviceUnit.imei1.ilike(like),
                            DeviceUnit.imei2.ilike(like),
                            DeviceUnit.serial_number.ilike(like),
                        ))
                    ),
                ))

            if category:
                query = query.filter(Product.category == category)

            if status == "archived":
                query = query.filter(Product.is_active == False)  # noqa: E712
            elif status is not None:
                query = query.filter(or_(Product.is_active == True, Product.is_active.is_(None)))  # noqa: E712
                if status == "low":
                    query = query.filter(
                        Product.stock_quantity > 0,
                        Product.stock_quantity <= func.coalesce(Product.min_stock, 5),
                    )
                elif status == "out":
                    query = query.filter(Product.stock_quantity <= 0)
                elif status == "in":
                    query = query.filter(Product.stock_quantity > 0)

            total = query.count()

            active_query = query.filter(or_(Product.is_active == True, Product.is_active.is_(None)))  # noqa: E712
            low_query = active_query.filter(
                Product.stock_quantity > 0,
                Product.stock_quantity <= func.coalesce(Product.min_stock, 5),
            )
            out_query = active_query.filter(Product.stock_quantity <= 0)
            archived_query = query.filter(Product.is_active == False)  # noqa: E712

            # Valorización en USD para que format() la muestre en la moneda global.
            cost_value_usd = 0.0
            retail_value_usd = 0.0
            for cur, purchase, price, stock in active_query.with_entities(
                Product.currency, Product.purchase_price, Product.price, Product.stock_quantity
            ).all():
                qty = stock or 0
                if qty <= 0:
                    continue
                from_cur = cur or "NIO"
                cost_value_usd += currency_manager.convert_between((purchase or 0) * qty, from_cur, "USD")
                retail_value_usd += currency_manager.convert_between((price or 0) * qty, from_cur, "USD")

            summary = {
                "total": total,
                "active": active_query.with_entities(func.count(Product.id)).scalar() or 0,
                "low": low_query.with_entities(func.count(Product.id)).scalar() or 0,
                "out": out_query.with_entities(func.count(Product.id)).scalar() or 0,
                "archived": archived_query.with_entities(func.count(Product.id)).scalar() or 0,
                "cost_value": cost_value_usd,
                "retail_value": retail_value_usd,
            }

            order_map = {
                "name": Product.name.asc(),
                "name_desc": Product.name.desc(),
                "price_asc": Product.price.asc(),
                "price_desc": Product.price.desc(),
                "stock_asc": Product.stock_quantity.asc(),
                "stock_desc": Product.stock_quantity.desc(),
                "recent": Product.created_at.desc(),
            }
            query = query.order_by(order_map.get(order_key, Product.name.asc()))
            rows = query.offset(offset).limit(limit).all()

            items = [
                SimpleNamespace(
                    id=p.id, name=p.name, brand=p.brand, category=p.category,
                    sku=p.sku, barcode=p.barcode, imei=p.imei, supplier=p.supplier,
                    location=p.location, notes=p.notes, price=p.price,
                    purchase_price=p.purchase_price, stock_quantity=p.stock_quantity,
                    min_stock=p.min_stock, store_id=p.store_id, currency=p.currency,
                    image_path=p.image_path, is_active=p.is_active,
                )
                for p in rows
            ]
            return {"items": items, "total": total, "summary": summary}
        finally:
            db.close()

    def _on_products_loaded(self, generation, result):
        self._loader = None
        if self._reload_pending:
            self._reload_pending = False
            self.load_data()
            return
        if generation != self._load_generation:
            return
        self._overlay.hide_overlay()
        self.hide_skeleton(min_ms=320)
        if isinstance(result, Exception):
            QMessageBox.critical(self, "Error", f"Error cargando productos: {result}")
            return
        if hasattr(result, "get"):
            self._apply_products(result.get("items", []), result.get("total", 0), result.get("summary"))
        else:
            self._apply_products(result, len(result), None)

    def _apply_products(self, products, total, summary=None):
        # Si la página quedó fuera de rango, retrocede a la última válida.
        if not products and total > 0 and self.page > 0:
            self.page = max(0, (total - 1) // self.PAGE_SIZE)
            self.load_data()
            return

        self._products = products
        self._total = total
        self._summary = summary or {}
        self._update_summary_cards(self._summary)
        self.table.setRowCount(len(products))

        for row, p in enumerate(products):
            image_item = QTableWidgetItem()
            if p.image_path and os.path.exists(p.image_path):
                pix = QPixmap(p.image_path)
                if not pix.isNull():
                    image_item.setIcon(QIcon(pix.scaled(44, 44, Qt.KeepAspectRatio, Qt.SmoothTransformation)))
            else:
                image_item.setText("—")
            image_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 0, image_item)

            brand = p.brand or _detect_brand(p.name)
            product_item = QTableWidgetItem(f"{brand} · {p.name}" if brand else p.name)
            font = product_item.font()
            font.setBold(True)
            product_item.setFont(font)
            tooltip = []
            if p.supplier:
                tooltip.append(f"Proveedor: {p.supplier}")
            if p.location:
                tooltip.append(f"Ubicación: {p.location}")
            if p.notes:
                tooltip.append(f"Notas: {p.notes}")
            if tooltip:
                product_item.setToolTip("\n".join(tooltip))
            self.table.setItem(row, 1, product_item)

            category_item = QTableWidgetItem(self.CATEGORY_LABELS.get(p.category, p.category or "General"))
            category_item.setForeground(QBrush(QColor("#475569")))
            self.table.setItem(row, 2, category_item)

            ids = list(filter(None, [p.sku, p.barcode, p.imei]))
            ids_item = QTableWidgetItem(" / ".join(ids) if ids else "—")
            ids_item.setForeground(QBrush(QColor("#64748b")))
            if ids:
                ids_item.setToolTip("\n".join(ids))
            self.table.setItem(row, 3, ids_item)

            stock = p.stock_quantity or 0
            min_stock = p.min_stock if p.min_stock is not None else 5
            stock_item = QTableWidgetItem(str(stock))
            stock_item.setTextAlignment(Qt.AlignCenter)
            stock_font = stock_item.font()
            stock_font.setBold(True)
            stock_item.setFont(stock_font)
            if p.is_active is False:
                stock_color = "#94a3b8"
            elif stock <= 0:
                stock_color = "#dc2626"
            elif stock <= min_stock:
                stock_color = "#d97706"
            else:
                stock_color = "#047857"
            stock_item.setForeground(QBrush(QColor(stock_color)))
            self.table.setItem(row, 4, stock_item)

            min_item = QTableWidgetItem(str(min_stock))
            min_item.setTextAlignment(Qt.AlignCenter)
            min_item.setForeground(QBrush(QColor("#94a3b8")))
            self.table.setItem(row, 5, min_item)

            cost_item = QTableWidgetItem(currency_manager.format(p.purchase_price or 0))
            cost_item.setForeground(QBrush(QColor("#64748b")))
            self.table.setItem(row, 6, cost_item)

            price_item = QTableWidgetItem(currency_manager.format(p.price or 0))
            price_font = price_item.font()
            price_font.setBold(True)
            price_item.setFont(price_font)
            self.table.setItem(row, 7, price_item)

            margin_text = "—"
            if p.price and p.price > 0 and p.purchase_price:
                margin_text = f"{((p.price - p.purchase_price) / p.price) * 100:.0f}%"
            margin_item = QTableWidgetItem(margin_text)
            margin_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 8, margin_item)

            self.table.setItem(row, 9, QTableWidgetItem(p.store_id or "—"))

            status_text, status_color = _status_info(p)
            status_item = QTableWidgetItem(status_text)
            status_item.setTextAlignment(Qt.AlignCenter)
            status_item.setForeground(QBrush(QColor(status_color)))
            status_font = status_item.font()
            status_font.setBold(True)
            status_item.setFont(status_font)
            self.table.setItem(row, 10, status_item)

            if p.is_active is False:
                row_color = QColor("#f8fafc")
            elif stock <= 0:
                row_color = QColor("#fff7f7")
            elif stock <= min_stock:
                row_color = QColor("#fffbeb")
            else:
                row_color = QColor("#ffffff")
            for column in range(self.table.columnCount()):
                cell = self.table.item(row, column)
                if cell:
                    cell.setBackground(row_color)

            self.table.setRowHeight(row, 60)

        self.empty_state.setVisible(len(products) == 0)
        self.table.setVisible(len(products) > 0)
        self._update_pagination(total)
        self._on_select()

    def _update_pagination(self, total):
        pages = max(1, (total + self.PAGE_SIZE - 1) // self.PAGE_SIZE)
        start = self.page * self.PAGE_SIZE + 1 if total else 0
        end = min(total, (self.page + 1) * self.PAGE_SIZE)

        summary = getattr(self, "_summary", {}) or {}
        parts = [f"{total} producto(s)"]
        if summary:
            parts.append(f"{summary.get('active', 0)} activos")
            if summary.get("low", 0):
                parts.append(f"{summary['low']} bajo stock")
            if summary.get("out", 0):
                parts.append(f"{summary['out']} sin stock")
            if summary.get("archived", 0):
                parts.append(f"{summary['archived']} archivados")
            if self._is_admin():
                cost = currency_manager.format(summary.get("cost_value", 0))
                retail = currency_manager.format(summary.get("retail_value", 0))
                parts.append(f"Costo: {cost}")
                parts.append(f"Venta: {retail}")
        self.count_label.setText(" · ".join(parts))
        self.range_label.setText(f"Mostrando {start}-{end} de {total}" if total else "")
        self.page_label.setText(f"Página {self.page + 1} de {pages}")
        self.btn_prev.setEnabled(self.page > 0)
        self.btn_next.setEnabled(end < total)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.resize_skeleton()
        if hasattr(self, "_overlay") and self._overlay.isVisible():
            self._overlay.setGeometry(self.rect())

    # ------------------------------------------------------------ selection
    def _selected_products(self):
        rows = sorted({index.row() for index in self.table.selectionModel().selectedRows()})
        return [self._products[row] for row in rows if 0 <= row < len(self._products)]

    def _write_allowed(self):
        try:
            assert_operational()
            return True
        except RuntimeError as exc:
            QMessageBox.warning(self, "Conexión requerida", str(exc))
            return False

    def _on_select(self):
        selected = self._selected_products()
        has_selection = bool(selected)
        active_selection = [p for p in selected if p.is_active is not False]
        archived_selection = [p for p in selected if p.is_active is False]

        self.btn_view.setEnabled(len(selected) == 1)
        self.btn_edit.setEnabled(len(selected) == 1)
        self.btn_stock.setEnabled(bool(active_selection))
        self.btn_archive.setEnabled(self._is_admin() and bool(active_selection))
        self.btn_activate.setEnabled(self._is_admin() and bool(archived_selection))
        self.btn_delete.setEnabled(len(selected) == 1 and self._is_admin())
        self.btn_bulk.setEnabled(bool(selected))

    def _show_context_menu(self, pos):
        index = self.table.indexAt(pos)
        if not index.isValid():
            return
        selected_rows = {i.row() for i in self.table.selectionModel().selectedRows()}
        if index.row() not in selected_rows:
            self.table.selectRow(index.row())

        selected = self._selected_products()
        if not selected:
            return

        menu = QMenu(self)
        act_view = menu.addAction("Ver ficha")
        act_edit = menu.addAction("Editar")
        act_stock = menu.addAction("Ajustar stock")
        menu.addSeparator()
        act_duplicate = menu.addAction("Duplicar")
        act_archive = menu.addAction("Archivar seleccionados")
        act_activate = menu.addAction("Restaurar seleccionados")
        act_delete = menu.addAction("Eliminar")
        menu.addSeparator()
        act_labels = menu.addAction("Etiquetas PDF")
        act_labels.triggered.connect(self.print_labels)
        act_duplicate.setEnabled(len(selected) == 1)
        act_archive.setEnabled(self._is_admin())
        act_activate.setEnabled(self._is_admin())
        act_delete.setEnabled(len(selected) == 1 and self._is_admin())

        chosen = menu.exec(self.table.viewport().mapToGlobal(pos))
        if chosen == act_view:
            self.view_product()
        elif chosen == act_edit:
            self.edit_product()
        elif chosen == act_stock:
            self.adjust_stock()
        elif chosen == act_duplicate:
            self.duplicate_product()
        elif chosen == act_archive:
            self._set_active(False)
        elif chosen == act_activate:
            self._set_active(True)
        elif chosen == act_delete:
            self.delete_product()

    def _bulk_set_margin(self, *_):
        if not self._is_admin():
            QMessageBox.information(self, "Permisos", "Solo administradores pueden fijar margen.")
            return

        selected = [p for p in self._selected_products() if p.is_active is not False]
        if not selected:
            QMessageBox.information(self, "Sin selección", "Selecciona al menos un producto activo.")
            return

        margin, ok = QInputDialog.getDouble(
            self,
            "Fijar margen",
            f"Margen objetivo % sobre el precio para {len(selected)} producto(s):",
            30.0, 0.0, 99.0, 2,
        )
        if not ok:
            return

        def set_margin(product):
            cost = product.purchase_price or 0.0
            if cost <= 0:
                product.price = round(max(0.0, product.price or 0.0), 2)
                return
            product.price = round(max(0.0, cost / (1.0 - margin / 100.0)), 2)

        self._bulk_apply(
            set_margin,
            "Fijar margen",
            f"Fijar margen {margin:.2f}% para {{n}} producto(s)? El precio se recalcula desde el costo.",
            "Margen aplicado en {n} producto(s).",
        )

    def print_labels(self, *_):
        selected = [p for p in self._selected_products() if p.is_active is not False]
        if not selected:
            QMessageBox.information(self, "Etiquetas", "Selecciona al menos un producto activo.")
            return

        # Opciones simples: columnas y modo.
        columns, ok = QInputDialog.getInt(
            self, "Etiquetas", "Columnas por hoja (1-4):", 3, 1, 4, 1
        )
        if not ok:
            return

        box = QMessageBox(self)
        box.setWindowTitle("Etiquetas")
        box.setText(f"Se generarán {len(selected)} etiqueta(s) en {columns} columna(s).")
        btn_pdf = box.addButton("Guardar PDF", QMessageBox.AcceptRole)
        btn_print = box.addButton("Imprimir directo", QMessageBox.ActionRole)
        btn_dialog = box.addButton("Imprimir (diálogo)", QMessageBox.ActionRole)
        box.addButton("Cancelar", QMessageBox.RejectRole)
        box.exec()
        clicked = box.clickedButton()
        if clicked is None or clicked.text() == "Cancelar":
            return

        compact = columns >= 3
        if clicked == btn_pdf:
            default_name = f"etiquetas_{datetime.now():%Y%m%d_%H%M}.pdf"
            path, _ = QFileDialog.getSaveFileName(
                self, "Guardar etiquetas PDF", default_name, "Archivos PDF (*.pdf)"
            )
            if not path:
                return
            if not path.lower().endswith(".pdf"):
                path += ".pdf"

            QApplication.setOverrideCursor(Qt.WaitCursor)
            try:
                render_labels_pdf(selected, path, columns=columns, compact=compact)
            except Exception as exc:
                QApplication.restoreOverrideCursor()
                QMessageBox.critical(self, "Error", f"No se pudo generar el PDF:\n{exc}")
                return
            QApplication.restoreOverrideCursor()
            show_toast(self, f"{len(selected)} etiqueta(s) generadas.")
            return

        force_dialog = clicked == btn_dialog
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            sent = print_labels_direct(
                selected, parent=self, columns=columns, compact=compact, force_dialog=force_dialog
            )
        except Exception as exc:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "Error", f"No se pudo imprimir etiquetas:\n{exc}")
            return
        QApplication.restoreOverrideCursor()
        if sent:
            show_toast(self, f"{len(selected)} etiqueta(s) enviadas a imprimir.")

    # ---------------------------------------------------------- operations
    def view_product(self):
        selected = self._selected_products()
        if len(selected) != 1:
            return
        ProductDetailDialog(selected[0], self, show_financials=self._is_admin()).exec()

    def _set_active(self, active):
        if not self._write_allowed():
            return
        if not self._is_admin():
            return
        selected = [p for p in self._selected_products() if (p.is_active is False) != (not active)]
        if not selected:
            return
        verb = "restaurar" if active else "archivar"
        reply = QMessageBox.question(
            self,
            "Confirmar",
            f"¿Deseas {verb} {len(selected)} producto(s)?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        db = LocalSessionLocal()
        try:
            for item in selected:
                product = db.query(Product).filter(Product.id == item.id).first()
                if product:
                    product.is_active = active
            db.commit()
            self.load_data()
            show_toast(self, f"{len(selected)} producto(s) {'restaurado(s)' if active else 'archivado(s)'}.")
        except Exception as exc:
            db.rollback()
            QMessageBox.critical(self, "Error", f"No se pudo cambiar el estado:\n{exc}")
        finally:
            db.close()

    def adjust_stock(self):
        if not self._write_allowed():
            return
        products = [p for p in self._selected_products() if p.is_active is not False]
        if not products:
            QMessageBox.information(self, "Stock", "Selecciona al menos un producto activo.")
            return

        dialog = StockAdjustDialog(products, self)
        if dialog.exec() != QDialog.Accepted:
            return

        changes = dialog.changes()
        if not changes:
            return

        db = LocalSessionLocal()
        try:
            for change in changes:
                product = db.query(Product).filter(Product.id == change["product"].id).first()
                if not product:
                    continue
                before = product.stock_quantity or 0
                after = change["qty_after"]
                product.stock_quantity = after
                record_stock_movement(
                    db,
                    product,
                    change["delta"],
                    change["movement_type"],
                    reason=change["reason"],
                    user_id=self._user_id(),
                    qty_before=before,
                    qty_after=after,
                )
            db.commit()
            self.load_data()
            show_toast(self, "Movimiento de stock registrado.")
        except Exception as exc:
            db.rollback()
            QMessageBox.critical(self, "Error", f"No se pudo actualizar el stock:\n{exc}")
        finally:
            db.close()

    def _find_duplicate(self, db, data, exclude_id=None):
        from sqlalchemy import or_

        conditions = []
        for field in ("sku", "barcode", "imei"):
            value = data.get(field)
            if value:
                conditions.append(getattr(Product, field) == value)
        if not conditions:
            return None
        query = db.query(Product).filter(
            or_(*conditions),
            Product.store_id == data.get("store_id"),
        )
        if exclude_id:
            query = query.filter(Product.id != exclude_id)
        return query.first()

    def import_csv(self):
        if not self._write_allowed():
            return
        store = self._current_store_filter() or getattr(self.current_user, "store_id", "JCEL")
        dialog = ImportCsvDialog(
            self,
            default_store=store,
            is_admin=self._is_admin(),
            user_id=self._user_id(),
        )
        if dialog.exec() == QDialog.Accepted and dialog.imported:
            self.load_data()
            show_toast(self, "Inventario actualizado desde CSV.")

    def export_csv(self):
        try:
            result = self._fetch_products(
                store_filter=self._current_store_filter(),
                search_text=self.search_input.text().strip(),
                category=self.category_filter.currentData(),
                status=self.status_filter.currentData(),
                order_key=self.order_filter.currentData(),
                offset=0,
                limit=1_000_000,
            )
        except Exception as exc:
            QMessageBox.critical(self, "Error", f"No se pudo preparar la exportación:\n{exc}")
            return

        products = result.get("items", [])
        if not products:
            QMessageBox.information(
                self, "Exportar", "No hay productos que coincidan con los filtros actuales."
            )
            return

        default_name = f"inventario_{datetime.now():%Y%m%d_%H%M}.csv"
        path, _ = QFileDialog.getSaveFileName(
            self, "Exportar inventario", default_name, "Archivos CSV (*.csv)"
        )
        if not path:
            return
        if not path.lower().endswith(".csv"):
            path += ".csv"

        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            count = export_products_csv(path, products, include_cost=self._is_admin())
        except Exception as exc:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "Error", f"No se pudo exportar:\n{exc}")
            return
        QApplication.restoreOverrideCursor()
        show_toast(self, f"{count} producto(s) exportados correctamente.")

    def _bulk_apply(self, mutator, confirm_title, confirm_text, success_text):
        selected = [p for p in self._selected_products() if p.is_active is not False]
        if not selected:
            QMessageBox.information(self, "Sin selección", "Selecciona al menos un producto activo.")
            return 0
        n = len(selected)
        reply = QMessageBox.question(
            self, confirm_title, confirm_text.replace("{n}", str(n)),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return 0

        db = LocalSessionLocal()
        try:
            changed = 0
            for item in selected:
                product = db.query(Product).filter(Product.id == item.id).first()
                if product:
                    mutator(product)
                    changed += 1
            db.commit()
            self.load_data()
            show_toast(self, success_text.replace("{n}", str(changed)))
            return changed
        except Exception as exc:
            db.rollback()
            QMessageBox.critical(self, "Error", f"No se pudo aplicar la acción masiva:\n{exc}")
            return 0
        finally:
            db.close()

    def _bulk_change_category(self, *_):
        selected = [p for p in self._selected_products() if p.is_active is not False]
        if not selected:
            QMessageBox.information(self, "Sin selección", "Selecciona al menos un producto activo.")
            return

        labels = [label for label, _ in CATEGORY_CHOICES]
        keys = {label: key for label, key in CATEGORY_CHOICES}
        choice, ok = QInputDialog.getItem(
            self, "Cambiar categoría", f"Categoría para {len(selected)} producto(s):", labels, 0, False
        )
        if not ok or not choice:
            return
        category = keys.get(choice, "general")

        def set_category(product):
            product.category = category

        self._bulk_apply(
            set_category,
            "Cambiar categoría",
            f"Cambiar la categoría de {{n}} producto(s) a '{choice}'?",
            f"Categoría actualizada en {{n}} producto(s).",
        )

    def _bulk_adjust_price(self, *_):
        selected = [p for p in self._selected_products() if p.is_active is not False]
        if not selected:
            QMessageBox.information(self, "Sin selección", "Selecciona al menos un producto activo.")
            return

        percent, ok = QInputDialog.getDouble(
            self,
            "Ajustar precio",
            f"Porcentaje (+/- %) para {len(selected)} producto(s):",
            0.0, -99.9, 10000.0, 2,
        )
        if not ok or percent == 0:
            return

        def adjust(product):
            product.price = round(max(0.0, (product.price or 0.0) * (1.0 + percent / 100.0)), 2)

        self._bulk_apply(
            adjust,
            "Ajustar precio",
            f"Ajustar el precio de {{n}} producto(s) un {percent:+.2f}%?",
            "Precio ajustado en {n} producto(s).",
        )

    def _bulk_set_min_stock(self, *_):
        selected = [p for p in self._selected_products() if p.is_active is not False]
        if not selected:
            QMessageBox.information(self, "Sin selección", "Selecciona al menos un producto activo.")
            return

        value, ok = QInputDialog.getInt(
            self,
            "Stock mínimo",
            f"Stock mínimo para {len(selected)} producto(s):",
            5, 0, 999999, 1,
        )
        if not ok:
            return

        def set_min(product):
            product.min_stock = value

        self._bulk_apply(
            set_min,
            "Stock mínimo",
            f"Fijar stock mínimo a {value} para {{n}} producto(s)?",
            "Stock mínimo actualizado en {n} producto(s).",
        )

    def add_batch(self):
        if not self._write_allowed():
            return
        dialog = BatchAddDialog(self)
        if dialog.exec() != QDialog.Accepted:
            return

        rows = dialog.rows_data()
        if not rows:
            return

        store_id = self._current_store_filter()
        if not store_id and self.current_user:
            store_id = getattr(self.current_user, "store_id", "JCEL")
        if not store_id:
            store_id = "JCEL"

        db = LocalSessionLocal()
        try:
            created = 0
            for data in rows:
                duplicate = self._find_duplicate(db, {**data, "store_id": store_id})
                if duplicate:
                    continue
                product = Product(
                    id=str(uuid.uuid4()),
                    name=data["name"],
                    sku=data["sku"],
                    barcode=None,
                    imei=None,
                    category=data["category"],
                    price=data["price"],
                    purchase_price=0.0,
                    stock_quantity=data["stock_quantity"],
                    min_stock=5,
                    currency="NIO",
                    store_id=store_id,
                    image_path=None,
                    is_active=True,
                )
                db.add(product)
                db.flush()
                if product.stock_quantity:
                    record_stock_movement(
                        db, product, product.stock_quantity, "entrada",
                        reason="Inventario inicial", user_id=self._user_id(),
                        qty_before=0, qty_after=product.stock_quantity,
                    )
                created += 1
            db.commit()
            self.load_data()
            show_toast(self, f"Se crearon {created} productos.")
        except Exception as exc:
            db.rollback()
            QMessageBox.critical(self, "Error", f"No se pudo guardar el lote:\n{exc}")
        finally:
            db.close()

    def open_device_units(self):
        """Open the per-phone inventory, separate from catalog stock."""
        dialog = DeviceUnitsDialog(self, current_user=self.current_user)
        dialog.exec()
        self.load_data()

    def add_product(self):
        if not self._write_allowed():
            return
        dialog = ProductDialog(self)
        if dialog.exec() != QDialog.Accepted or not dialog.result_data:
            return

        data = dialog.result_data
        db = LocalSessionLocal()
        try:
            effective_store_id = data.get("store_id") or (self.current_user.store_id if self.current_user else "JCEL")
            data["store_id"] = effective_store_id

            duplicate = self._find_duplicate(db, data)
            if duplicate:
                QMessageBox.warning(
                    self,
                    "Producto duplicado",
                    f"Ya existe un producto con el mismo SKU, código o IMEI:\n{duplicate.name}",
                )
                return

            product = Product(
                id=str(uuid.uuid4()),
                name=data["name"],
                sku=data["sku"],
                barcode=data["barcode"],
                imei=data["imei"],
                category=data["category"],
                brand=data["brand"],
                supplier=data["supplier"],
                location=data["location"],
                notes=data["notes"],
                price=data["price"],
                purchase_price=data["purchase_price"],
                stock_quantity=data["stock_quantity"],
                min_stock=data["min_stock"],
                is_active=data["is_active"],
                currency=data["currency"],
                store_id=effective_store_id,
                image_path=data.get("image_path"),
            )
            db.add(product)
            db.flush()
            if product.stock_quantity:
                record_stock_movement(
                    db, product, product.stock_quantity, "entrada",
                    reason="Inventario inicial", user_id=self._user_id(),
                    qty_before=0, qty_after=product.stock_quantity,
                )
            db.commit()
            self.load_data()
            show_toast(self, "Producto guardado correctamente.")
        except Exception as exc:
            db.rollback()
            QMessageBox.critical(self, "Error", f"Error al guardar: {exc}")
        finally:
            db.close()

    def duplicate_product(self):
        if not self._write_allowed():
            return
        selected = self._selected_products()
        if len(selected) != 1:
            return
        source = selected[0]

        db = LocalSessionLocal()
        try:
            copy = Product(
                id=str(uuid.uuid4()),
                name=f"{source.name} (Copia)",
                sku=f"{source.sku}-COPIA" if source.sku else None,
                barcode=None,
                imei=None,
                category=source.category,
                brand=source.brand,
                supplier=source.supplier,
                location=source.location,
                notes=source.notes,
                price=source.price,
                purchase_price=source.purchase_price,
                stock_quantity=0,
                min_stock=source.min_stock if source.min_stock is not None else 5,
                is_active=True,
                currency=source.currency,
                store_id=source.store_id,
                image_path=source.image_path,
            )
            db.add(copy)
            db.commit()
            self.load_data()
            show_toast(self, "Producto duplicado. Ajusta su stock cuando lo recibas.")
        except Exception as exc:
            db.rollback()
            QMessageBox.critical(self, "Error", f"No se pudo duplicar:\n{exc}")
        finally:
            db.close()

    def edit_product(self):
        if not self._write_allowed():
            return
        selected = self._selected_products()
        if len(selected) != 1:
            return
        source = selected[0]

        dialog = ProductDialog(self, source)
        if dialog.exec() != QDialog.Accepted or not dialog.result_data:
            return

        data = dialog.result_data
        db = LocalSessionLocal()
        try:
            duplicate = self._find_duplicate(db, data, exclude_id=source.id)
            if duplicate:
                QMessageBox.warning(
                    self,
                    "Producto duplicado",
                    f"Ya existe otro producto con el mismo SKU, código o IMEI:\n{duplicate.name}",
                )
                return

            product = db.query(Product).filter(Product.id == source.id).first()
            if not product:
                return

            old_stock = product.stock_quantity or 0
            product.name = data["name"]
            product.sku = data["sku"]
            product.barcode = data["barcode"]
            product.imei = data["imei"]
            product.category = data["category"]
            product.brand = data["brand"]
            product.supplier = data["supplier"]
            product.location = data["location"]
            product.notes = data["notes"]
            product.price = data["price"]
            product.purchase_price = data["purchase_price"]
            product.stock_quantity = data["stock_quantity"]
            product.min_stock = data["min_stock"]
            product.is_active = data["is_active"]
            product.currency = data["currency"]
            product.image_path = data.get("image_path")
            product.store_id = data.get("store_id", product.store_id)

            new_stock = data["stock_quantity"]
            if new_stock != old_stock:
                record_stock_movement(
                    db, product, new_stock - old_stock, "ajuste",
                    reason="Edición directa de producto", user_id=self._user_id(),
                    qty_before=old_stock, qty_after=new_stock,
                )

            db.commit()
            self.load_data()
            show_toast(self, "Producto actualizado correctamente.")
        except Exception as exc:
            db.rollback()
            QMessageBox.critical(self, "Error", f"Error al editar: {exc}")
        finally:
            db.close()

    def delete_product(self):
        if not self._write_allowed():
            return
        selected = self._selected_products()
        if len(selected) != 1 or not self._is_admin():
            return
        product_view = selected[0]

        reply = QMessageBox.question(
            self,
            "Eliminar producto",
            f"¿Eliminar definitivamente '{product_view.name}'?\n\n"
            "Si solo deseas ocultarlo del inventario, usa Archivar.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        db = LocalSessionLocal()
        try:
            used = db.query(OrderItem).filter(OrderItem.product_id == product_view.id).first()
            if used:
                QMessageBox.warning(
                    self,
                    "No se puede eliminar",
                    "Este producto ya forma parte de una o más órdenes. "
                    "Para conservar el historial, archívalo o edítalo en lugar de eliminarlo.",
                )
                return

            has_devices = db.query(DeviceUnit).filter(DeviceUnit.product_id == product_view.id).first()
            if has_devices:
                QMessageBox.warning(
                    self,
                    "No se puede eliminar",
                    "Este producto tiene fichas de teléfonos asociadas. "
                    "Archívalo para conservar la trazabilidad de los equipos.",
                )
                return

            has_movements = db.query(StockMovement).filter(StockMovement.product_id == product_view.id).first()
            if has_movements:
                QMessageBox.warning(
                    self,
                    "No se puede eliminar",
                    "Este producto tiene movimientos de stock auditados. "
                    "Archívalo para conservar el historial.",
                )
                return

            product = db.query(Product).filter(Product.id == product_view.id).first()
            if product:
                from app.models.deleted_record import DeletedRecord
                db.add(DeletedRecord(entity="product", entity_id=product.id))
                db.delete(product)
                db.commit()
                self.load_data()
                show_toast(self, "Producto eliminado.")
        except Exception as exc:
            db.rollback()
            QMessageBox.critical(self, "Error", f"No se puede eliminar.\nDetalles: {exc}")
        finally:
            db.close()
