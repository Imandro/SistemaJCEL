import sys
import os
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
    QPushButton, QLabel, QStackedWidget, QLineEdit, QMessageBox, QFrame,
    QTabWidget, QTextEdit, QScrollArea,
)
from PySide6.QtCore import Qt, QTimer, QObject, Signal, QSize
from app.utils.i18n import t
from app.core.security import save_neon_url, load_neon_url, advanced_password_configured, verify_advanced_password
from app.core.config import settings
from app.ui.views.dashboard_view import DashboardView
from app.ui.views.products_view import ProductsView
from app.ui.views.orders_view import OrdersView
from app.ui.views.sales_view import SalesView
from app.ui.views.cellphone_sales_view import CellphoneSalesView
from app.ui.views.stats_view import StatsView
from app.sync.scheduler import perform_sync
from app.ui.loading import BackgroundLoader
from app.ui.toast import show_toast
from app.core import database
from app.ui.styles import JCEL_STYLESHEET
from app.utils.currency import currency_manager
from PySide6.QtWidgets import QComboBox
from app.ui.no_wheel_spinbox import NoWheelDoubleSpinBox
from app.ui.animated_nav import AnimatedNavButton
from app.ui.sidebar_icons import nav_icon
from app.ui.skeleton import SkeletonViewMixin
from app.utils.paths import get_base_path
from app.services.offline_policy import get_status as get_offline_status



class SettingsWidget(SkeletonViewMixin, QWidget):
    SKELETON_KIND = "settings"

    def __init__(self, current_user=None):
        super().__init__()
        self.current_user = current_user
        self.on_saved = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        from PySide6.QtWidgets import QScrollArea, QInputDialog, QGroupBox, QFormLayout, QCheckBox
        from PySide6.QtCore import QSettings
        from PySide6.QtGui import QPixmap, QIcon
        from app.models.user import User
        from app.core.database import LocalSessionLocal
        from app.core.security import get_password_hash
        import shutil
        import os
        from pathlib import Path
        
        # Load local QSettings
        self.qsettings = QSettings(settings.APP_NAME, "Settings")
        
        # Main Scroll Area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background-color: #f8fafc; }")
        
        container = QWidget()
        container.setStyleSheet("background-color: #f8fafc;")
        scroll_layout = QVBoxLayout(container)
        scroll_layout.setContentsMargins(28, 24, 28, 24)
        scroll_layout.setSpacing(16)
        
        # 1. Title
        title = QLabel("Configuración General")
        title.setStyleSheet("font-size: 24px; font-weight: 900; color: #0f172a; margin-bottom: 2px;")
        scroll_layout.addWidget(title)
        
        subtitle = QLabel("Personaliza tu perfil y la identidad de tu negocio")
        subtitle.setStyleSheet("font-size: 13px; color: #64748b; margin-bottom: 4px;")
        scroll_layout.addWidget(subtitle)

        # 2. Personal Profile Group (Moved to top)
        if self.current_user:
            profile_group = QGroupBox(" Mi Perfil (" + (self.current_user.username) + ")")
            profile_group.setStyleSheet("QGroupBox { font-size: 14px; font-weight: 800; color: #2563eb; border: 1px solid #e2e8f0; border-radius: 10px; margin-top: 14px; padding-top: 20px; background-color: #ffffff; } QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 8px; background-color: #ffffff; }")
            profile_layout = QFormLayout(profile_group)
            profile_layout.setContentsMargins(16, 18, 16, 16)
            profile_layout.setSpacing(10)

            self.full_name_input = QLineEdit()
            self.full_name_input.setText(self.current_user.full_name or "")
            self.full_name_input.setPlaceholderText("Tu nombre completo")

            self.new_pass_input = QLineEdit()
            self.new_pass_input.setEchoMode(QLineEdit.Password)
            self.new_pass_input.setPlaceholderText("Dejar en blanco para no cambiar")
            
            pic_layout = QHBoxLayout()
            self.pic_preview = QLabel()
            self.pic_preview.setFixedSize(52, 52)
            self.pic_preview.setStyleSheet("border-radius: 26px; background-color: #f8fafc; border: 2px solid #cbd5e1;")
            self._update_pic_preview()
            
            self.btn_change_pic = QPushButton("Cambiar Foto")
            self.btn_change_pic.setStyleSheet("background-color: white; color: #1e293b; border: 1px solid #cbd5e1; padding: 6px 12px; font-size: 11px; border-radius: 6px;")
            self.btn_change_pic.clicked.connect(self.change_profile_pic)
            
            pic_layout.addWidget(self.pic_preview)
            pic_layout.addWidget(self.btn_change_pic)
            pic_layout.addStretch()

            profile_layout.addRow("Nombre Completo:", self.full_name_input)
            profile_layout.addRow("Nueva Contraseña:", self.new_pass_input)
            profile_layout.addRow("Foto de Perfil:", pic_layout)
            
            scroll_layout.addWidget(profile_group)

        # 3. Store settings
        store_group = QGroupBox(" Identidad del Negocio")
        store_group.setStyleSheet("QGroupBox { font-size: 14px; font-weight: 800; color: #2563eb; border: 1px solid #e2e8f0; border-radius: 10px; margin-top: 10px; padding-top: 20px; background-color: #ffffff; } QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 8px; background-color: #ffffff; }")
        store_layout = QFormLayout(store_group)
        store_layout.setContentsMargins(16, 18, 16, 16)
        store_layout.setSpacing(10)
        
        self.store_name_input = QLineEdit()
        self.store_name_input.setText(self.qsettings.value("store_name", "JCEL"))
        self.store_address_input = QLineEdit()
        self.store_address_input.setText(self.qsettings.value("store_address", "De la alcaldía municipal 1c al sur, Somoto 34000"))
        self.store_phone_input = QLineEdit()
        self.store_phone_input.setText(self.qsettings.value("store_phone", "8424 3312"))
        self.store_ruc_input = QLineEdit()
        self.store_ruc_input.setText(self.qsettings.value("store_ruc", "3213005790001C"))
        
        # Exchange Rate Setting
        from app.utils.currency import currency_manager
        self.exchange_rate_input = NoWheelDoubleSpinBox()
        self.exchange_rate_input.setRange(0.01, 1000.0)
        self.exchange_rate_input.setValue(currency_manager.exchange_rate)
        self.exchange_rate_input.setPrefix("1 USD = ")
        self.exchange_rate_input.setSuffix(" NIO")
        
        self.thermal_checkbox = QCheckBox("Impresión Térmica (Ticket 58/80mm)")
        self.thermal_checkbox.setStyleSheet("color: #1e293b; font-size: 13px; font-weight: bold;")
        self.thermal_checkbox.setChecked(self.qsettings.value("use_thermal_printer", False, type=bool))
        self.thermal_width_input = QComboBox()
        self.thermal_width_input.addItem("58 mm", 58)
        self.thermal_width_input.addItem("80 mm", 80)
        saved_width = self.qsettings.value("thermal_paper_width_mm", 58, type=int)
        thermal_idx = self.thermal_width_input.findData(saved_width)
        self.thermal_width_input.setCurrentIndex(thermal_idx if thermal_idx >= 0 else 0)
        self.thermal_width_input.setEnabled(self.thermal_checkbox.isChecked())
        self.thermal_checkbox.toggled.connect(self.thermal_width_input.setEnabled)

        self.receipt_footer_input = QLineEdit()
        self.receipt_footer_input.setMaxLength(120)
        self.receipt_footer_input.setText(
            self.qsettings.value("receipt_footer_note", "Gracias por preferirnos")
        )
        self.receipt_footer_input.setPlaceholderText("Mensaje al pie del recibo")

        # Impresión: impresora por defecto / copias / modo
        from PySide6.QtPrintSupport import QPrinterInfo
        from PySide6.QtWidgets import QSpinBox

        self.default_printer_input = QComboBox()
        self.default_printer_input.addItem("Predeterminada del sistema", "")
        for printer_name in sorted({p.printerName() for p in QPrinterInfo.availablePrinters()}):
            self.default_printer_input.addItem(printer_name, printer_name)
        saved_printer = str(self.qsettings.value("default_printer_name", "") or "")
        idx = self.default_printer_input.findData(saved_printer)
        if idx < 0 and saved_printer:
            self.default_printer_input.addItem(saved_printer, saved_printer)
            idx = self.default_printer_input.findData(saved_printer)
        self.default_printer_input.setCurrentIndex(max(0, idx))

        self.print_copies_input = QSpinBox()
        self.print_copies_input.setRange(1, 20)
        try:
            saved_copies = int(self.qsettings.value("print_copies", 1))
        except (TypeError, ValueError):
            saved_copies = 1
        self.print_copies_input.setValue(max(1, min(saved_copies, 20)))

        self.print_dialog_checkbox = QCheckBox("Mostrar diálogo al usar Impresión directa")
        self.print_dialog_checkbox.setStyleSheet("color: #1e293b; font-size: 13px; font-weight: bold;")
        self.print_dialog_checkbox.setChecked(self.qsettings.value("print_use_dialog", False, type=bool))

        store_layout.addRow("Nombre del Negocio:", self.store_name_input)
        store_layout.addRow("Dirección:", self.store_address_input)
        store_layout.addRow("Teléfono:", self.store_phone_input)
        store_layout.addRow("RUC / TUC:", self.store_ruc_input)
        store_layout.addRow("Tasa de Cambio:", self.exchange_rate_input)
        store_layout.addRow("", self.thermal_checkbox)
        store_layout.addRow("Ancho ticket térmico:", self.thermal_width_input)
        store_layout.addRow("Nota al pie del recibo:", self.receipt_footer_input)
        store_layout.addRow("Impresora predeterminada:", self.default_printer_input)
        store_layout.addRow("Copias por impresión:", self.print_copies_input)
        store_layout.addRow("", self.print_dialog_checkbox)
        scroll_layout.addWidget(store_group)

        # 4. Employee Management Group (Admin only)
        if self.current_user and hasattr(self.current_user, 'role') and self.current_user.role == "admin":
            emp_group = QGroupBox(" Gestión de Empleados")
            emp_group.setStyleSheet("QGroupBox { font-size: 15px; font-weight: 800; color: #10b981; border: 1px solid #e2e8f0; border-radius: 12px; margin-top: 10px; padding-top: 25px; background-color: #f8fafc; } QGroupBox::title { subcontrol-origin: margin; left: 15px; padding: 0 10px; background-color: #f8fafc; }")
            emp_layout = QVBoxLayout(emp_group)
            emp_layout.setContentsMargins(20, 25, 20, 20)
            
            btn_manage_emp = QPushButton(" Gestionar Personal, Traslados y Roles")
            btn_manage_emp.setStyleSheet("background-color: white; color: #1e293b; border: 1px solid #cbd5e1; padding: 12px; border-radius: 8px; font-weight: bold;")
            btn_manage_emp.clicked.connect(self.open_employee_manager)
            emp_layout.addWidget(btn_manage_emp)
            
            scroll_layout.addWidget(emp_group)

        # 5. Action Buttons
        btns_layout = QHBoxLayout()
        save_btn = QPushButton(" Guardar Cambios")
        save_btn.setStyleSheet("background-color: #2563eb; color: white; border-radius: 8px; padding: 15px; font-size: 15px; font-weight: 800;")
        save_btn.clicked.connect(self.save_settings)
        btns_layout.addWidget(save_btn)
        scroll_layout.addLayout(btns_layout)

        # 5. Advanced / Developer Section
        scroll_layout.addSpacing(30)
        divider = QFrame()
        divider.setFrameShape(QFrame.HLine)
        divider.setStyleSheet("color: #e2e8f0;")
        scroll_layout.addWidget(divider)
        
        adv_btn_layout = QHBoxLayout()
        self.btn_unlock_adv = QPushButton("Acceder a Configuración Avanzada")
        self.btn_unlock_adv.setStyleSheet("background-color: transparent; color: #64748b; border: 1px dashed #cbd5e1; padding: 10px; font-size: 12px; font-weight: normal;")
        self.btn_unlock_adv.clicked.connect(self.unlock_advanced)
        adv_btn_layout.addStretch()
        adv_btn_layout.addWidget(self.btn_unlock_adv)
        adv_btn_layout.addStretch()
        scroll_layout.addLayout(adv_btn_layout)

        # DB Settings Group (Hidden by default)
        self.db_group = QGroupBox(" Configuración del Servidor (Avanzado)")
        self.db_group.setStyleSheet("QGroupBox { font-size: 14px; font-weight: bold; color: #dc2626; border: 2px solid #fecaca; border-radius: 12px; margin-top: 10px; padding-top: 25px; background-color: #fffafb; } QGroupBox::title { subcontrol-origin: margin; left: 15px; padding: 0 10px; background-color: #fffafb; }")
        db_layout = QVBoxLayout(self.db_group)
        db_layout.setContentsMargins(20, 25, 20, 20)
        
        db_layout.addWidget(QLabel("URL de Conexión (Neon Database):"))
        self.url_input = QLineEdit()
        self.url_input.setEchoMode(QLineEdit.PasswordEchoOnEdit)
        self.url_input.setPlaceholderText("postgresql://user:password@host/dbname")
        self.url_input.setText(load_neon_url())
        db_layout.addWidget(self.url_input)
        
        self.btn_save_db = QPushButton(" Guardar y Conectar Base de Datos")
        self.btn_save_db.setStyleSheet("background-color: #dc2626; color: white; border-radius: 8px; padding: 10px; font-weight: bold; margin-top: 5px;")
        self.btn_save_db.clicked.connect(self.save_db_only)
        db_layout.addWidget(self.btn_save_db)
        
        warning_lbl = QLabel(" ATENCIÓN: No modifique esta URL a menos que sea el administrador del sistema.")
        warning_lbl.setStyleSheet("color: #dc2626; font-size: 11px; font-weight: bold; margin-top: 5px;")
        db_layout.addWidget(warning_lbl)
        
        self.db_group.hide()
        scroll_layout.addWidget(self.db_group)

        scroll_layout.addStretch()
        
        scroll.setWidget(container)
        layout.addWidget(scroll)
        self._init_skeleton()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.resize_skeleton()

    def open_employee_manager(self):
        from app.ui.employee_dialog import EmployeeManagerDialog
        dlg = EmployeeManagerDialog(self)
        dlg.exec()
        
    def unlock_advanced(self):
        from PySide6.QtWidgets import QInputDialog, QLineEdit

        if not advanced_password_configured():
            QMessageBox.warning(
                self,
                "Clave no configurada",
                "No hay una clave avanzada configurada.\n\n"
                "Defina ADVANCED_PASSWORD en el archivo .env del sistema y reinicie la aplicación.",
            )
            return

        password, ok = QInputDialog.getText(
            self, "Acceso Restringido", 
            "Introduzca la clave de programador para desbloquear:\n\nSoporte: +505 8545 0738",
            echo=QLineEdit.Password
        )
        
        if ok and verify_advanced_password(password):
            self.db_group.show()
            self.btn_unlock_adv.hide()
            QMessageBox.information(self, "Desbloqueado", "Configuración de servidor habilitada únicamente para esta sesión.")
        elif ok:
            QMessageBox.critical(self, "Acceso Denegado", "Contraseña incorrecta.\nContacte al programador: +505 8545 0738")

    def _update_pic_preview(self):
        from PySide6.QtGui import QPixmap
        import os
        if self.current_user and self.current_user.profile_picture and os.path.exists(self.current_user.profile_picture):
            pixmap = QPixmap(self.current_user.profile_picture)
            self.pic_preview.setPixmap(pixmap.scaled(52, 52, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation))
        else:
            self.pic_preview.setText("")
            self.pic_preview.setAlignment(Qt.AlignCenter)

    def change_profile_pic(self):
        from PySide6.QtWidgets import QFileDialog
        import shutil
        import os
        from pathlib import Path
        
        file_path, _ = QFileDialog.getOpenFileName(self, "Seleccionar Foto", "", "Images (*.png *.jpg *.jpeg)")
        if file_path:
            # Save to assets/profiles/
            target_dir = Path("app/assets/profiles")
            target_dir.mkdir(parents=True, exist_ok=True)
            
            ext = os.path.splitext(file_path)[1]
            new_filename = f"{self.current_user.id}{ext}"
            target_path = target_dir / new_filename
            
            try:
                shutil.copy(file_path, target_path)
                self.new_pic_path = str(target_path)
                
                # Update preview
                from PySide6.QtGui import QPixmap
                pixmap = QPixmap(self.new_pic_path)
                self.pic_preview.setPixmap(pixmap.scaled(52, 52, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation))
                self.pic_preview.setText("")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"No se pudo guardar la imagen: {e}")

    def save_db_only(self):
        url = self.url_input.text().strip()
        if not url:
            QMessageBox.warning(self, "Error", "La URL de la base de datos no puede estar vacía.")
            return
            
        try:
            from app.core.security import save_neon_url
            save_neon_url(url)
            
            # Simple connection test
            from sqlalchemy import text
            from app.core.database import neon_engine
            if neon_engine:
                with neon_engine.connect() as conn:
                    conn.execute(text("SELECT 1"))
                show_toast(self, "URL guardada y conexión establecida correctamente.")
            else:
                QMessageBox.warning(self, "Advertencia", "URL Guardada, pero no se pudo inicializar el motor.")
        except Exception as e:
            QMessageBox.critical(self, "Error de Conexión", f"URL guardada, pero la conexión falló:\n{e}")

    def save_settings(self):
        # 1. Save DB URL (Still here for fallback, but main is the dedicated button)
        url = self.url_input.text().strip()
        if url: # Only save if not empty
            save_neon_url(url)
            
        # 2. Save Store Profile
        self.qsettings.setValue("store_name", self.store_name_input.text().strip())
        self.qsettings.setValue("store_address", self.store_address_input.text().strip())
        self.qsettings.setValue("store_phone", self.store_phone_input.text().strip())
        self.qsettings.setValue("store_ruc", self.store_ruc_input.text().strip())
        self.qsettings.setValue("use_thermal_printer", self.thermal_checkbox.isChecked())
        self.qsettings.setValue("thermal_paper_width_mm", int(self.thermal_width_input.currentData()))
        self.qsettings.setValue(
            "receipt_footer_note",
            (self.receipt_footer_input.text().strip() or "Gracias por preferirnos"),
        )
        self.qsettings.setValue("default_printer_name", str(self.default_printer_input.currentData() or ""))
        self.qsettings.setValue("print_copies", int(self.print_copies_input.value()))
        self.qsettings.setValue("print_use_dialog", self.print_dialog_checkbox.isChecked())
        
        # 2.1 Update Global Currency Manager
        from app.utils.currency import currency_manager
        currency_manager.update_exchange_rate(self.exchange_rate_input.value())
        
        # 3. Save User Profile
        if self.current_user:
            from app.core.database import LocalSessionLocal
            from app.models.user import User
            from app.core.security import get_password_hash
            
            db = LocalSessionLocal()
            try:
                user = db.query(User).filter(User.id == self.current_user.id).first()
                if user:
                    user.full_name = self.full_name_input.text().strip()
                    
                    new_pass = self.new_pass_input.text().strip()
                    if new_pass:
                        user.hashed_password = get_password_hash(new_pass)
                    
                    if hasattr(self, 'new_pic_path'):
                        user.profile_picture = self.new_pic_path
                        self.current_user.profile_picture = self.new_pic_path # Sync local object
                        
                    db.commit()
                    # Refresh local object
                    self.current_user.full_name = user.full_name
                else:
                    QMessageBox.warning(self, "Error", "Usuario no encontrado en la base de datos.")
            except Exception as e:
                db.rollback()
                QMessageBox.critical(self, "Error", f"Error al guardar perfil: {e}")
            finally:
                db.close()

        if self.on_saved:
            self.on_saved()

        show_toast(self, "Configuración y perfil actualizados.")
        # Trigger sidebar refresh? MainWindow usually does that on navigation or can be connected

from PySide6.QtWidgets import QDialog

class TutorialDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Guía rápida del sistema")
        self.resize(760, 560)
        self.setStyleSheet("""
            QDialog { background-color: #f8fafc; }
            QTabWidget::pane { border: 1px solid #e2e8f0; border-radius: 12px; background: white; top: -1px; }
            QTabBar { background: transparent; }
            QTabBar::tab {
                background: #f1f5f9;
                color: #475569;
                padding: 10px 18px;
                border-radius: 8px;
                margin-right: 6px;
                margin-bottom: 8px;
                font-weight: 700;
                min-width: 88px;
            }
            QTabBar::tab:hover { background: #e2e8f0; color: #1e293b; }
            QTabBar::tab:selected { background: #2563eb; color: white; }
            QTextEdit { border: none; background: white; color: #1e293b; font-size: 14px; padding: 18px; }
            QPushButton {
                background: #2563eb; color: white; border: none; border-radius: 8px;
                padding: 10px 18px; font-weight: 700;
            }
            QPushButton:hover { background: #1d4ed8; }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)

        tabs = QTabWidget()
        pages = {
            "Inicio": "Bienvenido al Sistema Dashboard. Usa el menú lateral para cambiar de módulo. "
                      "El filtro de sucursal (solo administradores) permite ver una tienda o todas.",
            "Panel de Control": "Vista general del negocio. Elige el período en la parte superior "
                                "(Hoy, Esta semana, Este mes, Este trimestre o Este año). Las tarjetas muestran "
                                "ingresos cobrados, órdenes registradas, artículos vendidos y promedio por venta, "
                                "con su comparación frente al período anterior. La franja 'Requiere atención' resume "
                                "stock bajo, reparaciones activas y equipos listos para entregar. Abajo verás la "
                                "evolución de los ingresos, el reparto por tipo de operación y los últimos movimientos.",
            "Inventario": "Administra productos. Usa '+ Añadir al Inventario' para uno, '+ Lote' para varios y '+ Stock' "
                          "para sumar unidades. Puedes buscar por nombre, SKU, código o IMEI. Selecciona varias filas "
                          "para agregar stock masivo.",
            "Ventas de Equipos": "Registra ventas de celulares y accesorios. Selecciona productos, cantidades y método de pago. "
                                 "Genera factura automáticamente.",
            "Recargas": "Registra recargas telefónicas con operador, número y paquete. Se crea una orden completada.",
            "Taller": "Gestiona reparaciones. Crea orden de taller, registra falla, IMEI, accesorios, anticipo y fecha de entrega. "
                      "Cambia el estado desde la tabla de actividad.",
            "Estadísticas": "Consulta métricas detalladas por sucursal y período. Incluye márgenes, stock bajo y totales.",
            "Configuración": "Actualiza tu perfil, negocio, tasa de cambio, impresión térmica y conexión a Neon. "
                             "Solo administradores pueden gestionar empleados y cambiar de sucursal.",
        }
        for name, text in pages.items():
            editor = QTextEdit()
            editor.setReadOnly(True)
            editor.setPlainText(text)
            tabs.addTab(editor, name)

        layout.addWidget(tabs)

        close_btn = QPushButton("Entendido")
        close_btn.setStyleSheet("background-color: #2563eb; color: white; border-radius: 8px; padding: 10px 18px; font-weight: bold;")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignRight)

class MainWindow(QMainWindow):
    def __init__(self, current_user=None):
        super().__init__()
        self.current_user = current_user
        self.logged_out = False
        self._sync_worker = None
        self.setWindowTitle(t("app_title"))
        self.resize(1024, 768)
        
        # Set Window Icon
        from PySide6.QtGui import QIcon
        icon_path = os.path.join(get_base_path(), "app", "assets", "icon.ico")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))
        
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # Sidebar Container
        sidebar_container = QFrame()
        sidebar_container.setObjectName("Sidebar")
        sidebar_container.setFixedWidth(280)
        sidebar = QVBoxLayout(sidebar_container)
        sidebar.setContentsMargins(0, 14, 0, 0)
        sidebar.setSpacing(1)

        # Logo Area
        logo_layout = QHBoxLayout()
        logo_layout.setContentsMargins(24, 0, 24, 14)

        logo_lbl = QLabel()
        logo_lbl.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        from PySide6.QtGui import QPixmap
        logo_path = os.path.join(get_base_path(), "app", "assets", "logo.png")
        pixmap = QPixmap(logo_path)
        if not pixmap.isNull():
            logo_lbl.setPixmap(pixmap.scaled(200, 42, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            logo_lbl.setText("JCEL")
            logo_lbl.setStyleSheet("font-size:22px;font-weight:900;color:#3b82f6;letter-spacing:-0.5px;")

        logo_layout.addWidget(logo_lbl)
        logo_layout.addStretch()
        sidebar.addLayout(logo_layout)
        
        # Nav Buttons
        self.nav_buttons = []
        
        btn_dashboard = self.create_nav_button("Panel de Control", "dashboard")
        btn_dashboard.setToolTip("Resumen de ventas, taller y actividad reciente.")
        btn_products = self.create_nav_button("Inventario", "inventory")
        btn_products.setToolTip("Administra productos, stock y lotes.")
        btn_cellphones = self.create_nav_button("Ventas de Equipos", "cellphones")
        btn_cellphones.setToolTip("Registra ventas de equipos y accesorios.")
        btn_sales = self.create_nav_button("Venta de Recargas", "recharges")
        btn_sales.setToolTip("Registra recargas telefónicas.")
        btn_orders = self.create_nav_button("Taller Reparaciones", "repairs")
        btn_orders.setToolTip("Gestiona reparaciones y estados.")
        btn_stats = self.create_nav_button("Estadísticas", "stats")
        btn_stats.setToolTip("Consulta métricas y márgenes.")
        btn_settings = self.create_nav_button("Configuración", "settings")
        btn_settings.setToolTip("Perfil, negocio, moneda y conexión.")
        self.btn_sync = self.create_nav_button(t("sync_now"), "sync")
        self.btn_sync.setToolTip("")

        btn_help = self.create_nav_button("Ayuda / Guía", "help")
        btn_help.setToolTip("Explicación de cada función del sistema.")
        
        sidebar.addWidget(btn_dashboard)
        sidebar.addWidget(btn_products)
        sidebar.addWidget(btn_cellphones)
        sidebar.addWidget(btn_sales)
        sidebar.addWidget(btn_orders)
        sidebar.addWidget(btn_stats)
        sidebar.addSpacing(8)
        sidebar.addWidget(btn_settings)
        sidebar.addWidget(btn_help)
        sidebar.addWidget(self.btn_sync)
        
        sidebar.addStretch()
        
        self.status_label = QLabel(t("status_offline") if not settings.NEON_DATABASE_URL else t("status_online"))
        self.status_label.setStyleSheet(
            "color:#64748b;font-size:10px;font-weight:700;letter-spacing:0.3px;"
            "padding:6px 14px;border:1px solid #1e293b;border-radius:6px;"
            "background:#111c33;margin:0 12px 6px 12px;"
        )
        sidebar.addWidget(self.status_label)

        self._status_timer = QTimer(self)
        self._status_timer.setSingleShot(True)
        self._status_timer.timeout.connect(self._reset_status)
        self._offline_alert_shown = False
        self._offline_alert_level = 0  # 0=none, 1=12h warning, 2=48h block
        self._offline_timer = QTimer(self)
        self._offline_timer.setInterval(60 * 1000)
        self._offline_timer.timeout.connect(self._check_offline_policy)
        self._offline_timer.start()
        
        # User Profile Area
        self.profile_frame = QFrame()
        self.profile_frame.setObjectName("UserProfile")
        self.profile_frame.setMinimumHeight(50)
        self.profile_layout = QHBoxLayout(self.profile_frame)
        self.profile_layout.setContentsMargins(10, 5, 10, 5)
        self.profile_layout.setSpacing(8)

        self.avatar_lbl = QLabel()
        self.avatar_lbl.setFixedSize(32, 32)
        self.avatar_lbl.setAlignment(Qt.AlignCenter)
        self.avatar_lbl.setScaledContents(False)

        self.user_info_layout = QVBoxLayout()
        self.user_info_layout.setContentsMargins(0, 0, 0, 0)
        self.user_info_layout.setSpacing(1)

        from PySide6.QtWidgets import QSizePolicy

        self.user_name_lbl = QLabel()
        self.user_name_lbl.setStyleSheet("font-weight: bold; font-size: 13px; color: #f8fafc; background: transparent;")
        self.user_name_lbl.setWordWrap(False)
        self.user_name_lbl.setFixedHeight(18)
        self.user_name_lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)

        meta_row = QHBoxLayout()
        meta_row.setContentsMargins(0, 0, 0, 0)
        meta_row.setSpacing(4)

        self.user_role_lbl = QLabel()
        self.user_role_lbl.setStyleSheet("font-size: 10px; color: #94a3b8; font-weight: 700; background: transparent;")
        self.user_role_lbl.setWordWrap(False)
        self.user_role_lbl.setFixedHeight(14)
        self.user_role_lbl.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)

        self.user_meta_sep = QLabel("·")
        self.user_meta_sep.setStyleSheet("font-size: 10px; color: #64748b; font-weight: 700; background: transparent;")
        self.user_meta_sep.setFixedHeight(14)

        self.user_store_lbl = QLabel()
        self.user_store_lbl.setStyleSheet("font-size: 10px; color: #60a5fa; font-weight: 800; background: transparent;")
        self.user_store_lbl.setWordWrap(False)
        self.user_store_lbl.setFixedHeight(14)
        self.user_store_lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)

        meta_row.addWidget(self.user_role_lbl)
        meta_row.addWidget(self.user_meta_sep)
        meta_row.addWidget(self.user_store_lbl, 1)

        self.user_info_layout.addWidget(self.user_name_lbl)
        self.user_info_layout.addLayout(meta_row)

        self.profile_layout.addWidget(self.avatar_lbl, 0, Qt.AlignVCenter)
        self.profile_layout.addLayout(self.user_info_layout, 1)
        
        # --- Global Store Filter (Admin Only) ---
        self.global_store_filter = None
        is_admin = self.current_user and hasattr(self.current_user, 'role') and self.current_user.role == "admin"
        if is_admin:
            store_container = QFrame()
            store_container.setObjectName("SidebarStoreSection")
            store_lay = QHBoxLayout(store_container)
            store_lay.setContentsMargins(14, 4, 14, 4)
            store_lay.setSpacing(8)

            store_lbl = QLabel("SUCURSAL")
            store_lbl.setStyleSheet("font-size: 9px; color: #64748b; font-weight: 800; letter-spacing: 0.5px;")

            self.global_store_filter = QComboBox()
            self.global_store_filter.setObjectName("SidebarStoreCombo")
            self.global_store_filter.addItems(["Todas", "JCEL", "JCEL 2", "JCEL 3"])
            self.global_store_filter.setMinimumWidth(112)
            self.global_store_filter.currentTextChanged.connect(self.on_global_store_changed)

            store_lay.addWidget(store_lbl, 0, Qt.AlignVCenter)
            store_lay.addWidget(self.global_store_filter, 1)
            sidebar.addWidget(store_container)

        sidebar.addWidget(self.profile_frame)
        self.update_sidebar_profile()
        
        # Currency Toggle
        currency_frame = QFrame()
        currency_frame.setObjectName("SidebarFooterCurrency")
        currency_layout = QHBoxLayout(currency_frame)
        currency_layout.setContentsMargins(14, 4, 14, 4)
        currency_layout.setSpacing(8)

        lbl_curr = QLabel("MONEDA")
        lbl_curr.setStyleSheet("font-size: 9px; color: #64748b; font-weight: 800; letter-spacing: 0.5px;")
        
        self.combo_currency = QComboBox()
        self.combo_currency.setObjectName("SidebarCurrencyCombo")
        self.combo_currency.addItems(["USD ($)", "NIO (C$)"])
        self.combo_currency.setMinimumWidth(112)
        self.combo_currency.currentIndexChanged.connect(self.change_currency)
        
        currency_layout.addWidget(lbl_curr)
        currency_layout.addWidget(self.combo_currency)
        currency_layout.addStretch()
        
        sidebar.addWidget(currency_frame)

        # Session actions
        session_frame = QFrame()
        session_layout = QHBoxLayout(session_frame)
        session_layout.setContentsMargins(14, 4, 14, 6)
        session_layout.setSpacing(8)

        from PySide6.QtWidgets import QSizePolicy

        self.btn_logout = QPushButton("Cerrar sesión")
        self.btn_logout.setIcon(nav_icon("logout"))
        self.btn_logout.setCursor(Qt.PointingHandCursor)
        self.btn_logout.setToolTip("Cierra la sesión actual y vuelve al inicio.")
        self.btn_logout.setMinimumHeight(30)
        self.btn_logout.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.btn_logout.setStyleSheet(
            "QPushButton{background-color:#1e293b;color:#cbd5e1;border:1px solid #334155;"
            "border-radius:7px;padding:5px 8px;font-size:10px;font-weight:bold;"
            "text-align:left;}"
            "QPushButton:hover{background-color:#334155;color:#f8fafc;}"
        )
        self.btn_logout.clicked.connect(self.logout)

        self.btn_exit = QPushButton("Salir")
        self.btn_exit.setIcon(nav_icon("exit"))
        self.btn_exit.setCursor(Qt.PointingHandCursor)
        self.btn_exit.setToolTip("Cierra el sistema por completo.")
        self.btn_exit.setMinimumHeight(30)
        self.btn_exit.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.btn_exit.setStyleSheet(
            "QPushButton{background-color:#7f1d1d;color:#fee2e2;border:1px solid #991b1b;"
            "border-radius:7px;padding:5px 8px;font-size:10px;font-weight:bold;"
            "text-align:left;}"
            "QPushButton:hover{background-color:#991b1b;}"
        )
        self.btn_exit.clicked.connect(self.close)

        session_layout.addWidget(self.btn_logout, 1)
        session_layout.addWidget(self.btn_exit, 1)
        sidebar.addWidget(session_frame)

        # Lista desplegable opaca y coherente con el QSS (evita popup “cristal” en Windows)
        from PySide6.QtWidgets import QStyleFactory
        _sidebar_combo_style = QStyleFactory.create("Fusion")
        if _sidebar_combo_style:
            self.combo_currency.setStyle(_sidebar_combo_style)
            if self.global_store_filter:
                self.global_store_filter.setStyle(_sidebar_combo_style)
        
        # Main content area
        from PySide6.QtWidgets import QSizePolicy
        self.stack = ContentStack()
        self.stack.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.stack.setMinimumWidth(0)

        # Overlay de transición: se anima a él, nunca al widget destino
        # (QGraphicsOpacityEffect en el dashboard cambiaba su sizeHint).
        self._nav_overlay = QWidget(self.stack)
        self._nav_overlay.setObjectName("NavTransition")
        self._nav_overlay.setStyleSheet("background:#f8fafc;")
        self._nav_overlay.hide()
        self._nav_anim = None
        
        # Passing user to views that need it
        self.dashboard_view = DashboardView(current_user=self.current_user)
        self.products_view = ProductsView(current_user=self.current_user)
        self.cellphones_view = CellphoneSalesView(current_user=self.current_user)
        self.sales_view = SalesView(current_user=self.current_user)
        self.orders_view = OrdersView(current_user=self.current_user)
        self.stats_view = StatsView(current_user=self.current_user)
        self.settings_view = SettingsWidget(current_user=self.current_user)
        self.settings_view.on_saved = self.refresh_user_data
        
        self.stack.addWidget(self.dashboard_view) # Index 0
        self.stack.addWidget(self.products_view)  # Index 1: Products
        self.stack.addWidget(self.cellphones_view)# Index 2: Cellphones
        self.stack.addWidget(self.sales_view)     # Index 3: Sales
        self.stack.addWidget(self.orders_view)    # Index 4: Orders
        self.stack.addWidget(self.stats_view)     # Index 5: Stats
        self.stack.addWidget(self.settings_view)  # Index 6

        QTimer.singleShot(250, self._check_offline_policy)
        
        
        main_layout.addWidget(sidebar_container)
        main_layout.addWidget(self.stack)
        
        # Connect navigation
        btn_dashboard.clicked.connect(lambda: self.navigate(0, btn_dashboard))
        btn_products.clicked.connect(lambda: self.navigate(1, btn_products))
        btn_cellphones.clicked.connect(lambda: self.navigate(2, btn_cellphones))
        btn_sales.clicked.connect(lambda: self.navigate(3, btn_sales))
        btn_orders.clicked.connect(lambda: self.navigate(4, btn_orders))
        btn_stats.clicked.connect(lambda: self.navigate(5, btn_stats))
        btn_settings.clicked.connect(lambda: self.navigate(6, btn_settings))
        btn_help.clicked.connect(self._open_help)
        self.btn_sync.clicked.connect(self.manual_sync)
        
        # Default state
        btn_dashboard.setChecked(True)

    def update_sidebar_profile(self):
        if not self.current_user:
            return

        self._sidebar_name_full = self.current_user.full_name or self.current_user.username
        self._sidebar_role_full = self.current_user.role.upper() if hasattr(self.current_user, 'role') else "USUARIO"
        store = getattr(self.current_user, 'store_id', 'Principal') or "Principal"
        self._sidebar_store_full = str(store)
        self._refresh_sidebar_elided_labels()

        # Avatar: escalar dentro del círculo sin desbordar.
        import os
        from PySide6.QtGui import QPixmap, QPainter, QPainterPath, QColor
        from PySide6.QtCore import QRectF
        path = self.current_user.profile_picture
        if path and os.path.exists(path):
            src = QPixmap(path)
            if not src.isNull():
                size = 36
                canvas = QPixmap(size, size)
                canvas.fill(Qt.transparent)
                scaled = src.scaled(size, size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                x = (scaled.width() - size) // 2
                y = (scaled.height() - size) // 2
                painter = QPainter(canvas)
                painter.setRenderHint(QPainter.Antialiasing)
                clip = QPainterPath()
                clip.addEllipse(QRectF(0, 0, size, size))
                painter.setClipPath(clip)
                painter.drawPixmap(-x, -y, scaled)
                painter.setClipping(False)
                painter.setPen(QColor("#3b82f6"))
                painter.drawEllipse(0, 0, size - 1, size - 1)
                painter.end()
                self.avatar_lbl.setPixmap(canvas)
                self.avatar_lbl.setText("")
                self.avatar_lbl.setStyleSheet("border: none; background: transparent;")
                return
        initials = (self.current_user.full_name or self.current_user.username or "?")[0].upper()
        self.avatar_lbl.setPixmap(QPixmap())
        self.avatar_lbl.setText(initials)
        self.avatar_lbl.setAlignment(Qt.AlignCenter)
        self.avatar_lbl.setStyleSheet(
            "background-color: #dbeafe; color: #1e3a8a; border-radius: 18px; "
            "font-weight: bold; font-size: 14px; border: 2px solid #bfdbfe;"
        )

    def _refresh_sidebar_elided_labels(self):
        name = getattr(self, "_sidebar_name_full", "")
        role = getattr(self, "_sidebar_role_full", "")
        store = getattr(self, "_sidebar_store_full", "")
        available = max(120, self.profile_frame.width() - 90) if self.profile_frame.width() > 0 else 170
        self._set_elided_text(self.user_name_lbl, name, available)
        # Rol completo (corto), tienda se elide con el espacio restante.
        self.user_role_lbl.setText(role)
        role_w = self.user_role_lbl.fontMetrics().horizontalAdvance(role)
        sep_w = self.user_meta_sep.fontMetrics().horizontalAdvance(" · ")
        store_w = max(40, available - role_w - sep_w)
        self._set_elided_text(self.user_store_lbl, store, store_w)

    def _set_elided_text(self, label, text, width):
        shown = label.fontMetrics().elidedText(text or "", Qt.TextElideMode.ElideRight, width)
        label.setText(shown)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "user_name_lbl"):
            self._refresh_sidebar_elided_labels()
        if getattr(self, "_nav_overlay", None) is not None and self._nav_overlay.isVisible():
            self._nav_overlay.setGeometry(self.stack.rect())

    def create_nav_button(self, text, icon_kind=None):
        if icon_kind:
            btn = AnimatedNavButton(text, icon_kind)
        else:
            btn = QPushButton(text)
            btn.setCheckable(True)
            btn.setAutoExclusive(True)
        self.nav_buttons.append(btn)
        return btn

    def change_currency(self, index):
        currency_manager.set_currency("USD" if index == 0 else "NIO")
        # Refresh current view
        self.navigate(self.stack.currentIndex(), force_refresh=True)

    def manual_sync(self):
        if not settings.NEON_DATABASE_URL or not database.NeonSessionLocal:
            QMessageBox.warning(self, "No Configurado", "Configure la URL de Neon en Configuración para sincronizar.")
            return

        if self._sync_worker is not None and self._sync_worker.isRunning():
            return

        self.btn_sync.setEnabled(False)
        self.btn_sync.setText(t("status_syncing"))
        self._set_status("Sincronizando datos...", auto_reset=False)

        # Skeleton en la vista actual: datos locales se están actualizando.
        current = self.stack.currentWidget()
        if hasattr(current, "show_skeleton"):
            current.show_skeleton("Sincronizando datos locales...", force=True)

        self._sync_worker = BackgroundLoader(perform_sync)
        self._sync_worker.loaded.connect(self._on_sync_finished)
        self._sync_worker.start()

    def _on_sync_finished(self, result):
        self.btn_sync.setEnabled(True)
        self.btn_sync.setText(t("sync_now"))
        current = self.stack.currentWidget()
        if hasattr(current, "hide_skeleton"):
            current.hide_skeleton(min_ms=300)
        if isinstance(result, Exception):
            self._set_status("Error de sincronización")
            QMessageBox.critical(self, "Error", f"Error durante sincronización: {result}")
        else:
            self._offline_alert_shown = False
            self._offline_alert_level = 0
            self._reset_status()
            self._check_offline_policy()
            show_toast(self, "Sincronización completada exitosamente.")
            self.navigate(self.stack.currentIndex(), force_refresh=True)

    logout_requested = Signal()

    def logout(self):
        """Pide al controlador que muestre el login sin cerrar la aplicación."""
        self.logged_out = True
        self.logout_requested.emit()
        self.hide()

    def closeEvent(self, event):
        if not self.logged_out:
            reply = QMessageBox.question(
                self,
                "Salir del sistema",
                "¿Deseas salir del sistema?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if reply != QMessageBox.Yes:
                event.ignore()
                return
        event.accept()

    def _open_help(self):
        TutorialDialog(self).exec()

    def _set_status(self, text, auto_reset=True):
        self.status_label.setText(text)
        if auto_reset:
            self._status_timer.start(1200)
        else:
            self._status_timer.stop()

    def _reset_status(self):
        self.status_label.setText(t("status_offline") if not settings.NEON_DATABASE_URL else t("status_online"))

    def _check_offline_policy(self):
        status = get_offline_status()
        if not status.get("configured"):
            return
        hours = status.get("offline_hours", 0.0)
        locked = bool(status.get("blocked"))
        products = getattr(self, "products_view", None)
        if products:
            for name in ("btn_add", "btn_batch", "btn_import", "btn_devices", "btn_edit", "btn_stock", "btn_bulk", "btn_archive", "btn_activate", "btn_delete"):
                button = getattr(products, name, None)
                if button is not None:
                    button.setEnabled(not locked)
        for view_name, button_name in (("cellphones_view", "btn_pos"), ("sales_view", "btn_pos"), ("orders_view", "btn_add")):
            button = getattr(getattr(self, view_name, None), button_name, None)
            if button is not None:
                button.setEnabled(not locked)
        if status.get("blocked"):
            self.status_label.setText("Operación bloqueada · conecte internet")
            self.status_label.setStyleSheet(
                "color:#fecaca;font-size:10px;font-weight:800;padding:6px 14px;"
                "border:1px solid #991b1b;border-radius:6px;background:#450a0a;margin:0 12px 6px 12px;"
            )
            if self._offline_alert_level < 2:
                self._offline_alert_level = 2
                self._offline_alert_shown = True
                QMessageBox.critical(
                    self,
                    "Conexión requerida",
                    "Han pasado más de 48 horas sin sincronizar.\n\nConecte internet y pulse 'Sincronizar' para continuar con ventas y cambios.",
                )
        elif status.get("warning"):
            self.status_label.setText(f"Alerta: {hours:.1f} h sin sincronizar")
            self.status_label.setStyleSheet(
                "color:#fde68a;font-size:10px;font-weight:800;padding:6px 14px;"
                "border:1px solid #92400e;border-radius:6px;background:#451a03;margin:0 12px 6px 12px;"
            )
            if self._offline_alert_level < 1:
                self._offline_alert_level = 1
                self._offline_alert_shown = True
                QMessageBox.warning(
                    self,
                    "Sin conexión",
                    "Han pasado más de 12 horas sin conexión al servidor.\n\nConecte internet y sincronice para evitar el bloqueo a las 48 horas.",
                )

    def navigate(self, index, button=None, force_refresh=False):
        if index in (1, 2, 3, 4) and get_offline_status().get("blocked"):
            self._check_offline_policy()
            return
        if self.stack.currentIndex() == index and not force_refresh:
            if button: button.setChecked(True)
            return

        from PySide6.QtCore import QPropertyAnimation, QEasingCurve
        from PySide6.QtWidgets import QGraphicsOpacityEffect

        target_widget = self.stack.widget(index)

        # Transición sobre un overlay, sin tocar el sizeHint del dashboard.
        self._nav_overlay.setGeometry(self.stack.rect())
        self._nav_overlay.show()
        self._nav_overlay.raise_()
        effect = QGraphicsOpacityEffect(self._nav_overlay)
        self._nav_overlay.setGraphicsEffect(effect)

        self.stack.setCurrentIndex(index)

        self._nav_anim = QPropertyAnimation(effect, b"opacity")
        self._nav_anim.setDuration(220)
        self._nav_anim.setStartValue(1.0)
        self._nav_anim.setEndValue(0.0)
        self._nav_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._nav_anim.finished.connect(self._finish_nav_transition)
        self._nav_anim.start()

        if button:
            button.setChecked(True)

        # Primera visita a la pestaña: skeleton breve (datos locales)
        if not getattr(target_widget, "_nav_visited", False):
            target_widget._nav_visited = True
            if hasattr(target_widget, "show_skeleton"):
                target_widget.show_skeleton("Preparando módulo...", force=True)
                target_widget.hide_skeleton(min_ms=320)

        if hasattr(target_widget, "load_data"):
            self._set_status("Cargando módulo...")
            target_widget.load_data()

    def _finish_nav_transition(self):
        self._nav_overlay.hide()
        self._nav_overlay.setGraphicsEffect(None)
            
    def on_global_store_changed(self, store_id):
        """Global callback when the admin changes the active branch."""
        # Refresh current view
        current_view = self.stack.currentWidget()
        if hasattr(current_view, "load_data"):
            current_view.load_data()
        
        # Log or notify
        print(f"Global Store Context changed to: {store_id}")

    def refresh_user_data(self):
        """Called when user profile is updated in settings."""
        self.update_sidebar_profile()

class ContentStack(QStackedWidget):
    """Stack que no impone el ancho de la vista más ancha al layout."""

    def sizeHint(self):
        current = self.currentWidget()
        return current.sizeHint() if current else QSize(0, 0)

    def minimumSizeHint(self):
        return QSize(0, 0)


class SessionController(QObject):
    """Mantiene una sola QApplication. El login va directo; el skeleton vive en el dashboard."""

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.window = None
        self.login = None

    def start(self):
        from PySide6.QtCore import QTimer
        # Sin skeleton previo: el usuario ve el login inmediatamente.
        QTimer.singleShot(60, self.show_login)

    def show_login(self):
        from app.ui.login_dialog import LoginDialog
        from PySide6.QtWidgets import QDialog

        if self.window is not None:
            old = self.window
            self.window = None
            try:
                old.logout_requested.disconnect()
            except (RuntimeError, TypeError):
                pass
            old.hide()
            old.deleteLater()

        # Loop: contraseña incorrecta NO sale ni cierra; solo salida explícita.
        while True:
            self.login = LoginDialog()
            result = self.login.exec()

            if result == QDialog.Accepted:
                # Al autenticar se abre el dashboard; su skeleton interno cubre la carga.
                self.open_window(self.login.active_user)
                return

            if getattr(self.login, "_exit_requested", False):
                print("[session] salida explícita desde login")
                self.app.quit()
                return

            # Rechazo no explícito (ej. Esc/foco): volver a mostrar login, sin quit.
            print("[session] login rechazado sin salida explícita; reintentando")

    def open_window(self, user):
        from PySide6.QtCore import QTimer
        self.window = MainWindow(current_user=user)
        self.window.logout_requested.connect(self.on_logout)
        self.window.showMaximized()
        # El skeleton aparece cuando la ventana ya es visible, no durante su construcción.
        QTimer.singleShot(0, self.window.dashboard_view.start_initial_load)

    def on_logout(self):
        from PySide6.QtCore import QTimer
        # Cerrar sesión vuelve al login sin cerrar la aplicación.
        QTimer.singleShot(120, self.show_login)


def main():
    from app.core.database import local_engine, ensure_local_schema
    from app.models import Base

    Base.metadata.create_all(bind=local_engine)
    ensure_local_schema(local_engine)

    app = QApplication(sys.argv)
    app.setStyleSheet(JCEL_STYLESHEET)
    # No cerrar la app al cerrar la última ventana (login/dialogs).
    app.setQuitOnLastWindowClosed(False)

    icon_path = os.path.join(get_base_path(), "app", "assets", "icon.ico")
    if os.path.exists(icon_path):
        from PySide6.QtGui import QIcon
        app.setWindowIcon(QIcon(icon_path))

    controller = SessionController(app)
    # Evitar que el controller sea recolectado mientras la app corre.
    app._session_controller = controller
    controller.start()
    sys.exit(app.exec())
