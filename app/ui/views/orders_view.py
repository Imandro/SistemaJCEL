from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QTableWidget,
    QTableWidgetItem, QHeaderView, QMessageBox, QDialog, QFormLayout,
    QLineEdit, QComboBox, QLabel, QFrame, QScrollArea, QCheckBox,
    QSizePolicy, QStyleFactory
)
from PySide6.QtCore import Qt, QTimer
from app.core.database import LocalSessionLocal
from app.models.order import Order, OrderItem
from app.models.product import Product
from app.models.device_unit import DeviceUnit
from app.services.inventory import record_stock_movement
from app.utils.currency import currency_manager
from app.ui.invoice_dialog import InvoiceDialog
from app.ui.pos_dialog_qss import POS_DIALOG_MODERN_STYLESHEET
from app.ui.no_wheel_spinbox import NoWheelDoubleSpinBox, NoWheelSpinBox
from app.ui.loading import LoadingOverlay, BackgroundLoader
from app.ui.toast import show_toast
from app.ui.skeleton import SkeletonViewMixin
from app.services.device_qr import extract_device_token
from app.services.offline_policy import assert_operational
import uuid
from datetime import datetime

POS_EQUIPMENT_CATEGORIES = ("cellphone", "accessory", "spare_part")


class NewOrderDialog(QDialog):
    """
    Shared dialog for creating orders / sales / repairs.
    """

    def __init__(self, parent=None, category_filter=None, is_repair=False, store_id=None):
        super().__init__(parent)
        self.is_repair = is_repair
        self.store_id = store_id or "JCEL"
        self._allow_close = False
        self.setWindowTitle("Nueva Orden de Taller" if is_repair else "Nueva Venta de Equipo")
        self.resize(560, 620) if is_repair else self.resize(520, 640)

        self.setStyleSheet(POS_DIALOG_MODERN_STYLESHEET)

        self.result_data = None
        self._category_filter = category_filter
        self.cart_items = []
        self._selected_device_unit = None

        self.db = LocalSessionLocal()

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setObjectName("SaleScrollArea")
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll_content = QWidget()
        scroll_content.setObjectName("SaleScrollContents")
        scroll_content.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.MinimumExpanding)
        scroll_layout = QVBoxLayout(scroll_content)
        scroll_layout.setContentsMargins(20, 20, 20, 12)

        form_container = QWidget()
        layout = QFormLayout(form_container)
        layout.setSpacing(10)
        layout.setHorizontalSpacing(12)
        layout.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

        self.barcode_search = QLineEdit()
        self.barcode_search.setObjectName("SaleScanField")
        self.barcode_search.setPlaceholderText("Escanee código y pulse Enter (agrega al carrito)")

        self.customer_input = QLineEdit()
        self.customer_input.setPlaceholderText("Nombre del cliente")

        self.seller_input = QLineEdit()
        self.seller_input.setPlaceholderText("Vendedor / asesor (opcional)")

        self.status_input = QComboBox()
        self.status_input.addItem("Pendiente", "pending")
        self.status_input.addItem("En Reparación", "repair_in_progress")
        self.status_input.addItem("Listo para Entrega", "ready_to_deliver")
        self.status_input.addItem("Entregado", "completed")
        self.status_input.addItem("Cancelado", "cancelled")

        self.payment_method_input = QComboBox()
        self.payment_method_input.addItems(["Efectivo", "Tarjeta", "Transferencia"])

        self.currency_input = QComboBox()
        self.currency_input.addItems(["NIO", "USD"])
        self.currency_input.setCurrentText(currency_manager.currency)

        if self.is_repair:
            self.device_model_input = QLineEdit()
            self.device_model_input.setPlaceholderText("Ej. iPhone 13 azul...")
            self.product_input = None
        else:
            self.product_input = QComboBox()
            self.device_model_input = None
            self.product_input.setMinimumWidth(220)
            self.product_input.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            self.product_input.setMinimumContentsLength(26)

        if not self.is_repair:
            # Filter products by category AND store_id
            query = self.db.query(Product).filter(Product.store_id == self.store_id)
            if category_filter:
                if isinstance(category_filter, list):
                    query = query.filter(Product.category.in_(category_filter))
                else:
                    query = query.filter(Product.category == category_filter)
            self.products = query.all()

            if not self.products:
                if not category_filter:
                    default_prod = Product(
                        id=str(uuid.uuid4()),
                        name="Servicio Tecnico / Mano de Obra",
                        sku="SERV001",
                        price=0.0,
                        stock_quantity=9999,
                    )
                    self.db.add(default_prod)
                    self.db.commit()
                    self.products = [default_prod]
                else:
                    self.products = []

            for p in self.products:
                self.product_input.addItem(p.name, p.id)

        self.quantity_input = NoWheelSpinBox()
        self.quantity_input.setMinimum(1)
        self.quantity_input.setMaximumWidth(120)

        self.color_input = QLineEdit()
        self.color_input.setPlaceholderText("Ej. Azul (Opcional)")
        self.storage_input = QComboBox()
        self.storage_input.addItems(["N/A", "64GB", "128GB", "256GB", "512GB", "1TB", "2TB"])
        # Physical units may use uncommon capacities (32GB, 1.5TB, etc.).
        # Keep the quick choices while allowing the scanned device's value.
        self.storage_input.setEditable(True)
        self.battery_input = QLineEdit()
        self.battery_input.setPlaceholderText("Ej. 100% (Opcional)")
        self.condition_input = QComboBox()
        self.condition_input.addItems(["N/A", "Nuevo", "Excelente", "Bueno", "Regular", "Detalles"])

        self.price_input = NoWheelDoubleSpinBox()
        self.price_input.setMaximum(999999.0)
        self.price_input.setPrefix(currency_manager.get_symbol() + " ")
        self.price_input.setMaximumWidth(180)

        from PySide6.QtWidgets import QTextEdit, QDateEdit
        from PySide6.QtCore import QDate
        self.fault_input = QTextEdit()
        self.fault_input.setPlaceholderText("Describa la falla...")
        self.fault_input.setMaximumHeight(80)

        self.delivery_date = QDateEdit()
        self.delivery_date.setCalendarPopup(True)
        self.delivery_date.setDate(QDate.currentDate().addDays(1))

        self.advance_payment = NoWheelDoubleSpinBox()
        self.advance_payment.setMaximum(999999.0)
        self.advance_payment.setPrefix(currency_manager.get_symbol() + " ")

        self.imei_input = QLineEdit()
        self.imei_input.setPlaceholderText("IMEI / Serie")
        self.passcode_input = QLineEdit()
        self.passcode_input.setPlaceholderText("Contraseña")
        self.accessories_input = QLineEdit()
        self.accessories_input.setPlaceholderText("Ej. Cargador, Cable USB")
        self.accessory_price_input = NoWheelDoubleSpinBox()
        self.accessory_price_input.setMaximum(999999.0)
        self.accessory_price_input.setPrefix(currency_manager.get_symbol() + " ")
        self.accessory_price_input.setMaximumWidth(180)
        self.accessory_free_check = QCheckBox("Gratis")
        self.accessory_free_check.toggled.connect(self._on_toggle_free_accessory)
        self.btn_add_accessory = QPushButton("Agregar accesorio")
        self.btn_add_accessory.setObjectName("SaleBtnSuccess")
        self.btn_add_accessory.clicked.connect(self._add_manual_accessory)

        self.warranty_input = QLineEdit()
        self.warranty_input.setPlaceholderText("Ej. 3 meses (Opcional)")

        if not self.is_repair:
            layout.addRow(self.barcode_search)

            cart_label = QLabel("Carrito")
            cart_label.setObjectName("SaleSectionTitle")
            self.cart_table = QTableWidget(0, 4)
            self.cart_table.setObjectName("SaleCartTable")
            self.cart_table.setHorizontalHeaderLabels(["Producto", "Cant.", "P. unit.", "Subtotal"])
            self.cart_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
            self.cart_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
            self.cart_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
            self.cart_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
            self.cart_table.setMinimumHeight(96)
            self.cart_table.setMaximumHeight(140)
            self.cart_total_lbl = QLabel("Total: " + currency_manager.format(0))
            self.cart_total_lbl.setObjectName("SaleTotalLabel")
            self.cart_total_lbl.setAlignment(Qt.AlignRight)
            self.cart_feedback_lbl = QLabel("")
            self.cart_feedback_lbl.setObjectName("SaleFeedbackLabel")
            self._feedback_timer = QTimer(self)
            self._feedback_timer.setSingleShot(True)
            self._feedback_timer.timeout.connect(lambda: self.cart_feedback_lbl.setText(""))

            cart_btns = QHBoxLayout()
            self.btn_add_to_cart = QPushButton("Agregar al carrito")
            self.btn_add_to_cart.setObjectName("SaleBtnSuccess")
            self.btn_add_to_cart.clicked.connect(self._add_current_to_cart)
            self.btn_remove_cart = QPushButton("Quitar línea")
            self.btn_remove_cart.setObjectName("SaleBtnDangerOutline")
            self.btn_remove_cart.clicked.connect(self._remove_from_cart)
            cart_btns.addWidget(self.btn_add_to_cart)
            cart_btns.addWidget(self.btn_remove_cart)
            cart_btns.addStretch()

            cart_block = QWidget()
            cv = QVBoxLayout(cart_block)
            cv.setContentsMargins(0, 0, 0, 0)
            cv.setSpacing(8)
            cv.addWidget(cart_label)
            cv.addWidget(self.cart_table)
            cv.addLayout(cart_btns)
            cv.addWidget(self.cart_total_lbl)
            cv.addWidget(self.cart_feedback_lbl)
            layout.addRow(cart_block)

            layout.addRow("Producto:", self.product_input)
            self._product_meta_lbl = QLabel("Seleccione un producto o escanee código.")
            self._product_meta_lbl.setObjectName("SaleMetaHint")
            self._product_meta_lbl.setWordWrap(True)
            layout.addRow(self._product_meta_lbl)

            qty_price_row = QWidget()
            qpr = QHBoxLayout(qty_price_row)
            qpr.setContentsMargins(0, 0, 0, 0)
            qpr.setSpacing(10)
            lbl_c = QLabel("Cantidad")
            lbl_c.setStyleSheet("font-weight: bold; color: #475569;")
            lbl_pu = QLabel("Precio unit.")
            lbl_pu.setStyleSheet("font-weight: bold; color: #475569;")
            qpr.addWidget(lbl_c)
            qpr.addWidget(self.quantity_input)
            qpr.addSpacing(8)
            qpr.addWidget(lbl_pu)
            qpr.addWidget(self.price_input, 1)
            layout.addRow(qty_price_row)

            self.btn_toggle_phone_details = QPushButton("Mostrar detalles del equipo (IMEI, color…) — opcional")
            self.btn_toggle_phone_details.setCheckable(True)
            self.btn_toggle_phone_details.setChecked(False)
            self.btn_toggle_phone_details.setObjectName("SaleBtnLink")
            self.btn_toggle_phone_details.clicked.connect(self._on_toggle_phone_details)
            layout.addRow(self.btn_toggle_phone_details)

            self.phone_details_widget = QWidget()
            pdw_layout = QFormLayout(self.phone_details_widget)
            pdw_layout.setContentsMargins(8, 8, 8, 8)
            pdw_layout.setSpacing(8)
            pdw_layout.addRow("IMEI / Serie:", self.imei_input)
            pdw_layout.addRow("Color:", self.color_input)
            pdw_layout.addRow("Almacén:", self.storage_input)
            pdw_layout.addRow("Batería:", self.battery_input)
            pdw_layout.addRow("Condición:", self.condition_input)
            layout.addRow(self.phone_details_widget)
            self.phone_details_widget.hide()

            layout.addRow("Cliente:", self.customer_input)
            layout.addRow("Vendedor / asesor:", self.seller_input)
            layout.addRow("Forma de pago:", self.payment_method_input)
            acc_row = QWidget()
            acc_row_layout = QHBoxLayout(acc_row)
            acc_row_layout.setContentsMargins(0, 0, 0, 0)
            acc_row_layout.setSpacing(8)
            acc_row_layout.addWidget(self.accessories_input, 1)
            acc_row_layout.addWidget(self.accessory_price_input)
            acc_row_layout.addWidget(self.accessory_free_check)
            acc_row_layout.addWidget(self.btn_add_accessory)
            layout.addRow("Accesorio opcional:", acc_row)
            layout.addRow("Garantía:", self.warranty_input)
            layout.addRow("Moneda:", self.currency_input)
        else:
            layout.addRow("Cliente:", self.customer_input)
            layout.addRow("Vendedor / asesor:", self.seller_input)
            layout.addRow("Estado:", self.status_input)
            layout.addRow("Dispositivo:", self.device_model_input)
            layout.addRow("Falla:", self.fault_input)
            layout.addRow("Color:", self.color_input)
            layout.addRow("Contraseña:", self.passcode_input)
            layout.addRow("Accesorios:", self.accessories_input)
            layout.addRow("IMEI / Serie:", self.imei_input)
            layout.addRow("Costo Reparación:", self.price_input)
            layout.addRow("Abono:", self.advance_payment)
            layout.addRow("Entrega:", self.delivery_date)
            layout.addRow("Moneda:", self.currency_input)

        scroll_layout.addWidget(form_container)
        scroll.setWidget(scroll_content)
        root_layout.addWidget(scroll)

        btn_layout = QHBoxLayout()
        btn_layout.setContentsMargins(20, 8, 20, 16)
        self.save_btn = QPushButton("Crear Orden" if is_repair else "Finalizar venta")
        self.save_btn.setObjectName("SaleBtnPrimary")
        cancel_btn = QPushButton("Cancelar")
        cancel_btn.setObjectName("SaleBtnSecondary")
        self.save_btn.clicked.connect(self.validate_and_accept)
        cancel_btn.clicked.connect(self._on_cancel_clicked)
        btn_layout.addStretch()
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(self.save_btn)
        root_layout.addLayout(btn_layout)

        self._apply_styles()

        # Connect currency change to update prefix and re-convert prices
        self.currency_input.currentTextChanged.connect(self._on_currency_changed)

        if not self.is_repair:
            self.product_input.currentIndexChanged.connect(self._update_price)
            if self.products:
                self._update_price()
            self.barcode_search.returnPressed.connect(self._on_barcode_scanned)
            self.customer_input.textChanged.connect(self._update_finalize_enabled)
            self.save_btn.setEnabled(False)
            if category_filter and not self.products:
                QMessageBox.warning(
                    self,
                    "Sin productos",
                    "No hay artículos en inventario para estas categorías. Agregue productos en Inventario.",
                )
            self._update_finalize_enabled()

    def _apply_styles(self):
        """Refuerzo de color/plano; no pisa QSS por objectName (carrito, escáner, botones)."""
        input_style = "color: #0f172a; background-color: #ffffff;"
        widgets = [
            self.customer_input, self.seller_input, self.status_input, self.payment_method_input,
            self.quantity_input, self.price_input,
            self.color_input, self.storage_input, self.battery_input, self.condition_input,
            self.fault_input, self.delivery_date, self.advance_payment,
            self.imei_input, self.passcode_input, self.accessories_input,
            self.warranty_input,
        ]
        if not self.is_repair:
            widgets.append(self.product_input)
        else:
            widgets.append(self.device_model_input)
            widgets.append(self.barcode_search)
        for w in widgets:
            if w:
                extra = w.styleSheet()
                w.setStyleSheet((extra + " " if extra else "") + input_style)

    def _allowed_product_ids(self):
        return {p.id for p in getattr(self, "products", [])}

    def _on_toggle_phone_details(self, checked):
        self.phone_details_widget.setVisible(checked)

    def _update_finalize_enabled(self):
        if self.is_repair:
            return
        ok = bool(self.cart_items) and bool(self.customer_input.text().strip())
        self.save_btn.setEnabled(ok)

    def _on_cancel_clicked(self):
        self.reject()

    def reject(self):
        if not self.is_repair and self.cart_items:
            r = QMessageBox.question(
                self,
                "Descartar venta",
                "Hay productos en el carrito. ¿Cerrar sin guardar?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if r != QMessageBox.Yes:
                return
        super().reject()

    def _get_order_currency(self):
        """Return the currency selected for this specific order."""
        return self.currency_input.currentText()

    def _on_currency_changed(self, new_currency):
        """When the user changes the order currency, update prefix and re-convert prices."""
        symbol = currency_manager.symbol_for(new_currency)
        self.price_input.setPrefix(symbol + " ")
        if hasattr(self, 'advance_payment'):
            self.advance_payment.setPrefix(symbol + " ")
        if hasattr(self, 'accessory_price_input'):
            self.accessory_price_input.setPrefix(symbol + " ")
        # Re-convert the current product price to the new currency
        if not self.is_repair and hasattr(self, 'product_input') and self.product_input:
            self._update_price()
        # Re-format cart totals
        if not self.is_repair:
            self._refresh_cart_table()

    def _refresh_product_meta(self, prod):
        if not prod:
            self._product_meta_lbl.setText("Seleccione un producto o escanee código.")
            return
        order_cur = self._get_order_currency()
        price_in_order_cur = currency_manager.convert_between(prod.price, prod.currency or "NIO", order_cur)
        self._product_meta_lbl.setText(
            f"Precio lista: {currency_manager.format_in(price_in_order_cur, order_cur)}  |  Stock: {prod.stock_quantity}"
        )

    def _line_dict(self, prod, qty, unit_price, device_unit=None):
        return {
            "product_id": prod.id,
            "product_name": prod.name,
            "quantity": qty,
            "unit_price": unit_price,
            "color": self.color_input.text().strip() or None,
            "storage": self.storage_input.currentText() if self.storage_input.currentText() != "N/A" else None,
            "battery_health": self.battery_input.text().strip() or "N/A",
            "condition": self.condition_input.currentText() if self.condition_input.currentText() != "N/A" else None,
            "warranty_period": self.warranty_input.text().strip() or None,
            "imei_serial": self.imei_input.text().strip() if self.imei_input.text() else None,
            "device_unit_id": device_unit.id if device_unit else None,
        }

    def _on_toggle_free_accessory(self, checked):
        if checked:
            self.accessory_price_input.setValue(0.0)
        self.accessory_price_input.setEnabled(not checked)

    def _get_manual_accessory_product(self):
        prod = self.db.query(Product).filter(
            Product.sku == "ACC_MANUAL",
            Product.store_id == self.store_id,
        ).first()
        if not prod:
            prod = Product(
                id=str(uuid.uuid4()),
                name="Accesorio",
                sku="ACC_MANUAL",
                price=0.0,
                stock_quantity=99999,
                category="accessory",
                store_id=self.store_id,
            )
            self.db.add(prod)
            self.db.commit()
        return prod

    def _add_manual_accessory(self):
        if self.is_repair:
            return
        name = self.accessories_input.text().strip()
        if not name:
            QMessageBox.warning(self, "Accesorio", "Ingrese el nombre del accesorio (ej. Cargador, USB).")
            return
        unit_price = 0.0 if self.accessory_free_check.isChecked() else self.accessory_price_input.value()
        if unit_price < 0:
            QMessageBox.warning(self, "Accesorio", "El precio no puede ser negativo.")
            return
        prod = self._get_manual_accessory_product()
        self.cart_items.append({
            "product_id": prod.id,
            "product_name": name,
            "product_name_custom": name,
            "quantity": 1,
            "unit_price": unit_price,
            "color": None,
            "storage": None,
            "battery_health": None,
            "condition": None,
            "warranty_period": None,
            "imei_serial": None,
            "device_unit_id": None,
            "accessories": None,
        })
        self._after_cart_change(f"Accesorio agregado: {name}")
        self.accessories_input.clear()
        self.accessory_price_input.setValue(0.0)
        self.accessory_free_check.setChecked(False)
        self.cart_table.selectRow(len(self.cart_items) - 1)

    def _merge_or_append_line(self, prod, qty, unit_price):
        device_unit = self._selected_device_unit
        if device_unit and qty != 1:
            QMessageBox.warning(self, "Unidad individual", "Un teléfono con IMEI se agrega de uno en uno.")
            return False
        in_cart = sum(item["quantity"] for item in self.cart_items if item["product_id"] == prod.id)
        if not device_unit and in_cart + qty > prod.stock_quantity:
            QMessageBox.warning(
                self,
                "Sin stock",
                f"Stock insuficiente para {prod.name}.\nDisponible: {prod.stock_quantity}  (en carrito: {in_cart})",
            )
            return False
        for item in self.cart_items:
            if item["product_id"] == prod.id and not item.get("device_unit_id") and not device_unit:
                item["quantity"] += qty
                self._after_cart_change(f"Actualizado: {prod.name} (cant. {item['quantity']})")
                return True
        self.cart_items.append(self._line_dict(prod, qty, unit_price, device_unit=device_unit))
        self._selected_device_unit = None
        self._after_cart_change(f"Agregado: {prod.name}")
        return True

    def _after_cart_change(self, message):
        self._refresh_cart_table()
        self._update_finalize_enabled()
        if message:
            self.cart_feedback_lbl.setText(message)
            self._feedback_timer.start(2200)

    def _on_barcode_scanned(self):
        code = self.barcode_search.text().strip()
        if not code:
            return
        from sqlalchemy import or_
        token = extract_device_token(code)
        device = None
        if token:
            device = self.db.query(DeviceUnit).filter(DeviceUnit.qr_token == token).first()
        if not device:
            device = self.db.query(DeviceUnit).filter(
                or_(DeviceUnit.imei1 == code, DeviceUnit.imei2 == code, DeviceUnit.serial_number == code)
            ).first()
        if device:
            if device.status != "available":
                QMessageBox.warning(self, "Equipo no disponible", f"Este teléfono está en estado: {device.status}.")
                return
            prod = self.db.query(Product).filter(Product.id == device.product_id).first()
            if not prod or prod.id not in self._allowed_product_ids():
                QMessageBox.warning(self, "No disponible", "Este equipo no está en el catálogo de esta venta.")
                return
            self._selected_device_unit = device
            idx = self.product_input.findData(prod.id)
            if idx >= 0:
                self.product_input.blockSignals(True)
                self.product_input.setCurrentIndex(idx)
                self.product_input.blockSignals(False)
            base_price = device.sale_price if device.sale_price is not None else prod.price
            unit_price = currency_manager.convert_between(base_price, prod.currency or "NIO", self._get_order_currency())
            self.price_input.setValue(unit_price)
            self.quantity_input.setValue(1)
            self.imei_input.setText(device.imei1 or device.serial_number or "")
            self.color_input.setText(device.color or "")
            self.storage_input.setCurrentText(device.storage or "N/A")
            self.battery_input.setText("" if device.battery_health is None else f"{device.battery_health}%")
            self.condition_input.setCurrentText(device.condition_grade or "N/A")
            self._refresh_product_meta(prod)
            if self._merge_or_append_line(prod, 1, unit_price):
                self.barcode_search.clear()
                self.cart_table.selectRow(len(self.cart_items) - 1)
            return
        prod = self.db.query(Product).filter(
            or_(Product.barcode == code, Product.sku == code, Product.imei == code)
        ).first()
        if not prod:
            QMessageBox.warning(self, "No encontrado", f"No existe producto con código «{code}».")
            return
        if prod.id not in self._allowed_product_ids():
            QMessageBox.warning(
                self,
                "No disponible",
                "Este producto no está en el catálogo de esta venta (filtro de categoría).",
            )
            return
        if prod.stock_quantity <= 0:
            QMessageBox.warning(self, "Sin stock", f"«{prod.name}» no tiene stock.")
            return
        order_cur = self._get_order_currency()
        unit_price = currency_manager.convert_between(prod.price, prod.currency or "NIO", order_cur)
        idx = self.product_input.findData(prod.id)
        if idx >= 0:
            self.product_input.blockSignals(True)
            self.product_input.setCurrentIndex(idx)
            self.product_input.blockSignals(False)
        self.price_input.setValue(unit_price)
        self.quantity_input.setValue(1)
        self._selected_device_unit = None
        self.imei_input.clear()
        self.color_input.clear()
        self.storage_input.setCurrentText("N/A")
        self.battery_input.clear()
        self.condition_input.setCurrentText("N/A")
        self._refresh_product_meta(prod)
        if self._merge_or_append_line(prod, 1, unit_price):
            self.barcode_search.clear()
            self.cart_table.selectRow(len(self.cart_items) - 1)

    def _update_price(self):
        self._selected_device_unit = None
        pid = self.product_input.currentData()
        prod = self.db.query(Product).filter(Product.id == pid).first()
        if prod:
            order_cur = self._get_order_currency()
            self.price_input.setValue(currency_manager.convert_between(prod.price, prod.currency or "NIO", order_cur))
            self._refresh_product_meta(prod)
            is_phone = prod.category == "cellphone"
            self.btn_toggle_phone_details.setVisible(is_phone)
            if not is_phone:
                self.btn_toggle_phone_details.setChecked(False)
                self.phone_details_widget.hide()

    def _add_current_to_cart(self):
        pid = self.product_input.currentData()
        prod = self.db.query(Product).filter(Product.id == pid).first()
        if not prod:
            QMessageBox.warning(self, "Producto", "Seleccione un producto en la lista.")
            return
        qty = self.quantity_input.value()
        unit_price = self.price_input.value()
        if self._merge_or_append_line(prod, qty, unit_price):
            self.cart_table.selectRow(len(self.cart_items) - 1)

    def _remove_from_cart(self):
        row = self.cart_table.currentRow()
        if row >= 0:
            self.cart_items.pop(row)
            self._refresh_cart_table()
            self._update_finalize_enabled()

    def _refresh_cart_table(self):
        self.cart_table.setRowCount(len(self.cart_items))
        order_cur = self._get_order_currency()
        total = 0.0
        for i, item in enumerate(self.cart_items):
            self.cart_table.setItem(i, 0, QTableWidgetItem(item["product_name"]))
            self.cart_table.setItem(i, 1, QTableWidgetItem(str(item["quantity"])))
            self.cart_table.setItem(i, 2, QTableWidgetItem(currency_manager.format_in(item["unit_price"], order_cur)))
            line_total = item["quantity"] * item["unit_price"]
            self.cart_table.setItem(i, 3, QTableWidgetItem(currency_manager.format_in(line_total, order_cur)))
            total += line_total
        self.cart_total_lbl.setText("Total: " + currency_manager.format_in(total, order_cur))
        self._update_finalize_enabled()

    def _collect_data(self):
        if self.is_repair:
            prod = self.db.query(Product).filter(Product.sku == "SERV_REPAIR").first()
            if not prod:
                prod = Product(
                    id=str(uuid.uuid4()),
                    name="Servicio Técnico",
                    sku="SERV_REPAIR",
                    price=0.0,
                    stock_quantity=99999,
                )
                self.db.add(prod)
                self.db.commit()
            items = [{
                "product_id": prod.id,
                "product_name_custom": self.device_model_input.text().strip(),
                "quantity": self.quantity_input.value(),
                "unit_price": self.price_input.value(),
                "color": self.color_input.text().strip() or None,
                "storage": self.storage_input.currentText(),
                "battery_health": self.battery_input.text().strip() or "N/A",
                "condition": self.condition_input.currentText(),
                "warranty_period": self.warranty_input.text().strip() or None,
                "fault": self.fault_input.toPlainText().strip(),
                "imei_serial": self.imei_input.text().strip(),
                "device_unit_id": None,
                "passcode": self.passcode_input.text().strip(),
                "accessories": self.accessories_input.text().strip(),
            }]
            total_amount = self.price_input.value() * self.quantity_input.value()
        else:
            if not self.cart_items:
                return None
            items = self.cart_items
            total_amount = sum(i["quantity"] * i["unit_price"] for i in items)

        sn = self.seller_input.text().strip()
        return {
            "customer_name": self.customer_input.text().strip(),
            "seller_name": sn or None,
            "status": self.status_input.currentData() if self.is_repair else "completed",
            "payment_method": self.payment_method_input.currentText(),
            "currency": self.currency_input.currentText(),
            "items": items,
            "total_amount": total_amount,
            "is_repair": self.is_repair,
            "expected_delivery": self.delivery_date.dateTime().toPython() if self.is_repair else None,
            "advance_payment": self.advance_payment.value() if self.is_repair else 0.0,
        }

    def validate_and_accept(self):
        data = self._collect_data()
        if not data:
            QMessageBox.warning(self, "Carrito vacío", "Agregue al menos un producto al carrito.")
            return
        if not data["customer_name"]:
            QMessageBox.warning(self, "Cliente", "Ingrese el nombre del cliente para finalizar la venta.")
            return
        self.result_data = data
        self._allow_close = True
        self.db.close()
        super().accept()

    def closeEvent(self, event):
        if (
            not self.is_repair
            and self.cart_items
            and not self._allow_close
        ):
            r = QMessageBox.question(
                self,
                "Descartar venta",
                "Hay productos en el carrito. ¿Cerrar sin guardar?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if r != QMessageBox.Yes:
                event.ignore()
                return
        try:
            self.db.close()
        except Exception:
            pass
        super().closeEvent(event)

def _create_order(data, force_status=None, store_id=None):
    assert_operational()
    db = LocalSessionLocal()
    try:
        from app.core.config import settings
        oid = str(uuid.uuid4())
        # Use provided store_id, fallback to settings.STORE_ID only if not provided
        effective_store_id = store_id or settings.STORE_ID
        is_repair = bool(data.get("is_repair", False))
        products_by_id: dict[str, Product] = {}
        primary_line_id: str | None = None
        if not is_repair:
            item_product_ids = [i.get("product_id") for i in data.get("items", []) if i.get("product_id")]
            item_product_ids = [pid for pid in item_product_ids if pid]
            if item_product_ids:
                prods = db.query(Product).filter(Product.id.in_(item_product_ids)).all()
                products_by_id = {p.id: p for p in prods}

                # Prefer attaching accessories to the first cellphone line, else attach to first item.
                has_cellphone = any(getattr(p, "category", None) == "cellphone" for p in products_by_id.values())
                if has_cellphone:
                    for i in data.get("items", []):
                        pid = i.get("product_id")
                        p = products_by_id.get(pid) if pid else None
                        if p and getattr(p, "category", None) == "cellphone":
                            primary_line_id = p.id
                            break
                else:
                    for i in data.get("items", []):
                        pid = i.get("product_id")
                        if pid and pid in products_by_id:
                            primary_line_id = pid
                            break
        
        order = Order(
            id=oid, user_id=data.get("user_id"), customer_name=data["customer_name"],
            status=force_status or data["status"], payment_method=data.get("payment_method"),
            total_amount=data["total_amount"], advance_payment=data.get("advance_payment", 0.0),
            expected_delivery=data.get("expected_delivery"), is_repair=data.get("is_repair", False),
            store_id=effective_store_id, currency=data.get("currency", "NIO"),
            seller_name=data.get("seller_name"),
        )
        db.add(order)

        for item_data in data["items"]:
            prod = products_by_id.get(item_data["product_id"]) if not is_repair else None
            if prod is None:
                prod = db.query(Product).filter(Product.id == item_data["product_id"]).first()
            if not prod: continue

            device_unit = None
            device_unit_id = item_data.get("device_unit_id")
            if device_unit_id:
                device_unit = db.query(DeviceUnit).filter(DeviceUnit.id == device_unit_id).first()
                if not device_unit or device_unit.product_id != prod.id:
                    raise ValueError(f"La unidad física de {prod.name} ya no existe")
                if device_unit.status != "available":
                    raise ValueError(f"El equipo {device_unit.imei1 or device_unit.serial_number} ya no está disponible")
                if item_data.get("quantity", 1) != 1:
                    raise ValueError("Cada equipo con IMEI se vende como una unidad individual")
            
            accessories_value = item_data.get("accessories")
            # In sales mode, attach "accessories" text only to the main line.
            if not is_repair and primary_line_id and prod.id != primary_line_id:
                accessories_value = None
            
            # Stock update (skip for virtual services if stock_quantity is huge)
            if not device_unit and prod.stock_quantity < item_data["quantity"] and prod.stock_quantity < 9000:
                 raise ValueError(f"Stock insuficiente para {prod.name}")
            
            if prod.stock_quantity < 9000: # Don't drain virtual service stock
                qty_before = prod.stock_quantity or 0
                prod.stock_quantity = max(0, qty_before - item_data["quantity"])
                record_stock_movement(
                    db,
                    prod,
                    prod.stock_quantity - qty_before,
                    "salida",
                    reason="Reparación" if is_repair else "Venta",
                    user_id=data.get("user_id"),
                    reference=oid,
                    qty_before=qty_before,
                    qty_after=prod.stock_quantity,
                )
            
            item = OrderItem(
                id=str(uuid.uuid4()), order_id=oid, product_id=prod.id, 
                device_unit_id=device_unit_id,
                quantity=item_data["quantity"], unit_price=item_data["unit_price"], 
                color=item_data.get("color"),
                storage=item_data.get("storage") if item_data.get("storage") != "N/A" else None,
                battery_health=item_data.get("battery_health") if item_data.get("battery_health") != "N/A" else None,
                condition=item_data.get("condition") if item_data.get("condition") != "N/A" else None,
                fault=item_data.get("fault"), imei_serial=item_data.get("imei_serial"),
                passcode=item_data.get("passcode"), accessories=accessories_value,
                custom_name=item_data.get("product_name_custom"), 
                warranty_period=item_data.get("warranty_period")
            )
            db.add(item)
            if device_unit:
                device_unit.status = "sold"
            
        db.commit()
        return oid
    except Exception as e:
        db.rollback()
        raise e
    finally: db.close()

def _show_invoice(parent, order_id):
    from sqlalchemy.orm import joinedload
    db = LocalSessionLocal()
    try:
        order = (
            db.query(Order)
            .options(joinedload(Order.user))
            .filter(Order.id == order_id)
            .first()
        )
        if order:
            InvoiceDialog(parent=parent, order=order, items=order.items).exec()
    finally:
        db.close()

class OrdersView(SkeletonViewMixin, QWidget):
    SKELETON_KIND = "repairs"

    def __init__(self, current_user=None):
        super().__init__()
        self.current_user = current_user
        self.current_user_id = current_user.id if current_user else None
        self.setStyleSheet("background-color: #f8fafc;")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        header = QHBoxLayout()
        text_layout = QVBoxLayout()
        title = QLabel("Taller (Reparaciones)")
        title.setStyleSheet("font-size: 28px; font-weight: 900; color: #0f172a;")
        subtitle = QLabel("Gestión de equipos ingresados y en progreso")
        subtitle.setStyleSheet("font-size: 14px; color: #64748b; margin-top: 2px;")
        
        text_layout.addWidget(title)
        text_layout.addWidget(subtitle)
        header.addLayout(text_layout)
        header.addStretch()

        btn_refresh = QPushButton("Actualizar")
        btn_refresh.setCursor(Qt.PointingHandCursor)
        btn_refresh.setStyleSheet("background-color: white; color: #1e293b; border: 1px solid #cbd5e1; border-radius: 8px; padding: 12px 24px; font-weight: bold; font-size: 14px;")
        
        self.btn_print = QPushButton("Re-Imprimir Ticket")
        self.btn_print.setCursor(Qt.PointingHandCursor)
        self.btn_print.setStyleSheet("background-color: white; color: #1e293b; border: 1px solid #cbd5e1; border-radius: 8px; padding: 12px 24px; font-weight: bold; font-size: 14px;")
        self.btn_print.setEnabled(False)
        
        btn_add = QPushButton("+ Ingresar Equipo")
        self.btn_add = btn_add
        btn_add.setCursor(Qt.PointingHandCursor)
        btn_add.setStyleSheet("background-color: #25408f; color: white; border-radius: 8px; padding: 12px 24px; font-weight: bold; font-size: 14px;")
        
        header.addWidget(btn_refresh)
        header.addWidget(self.btn_print)
        header.addWidget(btn_add)
        layout.addLayout(header)
        layout.addSpacing(20)
        container = QFrame()
        container.setObjectName("OrdersContainer")
        container.setStyleSheet("#OrdersContainer { background-color: white; border-radius: 12px; border: 1px solid #e2e8f0; }")
        tl = QVBoxLayout(container)
        tl.setContentsMargins(20, 20, 20, 20)
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["CLIENTE", "ESTADO", "TOTAL", "FECHA", "ACCIONES"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Fixed)
        self.table.setColumnWidth(1, 230)
        self.table.setColumnWidth(4, 170)
        self.table.setStyleSheet("""
            QTableWidget { border: none; font-size: 14px; background-color: white; alternate-background-color: #f8fafc; }
            QHeaderView::section { background-color: #f8fafc; padding: 12px; font-weight: bold; border: none; border-bottom: 2px solid #e2e8f0; color: #475569; }
            QTableWidget::item { padding: 12px; border-bottom: 1px solid #f1f5f9; color: #0f172a; }
            QTableWidget::item:selected { background-color: #eff6ff !important; color: #2563eb !important; font-weight: bold; }
        """)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        tl.addWidget(self.table)
        layout.addWidget(container)
        btn_add.clicked.connect(self.add_order)
        btn_refresh.clicked.connect(self.load_data)
        self.btn_print.clicked.connect(self.print_selected)
        self.table.itemSelectionChanged.connect(lambda: self.btn_print.setEnabled(self.table.currentRow() >= 0))
        self.table.doubleClicked.connect(self.print_selected)
        self._orders = []
        self._overlay = LoadingOverlay(self, "Cargando taller")
        self._loader = None
        self._load_generation = 0

        self._init_skeleton()

        self.load_data()

    def _current_store_filter(self):
        is_admin = self.current_user and getattr(self.current_user, 'role', '') == 'admin'
        if not is_admin:
            return getattr(self.current_user, 'store_id', 'JCEL')
        main_win = self.window()
        if hasattr(main_win, "global_store_filter") and main_win.global_store_filter:
            txt = main_win.global_store_filter.currentText()
            if txt != "Todas":
                return txt
        return None

    def load_data(self):
        self._load_generation += 1
        generation = self._load_generation
        store_filter = self._current_store_filter()

        if self._loader is not None and self._loader.isRunning():
            return

        self.show_skeleton("Cargando taller...")
        self._overlay.show_overlay("Cargando taller")
        self._loader = BackgroundLoader(lambda: self._fetch_orders(store_filter))
        self._loader.loaded.connect(lambda result, gen=generation: self._on_orders_loaded(gen, result))
        self._loader.start()

    def _fetch_orders(self, store_filter):
        db = LocalSessionLocal()
        try:
            q = db.query(Order).filter(Order.is_repair == True)
            if store_filter:
                q = q.filter(Order.store_id == store_filter)

            orders = q.order_by(Order.created_at.desc()).all()
            return [{
                "id": o.id,
                "customer": o.customer_name,
                "status": o.status,
                "total": currency_manager.format_amount(o.total_amount, o.currency),
                "date": o.created_at.strftime("%d/%m/%Y %I:%M %p"),
            } for o in orders]
        finally:
            db.close()

    def _on_orders_loaded(self, generation, result):
        if generation != self._load_generation:
            return
        self._overlay.hide_overlay()
        self.hide_skeleton(min_ms=320)
        if isinstance(result, Exception):
            print("OrdersView load_data:", result)
            return
        self._apply_orders(result)

    def _apply_orders(self, orders):
        self._orders = orders
        self.table.setRowCount(len(orders))
        for row, o in enumerate(orders):
            self.table.setItem(row, 0, QTableWidgetItem(o["customer"]))

            # Status selector (QComboBox)
            st_map = {
                "pending": "PENDIENTE",
                "repair_in_progress": "EN TALLER",
                "ready_to_deliver": "LISTO PARA ENTREGA",
                "completed": "ENTREGADO",
                "cancelled": "CANCELADO"
            }

            combo = QComboBox()
            combo.setObjectName("OrdersStatusCombo")
            combo.addItems(list(st_map.values()))
            current_text = st_map.get(o["status"], o["status"].upper())
            combo.setCurrentText(current_text)
            combo.setMinimumWidth(190)

            # Styling del combo (QTableWidget + popup de Windows):
            # aseguramos fondo blanco + color de texto fijo en la vista (evita lista "lavada" / sin texto).
            combo_style = """
                QComboBox#OrdersStatusCombo {
                    border: 1px solid #e2e8f0;
                    border-radius: 6px;
                    padding: 4px 10px;
                    padding-right: 20px;
                    background: white;
                    color: #0f172a;
                    font-weight: bold;
                    font-size: 11px;
                    min-height: 28px;
                }
                QComboBox#OrdersStatusCombo::drop-down {
                    border: none;
                    width: 18px;
                }
                QComboBox#OrdersStatusCombo::down-arrow {
                    image: none;
                    width: 0px;
                    height: 0px;
                    border-left: 5px solid transparent;
                    border-right: 5px solid transparent;
                    border-top: 6px solid #475569;
                }
                QComboBox#OrdersStatusCombo QAbstractItemView {
                    background-color: #ffffff;
                    border: 1px solid #cbd5e1;
                    outline: 0px;
                    padding: 4px;
                }
                QComboBox#OrdersStatusCombo QAbstractItemView::item {
                    background-color: #ffffff;
                    color: #0f172a;
                    min-height: 24px;
                    padding: 6px 8px;
                    font-weight: 600;
                    font-size: 11px;
                }
                QComboBox#OrdersStatusCombo QAbstractItemView::item:hover {
                    background-color: #f1f5f9;
                }
                QComboBox#OrdersStatusCombo QAbstractItemView::item:selected {
                    background-color: #dbeafe;
                    color: #1d4ed8;
                }
            """
            # Color feedback based on status
            if o["status"] == "pending":
                combo_style += "QComboBox#OrdersStatusCombo { color: #9a3412; background: #ffedd5; border: 1px solid #fed7aa; }"
            elif o["status"] == "repair_in_progress":
                combo_style += "QComboBox#OrdersStatusCombo { color: #1e40af; background: #dbeafe; border: 1px solid #bfdbfe; }"
            elif o["status"] == "ready_to_deliver":
                combo_style += "QComboBox#OrdersStatusCombo { color: #5b21b6; background: #ede9fe; border: 1px solid #ddd6fe; }"
            elif o["status"] == "completed":
                combo_style += "QComboBox#OrdersStatusCombo { color: #065f46; background: #dcfce7; border: 1px solid #bbf7d0; }"

            # Evita que el popup quede enorme/raramente distribuido:
            # limita cuántos items se muestran antes de scroll.
            combo.setMaxVisibleItems(5)

            combo.setStyleSheet(combo_style)
            fusion_style = QStyleFactory.create("Fusion")
            if fusion_style:
                combo.setStyle(fusion_style)
                try:
                    combo.view().setStyle(fusion_style)
                except Exception:
                    pass
            combo.setCursor(Qt.PointingHandCursor)

            # Signal for status change
            def on_status_changed(text, oid=o["id"]):
                new_status = next((k for k, v in st_map.items() if v == text), "pending")
                self._update_status(oid, new_status)

            combo.currentTextChanged.connect(on_status_changed)

            container_widget = QWidget()
            container_layout = QHBoxLayout(container_widget)
            container_layout.setContentsMargins(6, 4, 6, 4)
            container_layout.setAlignment(Qt.AlignCenter)
            container_layout.addStretch()
            container_layout.addWidget(combo)
            container_layout.addStretch()
            self.table.setCellWidget(row, 1, container_widget)

            monto_item = QTableWidgetItem(o["total"])
            monto_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.table.setItem(row, 2, monto_item)
            self.table.setItem(row, 3, QTableWidgetItem(o["date"]))
            # Actions: Simplified
            btn_w = QWidget(); btn_l = QHBoxLayout(btn_w)
            btn_l.setContentsMargins(8, 6, 8, 6)
            act_btn = QPushButton("Ticket")
            act_btn.setCursor(Qt.PointingHandCursor)
            act_btn.setStyleSheet("""
                QPushButton {
                    background: #f1f5f9; color: #475569; border: 1px solid #e2e8f0; 
                    border-radius: 6px; font-weight: bold; font-size: 11px;
                    min-height: 26px; padding: 4px 10px;
                }
                QPushButton:hover { background: #e2e8f0; color: #0f172a; border: 1px solid #cbd5e1; }
            """)
            act_btn.clicked.connect(lambda _, oid=o["id"]: _show_invoice(self, oid))
            btn_l.addWidget(act_btn)

            # Add Borrar button for admins
            is_admin = self.current_user and getattr(self.current_user, 'role', '') == 'admin'
            if is_admin:
                del_btn = QPushButton("Borrar")
                del_btn.setCursor(Qt.PointingHandCursor)
                del_btn.setStyleSheet("""
                    QPushButton {
                        background: #fef2f2; color: #ef4444; border: 1px solid #fecaca; 
                        border-radius: 6px; font-weight: bold; font-size: 11px;
                        min-height: 26px; padding: 4px 10px;
                    }
                    QPushButton:hover { background: #fee2e2; color: #b91c1c; border: 1px solid #fca5a5; }
                """)
                del_btn.clicked.connect(lambda _, oid=o["id"]: self._delete_order(oid))
                btn_l.addWidget(del_btn)

            self.table.setCellWidget(row, 4, btn_w)
            self.table.setRowHeight(row, 58)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.resize_skeleton()
        if hasattr(self, "_overlay") and self._overlay.isVisible():
            self._overlay.setGeometry(self.rect())


    def _update_status(self, oid, new_status):
        db = LocalSessionLocal()
        try:
            o = db.query(Order).get(oid)
            if o:
                if new_status == "completed":
                    reply = QMessageBox.question(
                        self, "Confirmar Entrega",
                        f"¿Está seguro de marcar la orden de {o.customer_name} como ENTREGADA?\n\nEsto generará el ticket final y cerrará la orden.",
                        QMessageBox.Yes | QMessageBox.No, QMessageBox.No
                    )
                    if reply == QMessageBox.No:
                        self.load_data() # Reset
                        return

                o.status = new_status
                if new_status == "completed":
                    _show_invoice(self, o.id)
                db.commit()
                self.load_data()
                show_toast(self, "Estado actualizado correctamente.")
        except Exception as e: QMessageBox.critical(self, "Error", str(e))
        finally: db.close()

    def _delete_order(self, oid):
        reply = QMessageBox.question(
            self, "Confirmar", 
            "¿Seguro que desea eliminar esta orden de reparación?\nNo aparecerá más en los reportes.",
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
                    self.load_data()
                    show_toast(self, "Orden eliminada.")
            except Exception as e:
                db.rollback()
                QMessageBox.critical(self, "Error", str(e))
            finally:
                db.close()

    def print_selected(self):
        row = self.table.currentRow()
        if row < 0 or row >= len(self._orders): return
        _show_invoice(self, self._orders[row]["id"])

    def add_order(self):
        store_id = self.current_user.store_id if self.current_user else "JCEL"
        main_win = self.window()
        if hasattr(main_win, "global_store_filter") and main_win.global_store_filter:
            txt = main_win.global_store_filter.currentText()
            if txt != "Todas":
                store_id = txt
            
        dlg = NewOrderDialog(self, is_repair=True, store_id=store_id)
        if dlg.exec() == QDialog.Accepted and dlg.result_data:
            try:
                data = dlg.result_data
                if self.current_user_id: data["user_id"] = self.current_user_id
                oid = _create_order(data, store_id=store_id)
                self.load_data()
                _show_invoice(self, oid)
            except Exception as e: QMessageBox.critical(self, "Error", f"Error: {e}")
