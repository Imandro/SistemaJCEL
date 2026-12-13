from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QTableWidget,
    QTableWidgetItem, QHeaderView, QLabel, QFrame, QMessageBox, QDialog
)
from PySide6.QtCore import Qt
from app.utils.currency import currency_manager
from app.core.database import LocalSessionLocal
from app.models.order import Order
from app.models.product import Product
from app.services.inventory import record_stock_movement
from app.services.offline_policy import assert_operational
from app.ui.views.orders_view import NewOrderDialog, _create_order, _show_invoice, POS_EQUIPMENT_CATEGORIES
from app.ui.invoice_dialog import _resolve_seller_display
from app.ui.loading import LoadingOverlay, BackgroundLoader
from app.ui.toast import show_toast
from app.ui.skeleton import SkeletonViewMixin
from sqlalchemy.orm import joinedload


class CellphoneSalesView(SkeletonViewMixin, QWidget):
    SKELETON_KIND = "cellphones"

    def __init__(self, current_user=None):
        super().__init__()
        self.current_user = current_user
        self.current_user_id = current_user.id if current_user else None
        self.setStyleSheet("background-color: #f8fafc;")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)

        header = QHBoxLayout()
        text_layout = QVBoxLayout()
        title = QLabel("Ventas de Equipos y Accesorios")
        title.setStyleSheet("font-size: 28px; font-weight: 900; color: #0f172a;")
        subtitle = QLabel("Punto de venta directo para inventario de tienda")
        subtitle.setStyleSheet("font-size: 14px; color: #64748b; margin-top: 2px;")
        text_layout.addWidget(title)
        text_layout.addWidget(subtitle)
        
        header.addLayout(text_layout)
        header.addStretch()

        self.btn_print = QPushButton("Re-Imprimir Factura")
        self.btn_print.setCursor(Qt.PointingHandCursor)
        self.btn_print.setStyleSheet("background-color: white; color: #1e293b; border: 1px solid #cbd5e1; border-radius: 8px; padding: 12px 24px; font-weight: bold; font-size: 14px;")
        self.btn_print.setEnabled(False)
        self.btn_print.clicked.connect(self.print_selected)

        self.btn_pos = QPushButton("+ Nueva Venta Inmediata")
        self.btn_pos.setCursor(Qt.PointingHandCursor)
        self.btn_pos.setStyleSheet("background-color: #2563eb; color: white; border-radius: 8px; padding: 12px 24px; font-weight: bold; font-size: 14px;")
        self.btn_pos.clicked.connect(self.open_phone_pos)

        self.btn_delete = QPushButton("Eliminar Venta")
        self.btn_delete.setCursor(Qt.PointingHandCursor)
        self.btn_delete.setStyleSheet("background-color: #fef2f2; color: #dc2626; border: 1px solid #fecaca; border-radius: 8px; padding: 12px 24px; font-weight: bold; font-size: 14px;")
        self.btn_delete.setEnabled(False)
        self.btn_delete.clicked.connect(self.delete_selected)

        header.addWidget(self.btn_print)
        header.addWidget(self.btn_delete)
        header.addWidget(self.btn_pos)
        layout.addLayout(header)
        layout.addSpacing(20)

        container = QFrame()
        container.setStyleSheet("background-color: white; border-radius: 12px; border: 1px solid #e2e8f0;")
        tl = QVBoxLayout(container)
        tl.setContentsMargins(20, 20, 20, 20)

        ttitle = QLabel("Registro de Ventas")
        ttitle.setStyleSheet("font-size: 18px; font-weight: bold; color: #1e293b; border: none;")
        tl.addWidget(ttitle)
        tl.addSpacing(10)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["ID VENTA", "EQUIPO", "CLIENTE", "VENDEDOR", "TOTAL", "FECHA"]
        )
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setStyleSheet("""
            QTableWidget { border: none; gridline-color: #f1f5f9; font-size: 14px; color: #1e293b !important; background-color: white !important; }
            QHeaderView::section {
                background-color: #f8fafc !important; color: #475569 !important; font-weight: bold; font-size: 12px;
                border: none; border-bottom: 2px solid #e2e8f0; padding: 12px;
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

        self._phone_sales = []
        self._overlay = LoadingOverlay(self, "Cargando ventas")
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

    def open_phone_pos(self):
        try:
            assert_operational()
        except RuntimeError as exc:
            QMessageBox.warning(self, "ConexiÃ³n requerida", str(exc))
            return
        store_id = self.current_user.store_id if self.current_user else "JCEL"
        main_win = self.window()
        if hasattr(main_win, "global_store_filter") and main_win.global_store_filter:
            txt = main_win.global_store_filter.currentText()
            if txt != "Todas":
                store_id = txt
            
        dlg = NewOrderDialog(self, category_filter=list(POS_EQUIPMENT_CATEGORIES), store_id=store_id)
        dlg.setWindowTitle("Nueva Venta (Equipos / Accesorios)")
        if dlg.exec() == QDialog.Accepted and dlg.result_data:
            try:
                data = dlg.result_data
                if self.current_user_id: data["user_id"] = self.current_user_id
                oid = _create_order(data, force_status="completed", store_id=store_id)


                self.load_data()
                _show_invoice(self, oid)
            except Exception as e: QMessageBox.critical(self, "Error", f"Error: {e}")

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

        self.show_skeleton("Cargando ventas...")
        self._overlay.show_overlay("Cargando ventas")
        self._loader = BackgroundLoader(lambda: self._fetch_sales(store_filter))
        self._loader.loaded.connect(lambda result, gen=generation: self._on_sales_loaded(gen, result))
        self._loader.start()

    def _fetch_sales(self, store_filter):
        db = LocalSessionLocal()
        try:
            from app.models.order import OrderItem
            q = (
                db.query(Order)
                .options(joinedload(Order.user), joinedload(Order.items).joinedload(OrderItem.product))
                .join(OrderItem)
                .filter(
                    Order.status == "completed",
                    Order.is_repair == False,
                    OrderItem.is_recharge == False,
                    Order.is_deleted == False
                )
            )

            if store_filter:
                q = q.filter(Order.store_id == store_filter)

            sales = q.order_by(Order.created_at.desc()).all()
            rows = []
            for s in sales:
                if len(s.items) > 1:
                    item_name = f"{s.items[0].product.name} (+{len(s.items)-1})"
                elif s.items:
                    item_name = s.items[0].product.name
                else:
                    item_name = "Equipo"

                v = _resolve_seller_display(s)
                rows.append({
                    "id": s.id,
                    "item_name": item_name,
                    "customer": s.customer_name,
                    "seller": v if v else "—",
                    "total": currency_manager.format_amount(s.total_amount, s.currency),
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
            print("Load Data Error:", result)
            return

        self._phone_sales = result
        self.table.setRowCount(len(result))
        for row, s in enumerate(result):
            self.table.setItem(row, 0, QTableWidgetItem(f"#{s['id'][:8].upper()}"))
            self.table.setItem(row, 1, QTableWidgetItem(s["item_name"]))
            self.table.setItem(row, 2, QTableWidgetItem(s["customer"]))
            self.table.setItem(row, 3, QTableWidgetItem(s["seller"]))
            self.table.setItem(row, 4, QTableWidgetItem(s["total"]))
            self.table.setItem(row, 5, QTableWidgetItem(s["date"]))
            self.table.setRowHeight(row, 44)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.resize_skeleton()
        if hasattr(self, "_overlay") and self._overlay.isVisible():
            self._overlay.setGeometry(self.rect())

    def print_selected(self):
        row = self.table.currentRow()
        if row < 0 or row >= len(self._phone_sales): return
        _show_invoice(self, self._phone_sales[row]["id"])

    def delete_selected(self):
        try:
            assert_operational()
        except RuntimeError as exc:
            QMessageBox.warning(self, "ConexiÃ³n requerida", str(exc))
            return
        row = self.table.currentRow()
        if row < 0: return
        order = self._phone_sales[row]
        
        reply = QMessageBox.question(
            self, "Confirmar", 
            f"¿Seguro que desea eliminar la venta {order['id'][:8].upper()}?\nSe marcará como eliminada y se sincronizará.",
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
                    show_toast(self, "Venta eliminada.")
            except Exception as e:
                db.rollback()
                QMessageBox.critical(self, "Error", f"Error al eliminar: {e}")
            finally:
                db.close()
