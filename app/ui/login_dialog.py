from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, 
    QPushButton, QMessageBox, QFrame, QScrollArea, QStackedWidget, 
    QWidget, QGraphicsDropShadowEffect, QComboBox
)
from PySide6.QtCore import Qt, QSize, QPropertyAnimation, QEasingCurve, QTimer
from PySide6.QtGui import QPixmap, QIcon, QColor, QLinearGradient, QPalette, QBrush
from app.core.database import LocalSessionLocal
from app.models.user import User
from app.core.security import get_password_hash, password_needs_rehash, verify_password
import os
from app.utils.paths import get_base_path

# --- PREMIUM STYLES ---
GLASS_STYLE = """
    QFrame#GlassBox {
        background-color: rgba(255, 255, 255, 180);
        border: 1px solid rgba(255, 255, 255, 120);
        border-radius: 24px;
    }
    QLabel { color: #1e293b; background: transparent; }
    QLineEdit {
        background-color: rgba(255, 255, 255, 200);
        border: 1px solid #cbd5e1;
        border-radius: 12px;
        padding: 12px;
        color: #0f172a;
        font-size: 14px;
    }
    QLineEdit:focus {
        border: 2px solid #3b82f6;
        background-color: white;
    }
    QPushButton#PrimaryBtn {
        background-color: #2563eb;
        color: white;
        border-radius: 12px;
        padding: 14px;
        font-weight: bold;
        font-size: 15px;
    }
    QPushButton#PrimaryBtn:hover {
        background-color: #1d4ed8;
    }
    QPushButton#SecondaryBtn {
        background-color: transparent;
        color: #64748b;
        font-size: 13px;
        text-decoration: underline;
        border: none;
    }
    QComboBox {
        background-color: white;
        border: 1px solid #cbd5e1;
        border-radius: 12px;
        padding: 10px;
        font-size: 14px;
        color: #0f172a;
    }
    QComboBox QAbstractItemView {
        background-color: white;
        color: #0f172a;
        border: 1px solid #cbd5e1;
        selection-background-color: #2563eb;
        selection-color: white;
        outline: 0;
    }
"""

class UserCard(QFrame):
    def __init__(self, user, dialog, parent=None):
        super().__init__(parent)
        self.user = user
        self.dialog = dialog
        self.setFixedSize(140, 180)
        self.setCursor(Qt.PointingHandCursor)
        self.setObjectName("UserCard")
        
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(20)
        shadow.setXOffset(0)
        shadow.setYOffset(10)
        shadow.setColor(QColor(0, 0, 0, 20))
        self.setGraphicsEffect(shadow)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 20, 10, 20)
        layout.setSpacing(10)
        
        self.pic_label = QLabel()
        self.pic_label.setFixedSize(80, 80)
        
        if self.user.profile_picture and os.path.exists(self.user.profile_picture):
            pix = QPixmap(self.user.profile_picture)
        else:
            placeholder_path = os.path.join(get_base_path(), "app", "assets", "user_placeholder.png")
            pix = QPixmap(placeholder_path)
            
        if pix.isNull():
            self.pic_label.setText(self.user.full_name[0].upper() if self.user.full_name else "?")
            self.pic_label.setAlignment(Qt.AlignCenter)
            self.pic_label.setStyleSheet("border-radius: 40px; background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #3b82f6, stop:1 #2563eb); color: white; font-size: 30px; font-weight: bold;")
        else:
            self.pic_label.setPixmap(pix.scaled(80, 80, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation))
            self.pic_label.setStyleSheet("border-radius: 40px; border: 2px solid white;")

        layout.addWidget(self.pic_label, 0, Qt.AlignCenter)
        
        self.name_label = QLabel(self.user.full_name or self.user.username)
        self.name_label.setStyleSheet("font-size: 13px; font-weight: bold; color: #1e293b;")
        self.name_label.setAlignment(Qt.AlignCenter)
        self.name_label.setWordWrap(True)
        layout.addWidget(self.name_label)
        
        self.setStyleSheet("""
            #UserCard {
                background-color: rgba(255, 255, 255, 220);
                border: 1px solid rgba(255, 255, 255, 100);
                border-radius: 20px;
            }
            #UserCard:hover {
                background-color: white;
                border: 2px solid #3b82f6;
            }
        """)

    def mousePressEvent(self, event):
        self.dialog.on_user_selected(self.user)

class LoginDialog(QDialog):
    MAX_ATTEMPTS = 5
    COOLDOWN_SECONDS = 15

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Sistema JCEL - Acceso Premium")
        self.setFixedSize(900, 600)
        self.setWindowFlags(self.windowFlags() | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)

        self.active_user = None
        self.selected_user = None
        self.selected_store = "JCEL"
        self._drag_pos = None
        # Salida explícita: solo cerrar app si el usuario pulsa "Salir" o la X.
        self._exit_requested = False

        # Protección contra intentos repetidos: bloqueo temporal tras 5 fallos.
        self._failed_attempts = 0
        self._cooldown_remaining = 0
        self._cooldown_timer = QTimer(self)
        self._cooldown_timer.setInterval(1000)
        self._cooldown_timer.timeout.connect(self._tick_cooldown)

        # Content Layout
        content_layout = QVBoxLayout(self)
        content_layout.setContentsMargins(40, 40, 40, 40)
        
        # Glass Box
        self.glass_box = QFrame()
        self.glass_box.setObjectName("GlassBox")
        self.glass_box.setStyleSheet(GLASS_STYLE)
        content_layout.addWidget(self.glass_box)
        
        self.box_layout = QVBoxLayout(self.glass_box)
        self.box_layout.setContentsMargins(0, 0, 0, 0)
        
        # Close Button
        close_btn = QPushButton("✕", self.glass_box)
        close_btn.setFixedSize(30, 30)
        close_btn.move(830, 20)
        close_btn.setStyleSheet("color: #94a3b8; font-size: 18px; border: none; font-weight: bold;")
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setAutoDefault(False)
        close_btn.setDefault(False)
        close_btn.clicked.connect(self.request_exit)

        self.stack = QStackedWidget()
        self.box_layout.addWidget(self.stack)
        
        # Pages
        self._setup_store_page()
        self._setup_user_page()
        self._setup_pass_page()
        
        self.setStyleSheet(self.styleSheet() + GLASS_STYLE)

        # Ningún botón roba Enter; se gestiona a mano (returnPressed / clicks).
        for b in self.findChildren(QPushButton):
            b.setAutoDefault(False)
            b.setDefault(False)

    def paintEvent(self, event):
        # Draw background gradient for the whole screen (blurred look simulation)
        from PySide6.QtGui import QPainter
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        
        # Professional Gradient
        grad = QLinearGradient(0, 0, self.width(), self.height())
        grad.setColorAt(0, QColor("#eff6ff"))
        grad.setColorAt(1, QColor("#dbeafe"))
        painter.setBrush(QBrush(grad))
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(self.rect(), 30, 30)

    def _setup_store_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(40, 60, 40, 40)
        layout.setAlignment(Qt.AlignCenter)
        
        logo = QLabel()
        logo_path = os.path.join(get_base_path(), "app", "assets", "logo.png")
        pix = QPixmap(logo_path)
        if not pix.isNull():
            logo.setPixmap(pix.scaled(200, 80, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        layout.addWidget(logo, 0, Qt.AlignCenter)
        
        layout.addSpacing(30)
        
        title = QLabel("Bienvenido a JCEL")
        title.setStyleSheet("font-size: 28px; font-weight: 900; color: #0f172a;")
        layout.addWidget(title, 0, Qt.AlignCenter)
        
        subtitle = QLabel("Seleccione la sucursal para ingresar")
        subtitle.setStyleSheet("font-size: 14px; color: #64748b; margin-bottom: 20px;")
        layout.addWidget(subtitle, 0, Qt.AlignCenter)
        
        self.store_combo = QComboBox()
        self.store_combo.addItems(["JCEL", "JCEL 2", "JCEL 3"])
        self.store_combo.setFixedWidth(300)
        # Popup opaco y legible en Windows (evita lista blanca sin texto)
        from PySide6.QtWidgets import QStyleFactory
        _fusion = QStyleFactory.create("Fusion")
        if _fusion:
            self.store_combo.setStyle(_fusion)
        layout.addWidget(self.store_combo, 0, Qt.AlignCenter)
        
        layout.addSpacing(30)
        
        btn = QPushButton("Siguiente")
        btn.setObjectName("PrimaryBtn")
        btn.setFixedWidth(300)
        btn.clicked.connect(self._select_store)
        layout.addWidget(btn, 0, Qt.AlignCenter)

        layout.addSpacing(12)

        btn_exit = QPushButton("Salir del sistema")
        btn_exit.setObjectName("SecondaryBtn")
        btn_exit.setCursor(Qt.PointingHandCursor)
        btn_exit.clicked.connect(self.request_exit)
        layout.addWidget(btn_exit, 0, Qt.AlignCenter)

        self.stack.addWidget(page)

    def _setup_user_page(self):
        self.user_page = QWidget()
        layout = QVBoxLayout(self.user_page)
        layout.setContentsMargins(20, 40, 20, 40)
        
        title = QLabel("Identifícate")
        title.setStyleSheet("font-size: 24px; font-weight: bold; color: #1e293b;")
        layout.addWidget(title, 0, Qt.AlignCenter)
        
        self.cards_area = QScrollArea()
        self.cards_area.setWidgetResizable(True)
        self.cards_area.setStyleSheet("border: none; background: transparent;")
        self.cards_content = QWidget()
        self.cards_layout = QHBoxLayout(self.cards_content)
        self.cards_layout.setSpacing(20)
        self.cards_layout.setAlignment(Qt.AlignCenter)
        
        self.cards_area.setWidget(self.cards_content)
        layout.addWidget(self.cards_area)
        
        btn_back = QPushButton("Cambiar Sucursal")
        btn_back.setObjectName("SecondaryBtn")
        btn_back.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        layout.addWidget(btn_back, 0, Qt.AlignCenter)
        
        self.stack.addWidget(self.user_page)

    def _setup_pass_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setAlignment(Qt.AlignCenter)
        
        self.user_pic_big = QLabel()
        self.user_pic_big.setFixedSize(120, 120)
        self.user_pic_big.setStyleSheet("border-radius: 60px; background: #e2e8f0; border: 4px solid #3b82f6;")
        layout.addWidget(self.user_pic_big, 0, Qt.AlignCenter)
        
        self.user_name_big = QLabel("Usuario")
        self.user_name_big.setStyleSheet("font-size: 20px; font-weight: bold; margin-top: 10px;")
        layout.addWidget(self.user_name_big, 0, Qt.AlignCenter)
        
        self.pass_input = QLineEdit()
        self.pass_input.setPlaceholderText("Contraseña")
        self.pass_input.setEchoMode(QLineEdit.Password)
        self.pass_input.setFixedWidth(300)
        self.pass_input.returnPressed.connect(self.authenticate)
        layout.addWidget(self.pass_input, 0, Qt.AlignCenter)
        
        btn = QPushButton("Entrar")
        btn.setObjectName("PrimaryBtn")
        btn.setFixedWidth(300)
        btn.clicked.connect(self.authenticate)
        layout.addWidget(btn, 0, Qt.AlignCenter)
        self.btn_login = btn

        self.auth_status = QLabel("")
        self.auth_status.setAlignment(Qt.AlignCenter)
        self.auth_status.setStyleSheet("font-size: 12px; color: #2563eb; font-weight: bold;")
        layout.addWidget(self.auth_status, 0, Qt.AlignCenter)
        
        btn_back = QPushButton("Cerrar sesión de este usuario")
        btn_back.setObjectName("SecondaryBtn")
        btn_back.clicked.connect(lambda: self.stack.setCurrentIndex(1))
        layout.addWidget(btn_back, 0, Qt.AlignCenter)
        
        self.stack.addWidget(page)

    def _select_store(self):
        self.selected_store = self.store_combo.currentText()
        # Save to global config or settings if needed
        from app.core.config import settings
        settings.STORE_ID = self.selected_store
        
        self.load_users()
        self.stack.setCurrentIndex(1)

    def load_users(self):
        # Clear existing cards safely
        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            
        db = LocalSessionLocal()
        try:
            # Show ONLY active users of the selected store
            users = db.query(User).filter(
                User.is_active == True,
                User.store_id == self.selected_store
            ).all()
            
            for u in users:
                card = UserCard(u, self)
                self.cards_layout.addWidget(card)
        finally:
            db.close()

    def on_user_selected(self, user):
        self.selected_user = user
        self.user_name_big.setText(user.full_name or user.username)
        
        if user.profile_picture and os.path.exists(user.profile_picture):
            pix = QPixmap(user.profile_picture)
            self.user_pic_big.setPixmap(pix.scaled(120, 120, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation))
            self.user_pic_big.setText("")
        else:
            self.user_pic_big.setPixmap(QPixmap())
            self.user_pic_big.setText(user.full_name[0].upper() if user.full_name else "?")
            self.user_pic_big.setAlignment(Qt.AlignCenter)
            self.user_pic_big.setStyleSheet("border-radius: 60px; background-color: #2563eb; color: white; font-size: 48px; font-weight: bold;")

        self.pass_input.clear()
        self.pass_input.setFocus()
        self.stack.setCurrentIndex(2)

    def authenticate(self):
        password = self.pass_input.text().strip()
        if not self.selected_user:
            return
        if self._cooldown_remaining > 0:
            self._set_auth_error(
                f"Demasiados intentos. Espera {self._cooldown_remaining} s antes de reintentar."
            )
            return

        # No usar QApplication.processEvents() aquí: puede procesar un evento de
        # cierre y, con el login frameless + translucente en Windows, cerrar la app.
        self.btn_login.setEnabled(False)
        self.btn_login.setText("Verificando...")
        self.auth_status.setStyleSheet("font-size: 12px; color: #2563eb; font-weight: bold;")
        self.auth_status.setText("Comprobando credenciales...")

        db = LocalSessionLocal()
        try:
            user = db.query(User).filter(User.id == self.selected_user.id).first()
            if user and verify_password(password, user.hashed_password):
                self._failed_attempts = 0
                # Migración transparente: el hash viejo sin salt se reemplaza
                # por PBKDF2 en el primer inicio de sesión correcto.
                if password_needs_rehash(user.hashed_password):
                    try:
                        user.hashed_password = get_password_hash(password)
                        db.commit()
                    except Exception as exc:  # noqa: BLE001 - no impedir el login
                        db.rollback()
                        print(f"No se pudo migrar el hash de contraseña: {exc}")
                from types import SimpleNamespace
                self.active_user = SimpleNamespace(
                    id=user.id,
                    username=user.username,
                    full_name=user.full_name,
                    role=user.role,
                    store_id=self.selected_store,  # Use the selected store
                    profile_picture=user.profile_picture,
                    is_active=user.is_active
                )
                self.auth_status.setStyleSheet("font-size: 12px; color: #16a34a; font-weight: bold;")
                self.auth_status.setText("Acceso concedido. Abriendo sistema...")
                self.accept()
                return
            # Contraseña incorrecta: feedback inline, NUNCA reject/quit.
            self._register_failure()
        except Exception as exc:  # noqa: BLE001 - no propagar al event loop
            print(f"Error en authenticate: {exc}")
            self._set_auth_error("No se pudo verificar la contraseña. Revisa la conexión local.")
        finally:
            db.close()
            if self._cooldown_remaining <= 0:
                self.btn_login.setEnabled(True)
                self.btn_login.setText("Entrar")

    def _register_failure(self):
        self._failed_attempts += 1
        remaining = self.MAX_ATTEMPTS - self._failed_attempts
        if remaining <= 0:
            self._start_cooldown()
            return
        message = "Contraseña incorrecta. Inténtalo de nuevo."
        if remaining <= 2:
            message += f" Te quedan {remaining} intento{'s' if remaining != 1 else ''}."
        self._set_auth_error(message)

    def _start_cooldown(self):
        self._cooldown_remaining = self.COOLDOWN_SECONDS
        self._cooldown_timer.start()
        self.pass_input.setEnabled(False)
        self.btn_login.setEnabled(False)
        self.btn_login.setText(f"Espera {self._cooldown_remaining} s")
        self.auth_status.setStyleSheet("font-size: 12px; color: #dc2626; font-weight: bold;")
        self.auth_status.setText(
            f"Demasiados intentos. Espera {self._cooldown_remaining} s antes de reintentar."
        )

    def _tick_cooldown(self):
        self._cooldown_remaining -= 1
        if self._cooldown_remaining > 0:
            self.btn_login.setText(f"Espera {self._cooldown_remaining} s")
            self.auth_status.setText(
                f"Demasiados intentos. Espera {self._cooldown_remaining} s antes de reintentar."
            )
            return
        self._end_cooldown()

    def _end_cooldown(self):
        self._cooldown_timer.stop()
        self._cooldown_remaining = 0
        self._failed_attempts = 0
        self.pass_input.setEnabled(True)
        self.btn_login.setEnabled(True)
        self.btn_login.setText("Entrar")
        self.auth_status.setText("")
        self.pass_input.setFocus()

    def _set_auth_error(self, message):
        self.auth_status.setStyleSheet("font-size: 12px; color: #dc2626; font-weight: bold;")
        self.auth_status.setText(message)
        self.pass_input.setFocus()
        self.pass_input.selectAll()

    def request_exit(self):
        self._exit_requested = True
        print("[login] salida explícita solicitada")
        self.reject()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if self._drag_pos is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event):
        self._drag_pos = None
        event.accept()
