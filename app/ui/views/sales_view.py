from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QTableWidget,
    QTableWidgetItem, QHeaderView, QLabel, QFrame, QMessageBox, QDialog,
    QFormLayout, QComboBox, QLineEdit
)
from PySide6.QtCore import Qt
from app.utils.currency import currency_manager
from app.core.database import LocalSessionLocal
from app.models.order import Order, OrderItem
from app.models.product import Product
from app.services.inventory import record_stock_movement
from app.services.offline_policy import assert_operational
from app.ui.views.orders_view import _show_invoice
from app.ui.invoice_dialog import _resolve_seller_display
from app.ui.loading import LoadingOverlay, BackgroundLoader
from app.ui.toast import show_toast
from app.ui.skeleton import SkeletonViewMixin
from sqlalchemy.orm import joinedload
import uuid

# --- TIGO / CLARO PACKAGES ---
PACKAGES = {
    "Tigo": [
        "MEGA1", "MEGA2", "MEGA4", "MEGA6", "MEGA7", "MEGA15",
        "Recarga General", "Recarga Saldo",
    ],
    "Claro": [
        "TODO1", "TODO2", "TODO3", "TODO4", "TODO5", "TODO8",
        "Recarga General", "Recarga Saldo",
    ]
}

class RechargeDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Nueva Recarga Telefónica")
        self.resize(420, 330)
        self.result_data = None

        self.setStyleSheet("""
            QDialog { background-color: #f8fafc; }
            QLabel { color: #1e293b; font-weight: bold; font-size: 13px; }
            QLineEdit, QComboBox {
                background-color: white; color: #1e293b; 
                border: 1px solid #cbd5e1; border-radius: 4px; padding: 6px;
                selection-background-color: #3b82f6; selection-color: white;
            }
            QComboBox QAbstractItemView {
                background-color: white; color: #1e293b;
                selection-background-color: #3b82f6; selection-color: white;
            }
        """)

        layout = QFormLayout(self)

        self.operator_input = QComboBox()
        self.operator_input.addItems(["Tigo", "Claro"])
        
        self.package_input = QComboBox()
        
        self.phone_input = QLineEdit()
        self.phone_input.setPlaceholderText("Ej. 8888-8888")

        self.price_input = QLineEdit()
        self.price_input.setPlaceholderText("Ingrese el monto (ej. 50)")

        self.seller_input = QLineEdit()
        self.seller_input.setPlaceholderText("Vendedor / asesor (opcional)")
        
        self.payment_method_input = QComboBox()
        self.payment_method_input.addItems(["Efectivo", "Tarjeta", "Transferencia"])

        self.currency_input = QComboBox()
        self.currency_input.addItems(["NIO", "USD"])
        self.currency_input.setCurrentText("NIO") 

        layout.addRow("Operador:", self.operator_input)
        layout.addRow("Paquete:", self.package_input)
        layout.addRow("N° de Teléfono:", self.phone_input)
        layout.addRow("Monto:", self.price_input)
        layout.addRow("Moneda de Pago:", self.currency_input)
        layout.addRow("Vendedor / asesor:", self.seller_input)
        layout.addRow("Método de Pago:", self.payment_method_input)

        self.operator_input.currentTextChanged.connect(self._update_packages)
        self._update_packages()

        # Buttons
        btn_layout = QHBoxLayout()
        save_btn = QPushButton("Confirmar Recarga")
        save_btn.setStyleSheet("background-color: #10b981; color: white; border-radius: 6px; padding: 8px 18px; font-weight: bold;")
        cancel_btn = QPushButton("Cancelar")
        cancel_btn.setStyleSheet("background-color: #f1f5f9; color: #475569; border-radius: 6px; padding: 8px 14px;")
        save_btn.clicked.connect(self.validate_and_accept)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(save_btn)
        btn_layout.addWidget(cancel_btn)
        layout.addRow(btn_layout)

    def _update_packages(self):
        op = self.operator_input.currentText()
        self.package_input.clear()
        self.package_input.addItems(PACKAGES.get(op, []))

    def validate_and_accept(self):
        phone = self.phone_input.text().strip()
        if not phone or len(phone) < 8:
            QMessageBox.warning(self, "Error", "Ingrese un número de teléfono válido.")
            return

        price_text = self.price_input.text().strip().replace(",", "")
        try:
            final_price = float(price_text)
        except ValueError:
            QMessageBox.warning(self, "Error", "Ingrese un monto válido.")
            return

        if final_price <= 0:
            QMessageBox.warning(self, "Error", "El monto debe ser mayor a 0.")
            return

        pkg = self.package_input.currentText()
        currency = self.currency_input.currentText()
        sn = self.seller_input.text().strip()
        self.result_data = {
            "operator": self.operator_input.currentText(),
            "package_name": pkg,
            "phone": phone,
            "unit_price": final_price,
            "currency": currency,
            "payment_method": self.payment_method_input.currentText(),
            "seller_name": sn or None,
        }
        self.accept()

class SalesView(SkeletonViewMixin, QWidget):
    SKELETON_KIND = "recharges"

    def __init__(self, current_user=None):
        super().__init__()
        self.current_user = current_user
        self.current_user_id = current_user.id if current_user else None
        self.setStyleSheet("background-color: #f8fafc;")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)

        # Header
        header = QHBoxLayout()
        text_layout = QVBoxLayout()
        title = QLabel("Venta Rápida y Recargas")
        title.setStyleSheet("font-size: 28px; font-weight: 900; color: #0f172a;")
        subtitle = QLabel("Punto de venta directo para servicios telefónicos")
        subtitle.setStyleSheet("font-size: 14px; color: #64748b; margin-top: 2px;")
        
        text_layout.addWidget(title)
        text_layout.addWidget(subtitle)
        header.addLayout(text_layout)
        header.addStretch()

        self.btn_print = QPushButton("Re-Imprimir Ticket")
        self.btn_print.setCursor(Qt.PointingHandCursor)
        self.btn_print.setStyleSheet("background-color: white; color: #1e293b; border: 1px solid #cbd5e1; border-radius: 8px; padding: 12px 24px; font-weight: bold; font-size: 14px;")
        self.btn_print.setEnabled(False)
        self.btn_print.clicked.connect(self.print_selected)

        self.btn_pos = QPushButton("+ Nueva Recarga Inmediata")
        self.btn_pos.setCursor(Qt.PointingHandCursor)
        self.btn_pos.setStyleSheet("background-color: #10b981; color: white; border-radius: 8px; padding: 12px 24px; font-weight: bold; font-size: 14px;")
        self.btn_pos.clicked.connect(self.open_pos)

        self.btn_delete = QPushButton("Eliminar Registro")
        self.btn_delete.setCursor(Qt.PointingHandCursor)
        self.btn_delete.setStyleSheet("background-color: #fef2f2; color: #dc2626; border: 1px solid #fecaca; border-radius: 8px; padding: 12px 24px; font-weight: bold; font-size: 14px;")
        self.btn_delete.setEnabled(False)
        self.btn_delete.clicked.connect(self.delete_selected)

        header.addWidget(self.btn_print)
        header.addWidget(self.btn_delete)
        header.addWidget(self.btn_pos)
        layout.addLayout(header)
        layout.addSpacing(20)

        # Table
        container = QFrame()
        container.setStyleSheet(
            "background-color: white; border-radius: 12px; border: 1px solid #e2e8f0;")
        tl = QVBoxLayout(container)
        tl.setContentsMargins(20, 20, 20, 20)

        ttitle = QLabel("Registro de Recargas")
        ttitle.setStyleSheet(
            "font-size: 18px; font-weight: bold; color: #1e293b; border: none;")
        tl.addWidget(ttitle)
        tl.addSpacing(10)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            [
                "TRANSACCIÓN",
                "OPERADOR",
                "N° TELÉFONO",
                "PAQUETE",
                "VENDEDOR",
                "TOTAL",
                "FECHA",
            ]
        )
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setStyleSheet("""
            QTableWidget { border: none; gridline-color: #f1f5f9; font-size: 14px; color: #1e293b !important; background-color: white !important; }
            QHeaderView::section {
                background-color: #f8fafc !important; color: #475569 !important; font-weight: bold; font-size: 12px;
                border: none; border-bottom: 2px solid #e2e8f0; padding: 12px; text-transform: uppercase;
            }
            QTableWidget::item { padding: 12px; border-bottom: 1px solid #f1f5f9; color: #0f172a !important; }
            QTableWidget::item:selected { background-color: #eff6ff !important; color: #2563eb !important; font-weight: bold; }
        """)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)

        tl.addWidget(self.table)
        layout.addWidget(container)

        self._sales = []
        self._overlay = LoadingOverlay(self, "Cargando recargas")
        self._loader = None
        self._load_generation = 0
        self.table.itemSelectionChanged.connect(self._on_selection_changed)
        self.table.doubleClicked.connect(self.print_selected)
        
        self._init_skeleton()

    def _on_selection_changed(self):
        has_sel = self.table.currentRow() >= 0
        self.btn_print.setEnabled(has_sel)
        is_admin = self.current_user and getattr(self.current_user, 'role', '') == 'admin'
        self.btn_delete.setEnabled(has_sel and is_admin)

        layout.addStretch()

    def open_pos(self):
        try:
            assert_operational()
        except RuntimeError as exc:
            QMessageBox.warning(self, "ConexiÃ³n requerida", str(exc))
            return
        dlg = RechargeDialog(self)

        if dlg.exec() == QDialog.Accepted and dlg.result_data:
            db = LocalSessionLocal()
            try:
                data = dlg.result_data
                # Use store from global context (MainWindow) or current user
                store_id = self.current_user.store_id if self.current_user else "JCEL"
                main_win = self.window()
                if hasattr(main_win, "global_store_filter") and main_win.global_store_filter:
                    txt = main_win.global_store_filter.currentText()
                    if txt != "Todas":
                        store_id = txt
                
                virtual_prod = db.query(Product).filter(
                    Product.sku == "RECARGA01", 
                    Product.store_id == store_id
                ).first()
                
                if not virtual_prod:
                    virtual_prod = Product(
                        id=str(uuid.uuid4()),
                        name="Recarga de Saldo",
                        sku="RECARGA01",
                        price=0.0,
                        stock_quantity=99999,
                        category="general",
                        store_id=store_id
                    )
                    db.add(virtual_prod)
                    db.commit()

                oid = str(uuid.uuid4())
                order = Order(
                    id=oid,
                    user_id=self.current_user_id,
                    customer_name="Cliente de Recarga",
                    status="completed",
                    payment_method=data["payment_method"],
                    total_amount=data["unit_price"],
                    store_id=store_id,
                    currency=data["currency"],
                    seller_name=data.get("seller_name"),
                )
                db.add(order)
                
                item = OrderItem(
                    id=str(uuid.uuid4()),
                    order_id=oid,
                    product_id=virtual_prod.id,
                    custom_name=f"{data['operator']} - {data['package_name']}",
                    quantity=1,
                    unit_price=data["unit_price"],
                    is_recharge=True,
                    operator=data["operator"],
                    phone_number=data["phone"]
                )
                db.add(item)
                db.commit()

                

                
                self.load_data()
                QMessageBox.information(self, "Exito", "Recarga registrada exitosamente.")
                _show_invoice(self, oid)
            except Exception as e:
                db.rollback()
                QMessageBox.critical(self, "Error", f"Error al registrar recarga: {e}")
            finally:
                db.close()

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

        self.show_skeleton("Cargando recargas...")
        self._overlay.show_overlay("Cargando recargas")
        self._loader = BackgroundLoader(lambda: self._fetch_sales(store_filter))
        self._loader.loaded.connect(lambda result, gen=generation: self._on_sales_loaded(gen, result))
        self._loader.start()

    def _fetch_sales(self, store_filter):
        db = LocalSessionLocal()
        try:
            q = (
                db.query(Order)
                .options(joinedload(Order.user), joinedload(Order.items))
                .join(OrderItem)
                .filter(
                    Order.status == "completed",
                    OrderItem.is_recharge == True,
                    Order.is_deleted == False
                )
            )

            if store_filter:
                q = q.filter(Order.store_id == store_filter)

            sales = q.order_by(Order.created_at.desc()).all()
            rows = []
            for s in sales:
                item_obj = s.items[0] if s.items else None
                op = item_obj.operator if item_obj else "N/A"
                num = item_obj.phone_number if item_obj else "N/A"
                pkg = item_obj.custom_name if item_obj and item_obj.custom_name else ("Paquete" if item_obj else "N/A")
                v = _resolve_seller_display(s)
                symbol = "C$" if s.currency == "NIO" else "$"
                rows.append({
                    "id": s.id,
                    "operator": op,
                    "phone": num,
                    "package": pkg,
                    "seller": v if v else "—",
                    "total": f"{symbol}{s.total_amount:,.2f}",
                    "date": s.created_at.strftime("%d/%m/%Y %I:%M %p"),
                })
            return rows
        finally:
            db.close()

    def _on_sales_loaded(self, generation, result):
        if generation != self._load_generation:
            return
        self._overlay.hide_overlay()
        self.hide_skeleton(min_ms=320)
        if isinstance(result, Exception):
            print("SalesView load_data:", result)
            return

        self._sales = result
        self.table.setRowCount(len(result))
        for row, s in enumerate(result):
            self.table.setItem(row, 0, QTableWidgetItem(f"#{s['id'][:8].upper()}"))
            self.table.setItem(row, 1, QTableWidgetItem(s["operator"]))
            self.table.setItem(row, 2, QTableWidgetItem(s["phone"]))
            self.table.setItem(row, 3, QTableWidgetItem(s["package"]))
            self.table.setItem(row, 4, QTableWidgetItem(s["seller"]))
            self.table.setItem(row, 5, QTableWidgetItem(s["total"]))
            self.table.setItem(row, 6, QTableWidgetItem(s["date"]))
            self.table.setRowHeight(row, 44)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.resize_skeleton()
        if hasattr(self, "_overlay") and self._overlay.isVisible():
            self._overlay.setGeometry(self.rect())

    def print_selected(self):
        row = self.table.currentRow()
        if row < 0 or row >= len(self._sales):
            return
        _show_invoice(self, self._sales[row]["id"])

    def delete_selected(self):
        try:
            assert_operational()
        except RuntimeError as exc:
            QMessageBox.warning(self, "ConexiÃ³n requerida", str(exc))
            return
        row = self.table.currentRow()
        if row < 0: return
        order = self._sales[row]
        
        reply = QMessageBox.question(
            self, "Confirmar", 
            f"¿Seguro que desea eliminar el registro de recarga {order['id'][:8].upper()}?\nSe marcará como eliminado y se sincronizará.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            db = LocalSessionLocal()
            try:
                db_order = db.query(Order).filter(Order.id == order["id"]).first()
                if db_order:
                    if not db_order.is_deleted:
                        for item in db_order.items:
                            prod = item.product
                            if prod and (prod.stock_quantity or 0) < 9000:
                                before = prod.stock_quantity or 0
                                quantity = item.quantity or 0
                                prod.stock_quantity = before + quantity
                                record_stock_movement(
                                    db, prod, quantity, "entrada",
                                    reason="Cancelación de venta",
                                    user_id=self.current_user_id,
                                    reference=db_order.id,
                                    qty_before=before,
                                    qty_after=prod.stock_quantity,
                                )
                    db_order.is_deleted = True
                    db.commit()
                    self.load_data()
                    show_toast(self, "Registro eliminado.")
            except Exception as e:
                db.rollback()
                QMessageBox.critical(self, "Error", f"Error al eliminar: {e}")
            finally:
                db.close()
