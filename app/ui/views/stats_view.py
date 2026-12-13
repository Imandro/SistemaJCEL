from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QGridLayout, QPushButton, QComboBox
)
from PySide6.QtCore import Qt
from app.utils.currency import currency_manager
from app.core.database import LocalSessionLocal
from app.models.order import Order, OrderItem
from app.models.product import Product
from sqlalchemy import func, or_
from datetime import date
import csv
from PySide6.QtWidgets import QFileDialog, QMessageBox, QScrollArea
from app.ui.loading import LoadingOverlay, BackgroundLoader
from app.ui.skeleton import SkeletonViewMixin


MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio",
         "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


def _hex_to_rgba(hex_color, alpha=0.08):
    h = hex_color.lstrip('#')
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r},{g},{b},{alpha})"


class StatsView(SkeletonViewMixin, QWidget):
    SKELETON_KIND = "stats"

    def __init__(self, current_user=None):
        super().__init__()
        self.current_user = current_user
        self.setStyleSheet("background-color: #f8fafc;")

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        self._overlay = LoadingOverlay(self, "Cargando estadísticas")
        self._loader = None
        self._load_generation = 0

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background-color: transparent; }")

        container = QWidget()
        container.setStyleSheet("background-color: transparent;")
        layout = QVBoxLayout(container)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(20)

        # ── HEADER ──────────────────────────────────────────────────────
        hoy = date.today()
        header_layout = QHBoxLayout()
        header_text = QVBoxLayout()
        title = QLabel("Estadísticas y Reportes")
        title.setStyleSheet("font-size: 28px; font-weight: 900; color: #0f172a;")
        self.subtitle = QLabel(f"Datos actualizados al {hoy.day} de {MESES[hoy.month-1]} de {hoy.year}")
        self.subtitle.setStyleSheet("font-size: 14px; color: #475569; margin-top: 2px;")
        header_text.addWidget(title)
        header_text.addWidget(self.subtitle)
        header_layout.addLayout(header_text)

        self.store_filter = None

        header_layout.addStretch()

        self.period_filter = QComboBox()
        self.period_filter.addItems(["Hoy", "Esta Semana", "Esta Quincena", "Este Mes", "Este Trimestre", "Este Año"])
        self.period_filter.setStyleSheet(
            """
            QComboBox {
                padding: 10px;
                border-radius: 8px;
                border: 1px solid #cbd5e1;
                background: white;
                color: #0f172a;
                font-weight: bold;
                min-width: 150px;
            }
            QComboBox QAbstractItemView {
                background: #ffffff;
                color: #0f172a;
                selection-background-color: #2563eb;
                selection-color: #ffffff;
                outline: 0;
            }
            """
        )
        self.period_filter.currentTextChanged.connect(lambda _: self.load_data())
        header_layout.addWidget(self.period_filter)

        self.btn_export = QPushButton("Exportar CSV")
        self.btn_export.setCursor(Qt.PointingHandCursor)
        self.btn_export.setStyleSheet("background-color: #10b981; color: white; border-radius: 8px; padding: 12px 24px; font-weight: bold; font-size: 14px;")
        self.btn_export.clicked.connect(self.export_to_csv)
        header_layout.addWidget(self.btn_export)
        layout.addLayout(header_layout)

        # ── ROLE RESTRICTION ────────────────────────────────────────────
        is_admin = self.current_user and hasattr(self.current_user, 'role') and self.current_user.role == "admin"
        if not is_admin:
            self.btn_export.hide()
            msg = QLabel("Acceso Denegado\n\nEsta sección es exclusiva para Administradores.")
            msg.setAlignment(Qt.AlignCenter)
            msg.setStyleSheet("color: #dc2626; font-size: 18px; font-weight: bold; padding: 40px;")
            layout.addWidget(msg)
            layout.addStretch()
            scroll.setWidget(container)
            main_layout.addWidget(scroll)
            return

        # ── KPI CARDS ──────────────────────────────────────────────
        self.lbl_period_revenue = QLabel("—")
        self.lbl_period_orders = QLabel("—")
        self.lbl_total_revenue = QLabel("—")
        self.lbl_total_orders = QLabel("—")

        kpi_grid = QGridLayout()
        kpi_grid.setSpacing(20)
        
        self.period_title = QLabel("Resumen del Periodo")
        self.period_title.setStyleSheet("font-size: 18px; font-weight: 800; color: #0f172a; margin-top: 10px;")
        layout.addWidget(self.period_title)

        kpi_grid.addWidget(self._card("Ventas del Periodo", self.lbl_period_revenue, "Seleccionado", "#059669"), 0, 0)
        kpi_grid.addWidget(self._card("Órdenes del Periodo", self.lbl_period_orders, "Seleccionado", "#2563eb"), 0, 1)
        kpi_grid.addWidget(self._card("Ingresos Históricos", self.lbl_total_revenue, "Total acumulado", "#8b5cf6"), 1, 0)
        kpi_grid.addWidget(self._card("Órdenes Históricas", self.lbl_total_orders, "Total acumulado", "#f59e0b"), 1, 1)
        layout.addLayout(kpi_grid)

        # ── SECTION 3: Estado del Inventario ─────────────────────────
        self.lbl_products = QLabel("—")
        self.lbl_low_stock = QLabel("—")

        s3 = QFrame()
        s3.setObjectName("S3")
        s3.setStyleSheet("#S3 { border: none; }")
        s3l = QVBoxLayout(s3)
        s3t = QLabel("Estado del Inventario")
        s3t.setStyleSheet("font-size: 18px; font-weight: 800; color: #0f172a; margin-top: 10px; margin-bottom: 10px;")
        s3l.addWidget(s3t)

        s3g = QGridLayout()
        s3g.setSpacing(20)
        s3g.addWidget(self._card("Total Productos", self.lbl_products, "Productos", "#6366f1"), 0, 0)
        s3g.addWidget(self._card("Bajo Stock", self.lbl_low_stock, "Stock", "#dc2626"), 0, 1)
        s3l.addLayout(s3g)
        layout.addWidget(s3)

        # ── SECTION 4: Product Profit Stats ──────────────────────────
        profit_panel = QFrame()
        profit_panel.setObjectName("ProfitP")
        profit_panel.setStyleSheet("#ProfitP { background-color: white; border-radius: 16px; border: 1px solid #e2e8f0; }")
        profit_layout = QVBoxLayout(profit_panel)
        profit_layout.setContentsMargins(20, 20, 20, 20)

        profit_title = QLabel("Análisis de Márgenes por Producto")
        profit_title.setStyleSheet("font-size: 18px; font-weight: 800; color: #0f172a;")
        profit_layout.addWidget(profit_title)

        sel_layout = QHBoxLayout()
        sel_lbl = QLabel("Seleccionar Producto:")
        sel_lbl.setStyleSheet("font-size: 13px; color: #475569;")
        sel_layout.addWidget(sel_lbl)
        self.product_selector = QComboBox()
        self.product_selector.setEditable(True)
        self.product_selector.setInsertPolicy(QComboBox.NoInsert)
        self.product_selector.setStyleSheet(
            """
            QComboBox {
                padding: 8px;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
                min-width: 300px;
                background-color: white;
                color: #1e293b;
            }
            QComboBox QAbstractItemView {
                background: #ffffff;
                color: #0f172a;
                selection-background-color: #2563eb;
                selection-color: #ffffff;
                outline: 0;
            }
            """
        )
        self.product_selector.currentIndexChanged.connect(self._update_product_stats)
        sel_layout.addWidget(self.product_selector)
        sel_layout.addStretch()
        profit_layout.addLayout(sel_layout)

        profit_cards = QHBoxLayout()
        profit_cards.setSpacing(15)
        self.lbl_p_purchase, f1 = self._mini_stat("Precio Compra", "—", "#64748b")
        self.lbl_p_sale, f2 = self._mini_stat("Precio Venta", "—", "#2563eb")
        self.lbl_p_profit, f3 = self._mini_stat("Ganancia/Unidad", "—", "#10b981")
        profit_cards.addWidget(f1)
        profit_cards.addWidget(f2)
        profit_cards.addWidget(f3)
        profit_layout.addLayout(profit_cards)
        layout.addWidget(profit_panel)

        # ── Empty state ──────────────────────────────────────────────
        self._empty = QLabel("Sin datos suficientes.\n¡Registra tu primera orden!")
        self._empty.setAlignment(Qt.AlignCenter)
        self._empty.setStyleSheet("color: #64748b; font-size: 15px; padding: 30px;")
        self._empty.hide()
        layout.addWidget(self._empty)

        layout.addStretch()
        scroll.setWidget(container)
        main_layout.addWidget(scroll)
        self._init_skeleton()

    # ── Card builders ──────────────────────────────────────────────────
    _card_counter = 0

    def _card(self, title_text, val_label, icon, color):
        StatsView._card_counter += 1
        oid = f"SCard{StatsView._card_counter}"
        card = QFrame()
        card.setObjectName(oid)
        card.setStyleSheet(f"#{oid} {{ background: white; border: 1px solid #f1f5f9; border-radius: 20px; }} #{oid}:hover {{ border: 1px solid #3b82f6; }}")
        card.setMinimumHeight(120)
        l = QVBoxLayout(card)
        l.setContentsMargins(20, 20, 20, 20)
        h = QHBoxLayout()
        ic = QLabel(icon)
        ic.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {color}; background-color: {_hex_to_rgba(color, 0.1)}; padding: 12px 10px; border-radius: 12px; min-width: 52px;")
        h.addWidget(ic)
        info = QVBoxLayout()
        t = QLabel(title_text)
        t.setStyleSheet("font-size: 13px; color: #475569; font-weight: 600; text-transform: uppercase; letter-spacing: 0.5px;")
        val_label.setStyleSheet(f"font-size: 28px; font-weight: 800; color: #1e293b;")
        info.addWidget(t)
        info.addWidget(val_label)
        h.addLayout(info)
        h.addStretch()
        l.addLayout(h)
        return card

    def _mini_stat(self, title, val, color):
        frame = QFrame()
        frame.setObjectName("MSBox")
        frame.setStyleSheet("#MSBox { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 10px; }")
        l = QVBoxLayout(frame)
        t = QLabel(title)
        t.setStyleSheet("font-size: 10px; color: #475569; font-weight: bold; text-transform: uppercase; border: none;")
        v = QLabel(val)
        v.setStyleSheet(f"font-size: 20px; font-weight: 800; color: {color}; border: none;")
        l.addWidget(t)
        l.addWidget(v)
        return v, frame

    # ── Data ───────────────────────────────────────────────────────────
    def export_to_csv(self):
        db = LocalSessionLocal()
        try:
            store_filter = None
            main_win = self.window()
            if hasattr(main_win, "global_store_filter") and main_win.global_store_filter:
                txt = main_win.global_store_filter.currentText()
                if txt != "Todas":
                    store_filter = txt
            
            query = db.query(Order).filter(Order.is_deleted == False)
            if store_filter:
                query = query.filter(Order.store_id == store_filter)
            
            orders = query.order_by(Order.created_at.desc()).all()
            if not orders:
                QMessageBox.information(self, "Sin datos", f"No hay órdenes {'en ' + store_filter if store_filter else ''} para exportar.")
                return
            path, _ = QFileDialog.getSaveFileName(self, "Guardar Reporte", f"Reporte_{date.today().strftime('%Y%m%d')}.csv", "CSV (*.csv)")
            if not path:
                return
            with open(path, mode='w', newline='', encoding='utf-8') as f:
                w = csv.writer(f)
                w.writerow(["ID", "Cliente", "Estado", "Pago", "Total", "Abono", "Reparación", "Fecha"])
                for o in orders:
                    w.writerow([o.id, o.customer_name, o.status, o.payment_method, f"{o.total_amount:.2f}", f"{o.advance_payment:.2f}", "Sí" if o.is_repair else "No", o.created_at.strftime("%Y-%m-%d %H:%M:%S")])
            QMessageBox.information(self, "Éxito", f"Reporte exportado a:\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error al exportar: {e}")
        finally:
            db.close()

    def _update_product_stats(self):
        pid = self.product_selector.currentData()
        if pid is None:
            for lbl in [self.lbl_p_purchase, self.lbl_p_sale, self.lbl_p_profit]:
                lbl.setText("—")
            return
        db = LocalSessionLocal()
        try:
            p = db.query(Product).filter(Product.id == pid).first()
            if p:
                pur = p.purchase_price if p.purchase_price is not None else 0.0
                sal = p.price if p.price is not None else 0.0
                pro = sal - pur
                self.lbl_p_purchase.setText(currency_manager.format(pur))
                self.lbl_p_sale.setText(currency_manager.format(sal))
                self.lbl_p_profit.setText(currency_manager.format(pro))
                self.lbl_p_profit.setStyleSheet(f"font-size: 20px; font-weight: 800; color: {'#10b981' if pro >= 0 else '#ef4444'}; border: none;")
        except Exception as e:
            print(f"Error: {e}")
        finally:
            db.close()

    def _current_store_filter(self):
        main_win = self.window()
        if hasattr(main_win, "global_store_filter") and main_win.global_store_filter:
            txt = main_win.global_store_filter.currentText()
            if txt != "Todas":
                return txt
        return None

    def load_data(self):
        is_admin = self.current_user and hasattr(self.current_user, 'role') and self.current_user.role == "admin"
        if not is_admin:
            return

        from datetime import timedelta
        hoy = date.today()
        period_text = self.period_filter.currentText()
        self.period_title.setText(f"Resumen: {period_text}")

        # Calculate start date based on period
        start_date = hoy
        if period_text == "Esta Semana": start_date = hoy - timedelta(days=7)
        elif period_text == "Esta Quincena": start_date = hoy - timedelta(days=15)
        elif period_text == "Este Mes": start_date = hoy - timedelta(days=30)
        elif period_text == "Este Trimestre": start_date = hoy - timedelta(days=90)
        elif period_text == "Este Año": start_date = hoy - timedelta(days=365)

        self.subtitle.setText(f"Datos del {start_date.strftime('%d/%m/%Y')} al {hoy.strftime('%d/%m/%Y')}")

        store_filter = self._current_store_filter()

        self._load_generation += 1
        generation = self._load_generation
        if self._loader is not None and self._loader.isRunning():
            return

        self.show_skeleton("Calculando estadísticas...")
        self._overlay.show_overlay("Cargando estadísticas")
        self._loader = BackgroundLoader(
            lambda: self._fetch_stats(store_filter, period_text, start_date, hoy)
        )
        self._loader.loaded.connect(lambda result, gen=generation: self._on_stats_loaded(gen, result))
        self._loader.start()

    def _fetch_stats(self, store_filter, period_text, start_date, hoy):
        db = LocalSessionLocal()
        try:
            q_orders = db.query(Order).filter(Order.status != "cancelled", Order.is_deleted == False)
            if store_filter:
                q_orders = q_orders.filter(Order.store_id == store_filter)

            all_orders = q_orders.all()
            safe_rate = max(0.0001, currency_manager.exchange_rate)

            hist_completed = [o for o in all_orders if o.status == "completed"]
            total_rev = sum(o.total_amount / (safe_rate if o.currency == "NIO" else 1.0) for o in hist_completed)

            if period_text == "Hoy":
                period_orders = [o for o in all_orders if o.created_at.date() == hoy]
            else:
                period_orders = [o for o in all_orders if o.created_at.date() >= start_date]

            p_completed = [o for o in period_orders if o.status == "completed"]
            period_rev = sum(o.total_amount / (safe_rate if o.currency == "NIO" else 1.0) for o in p_completed)

            q_products = db.query(Product)
            if store_filter:
                q_products = q_products.filter(Product.store_id == store_filter)
            q_products = q_products.filter(or_(Product.is_active == True, Product.is_active.is_(None)))  # noqa: E712

            product_count = q_products.count()
            low_stock = q_products.filter(
                Product.stock_quantity <= func.coalesce(Product.min_stock, 5)
            ).count()
            products = [(p.name, p.id) for p in q_products.order_by(Product.name).all()]

            return {
                "total_rev": total_rev,
                "total_orders": len(all_orders),
                "period_rev": period_rev,
                "period_orders": len(period_orders),
                "product_count": product_count,
                "low_stock": low_stock,
                "products": products,
            }
        finally:
            db.close()

    def _on_stats_loaded(self, generation, result):
        if generation != self._load_generation:
            return
        self._overlay.hide_overlay()
        self.hide_skeleton(min_ms=320)
        if isinstance(result, Exception):
            print("StatsView load_data error:", result)
            return
        self._apply_stats(result)

    def _apply_stats(self, data):
        self.lbl_total_revenue.setText(currency_manager.format(data["total_rev"]))
        self.lbl_total_orders.setText(str(data["total_orders"]))
        self.lbl_period_revenue.setText(currency_manager.format(data["period_rev"]))
        self.lbl_period_orders.setText(str(data["period_orders"]))

        self.lbl_products.setText(str(data["product_count"]))
        low_stock = data["low_stock"]
        lc = "#dc2626" if low_stock > 0 else "#047857"
        self.lbl_low_stock.setText(str(low_stock))
        self.lbl_low_stock.setStyleSheet(f"font-size: 28px; font-weight: 800; color: {lc}; border: none;")

        cid = self.product_selector.currentData()
        self.product_selector.blockSignals(True)
        self.product_selector.clear()
        self.product_selector.addItem("Seleccione un producto...", None)
        for name, pid in data["products"]:
            self.product_selector.addItem(name, pid)
        if cid:
            idx = self.product_selector.findData(cid)
            if idx >= 0:
                self.product_selector.setCurrentIndex(idx)
        self.product_selector.blockSignals(False)
        self._update_product_stats()


    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.resize_skeleton()
        if hasattr(self, "_overlay") and self._overlay.isVisible():
            self._overlay.setGeometry(self.rect())

