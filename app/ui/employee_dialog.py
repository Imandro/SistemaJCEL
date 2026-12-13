from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QLabel, QLineEdit, QComboBox, QFormLayout, QMessageBox, QCheckBox
)
from PySide6.QtCore import Qt
from app.core.database import LocalSessionLocal
from app.models.user import User
from app.core.security import get_password_hash
from app.services.offline_policy import assert_operational
import uuid
from datetime import datetime

class EmployeeEditorDialog(QDialog):
    def __init__(self, parent=None, user=None):
        super().__init__(parent)
        self.user = user
        self.setWindowTitle("Ficha de Empleado" if user else "Nuevo Empleado")
        self.resize(450, 480)
        self.setStyleSheet("background-color: white; color: #1e293b;")
        
        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(12)
        
        input_style = "border: 1px solid #cbd5e1; border-radius: 4px; padding: 6px; background-color: #f8fafc;"
        
        self.username_input = QLineEdit(user.username if user else "")
        self.username_input.setStyleSheet(input_style)
        
        self.fullname_input = QLineEdit(user.full_name if user else "")
        self.fullname_input.setStyleSheet(input_style)
        
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.Password)
        self.password_input.setPlaceholderText("Dejar en blanco para no cambiar" if user else "Contraseña requerida")
        self.password_input.setStyleSheet(input_style)
        
        self.role_input = QComboBox()
        self.role_input.addItems(["trabajador", "admin"])
        if user and user.role: self.role_input.setCurrentText(user.role)
        self.role_input.setStyleSheet(input_style + " font-weight: bold; color: #1e40af;")
        
        self.store_input = QComboBox()
        self.store_input.addItems(["JCEL", "JCEL 2", "JCEL 3"])
        if user and user.store_id: self.store_input.setCurrentText(user.store_id)
        self.store_input.setStyleSheet(input_style + " font-weight: bold; color: #059669;")
        
        self.active_check = QCheckBox("Permitir acceso al sistema")
        self.active_check.setChecked(user.is_active if user else True)
        self.active_check.setStyleSheet("font-weight: bold; color: #1e293b;")
        
        form.addRow("Usuario (Login):", self.username_input)
        form.addRow("Nombre Completo:", self.fullname_input)
        form.addRow("Contraseña:", self.password_input)
        form.addRow("Rol de Acceso:", self.role_input)
        form.addRow("Sucursal (Traslado):", self.store_input)
        form.addRow("Estado:", self.active_check)
        
        layout.addLayout(form)
        layout.addStretch()
        
        btns = QHBoxLayout()
        btn_save = QPushButton("Guardar")
        btn_save.setStyleSheet("background-color: #10b981; color: white; border-radius: 4px; padding: 8px; font-weight: bold;")
        btn_save.clicked.connect(self.save_user)
        btn_cancel = QPushButton("Cancelar")
        btn_cancel.setStyleSheet("background-color: #f1f5f9; border-radius: 4px; padding: 8px;")
        btn_cancel.clicked.connect(self.reject)
        
        btns.addStretch()
        btns.addWidget(btn_cancel)
        btns.addWidget(btn_save)
        layout.addLayout(btns)
        
    def save_user(self):
        try:
            assert_operational()
        except RuntimeError as exc:
            QMessageBox.warning(self, "ConexiÃ³n requerida", str(exc))
            return
        username = self.username_input.text().strip()
        fullname = self.fullname_input.text().strip()
        password = self.password_input.text().strip()
        
        if not username or not fullname:
            QMessageBox.warning(self, "Error", "El usuario y nombre son obligatorios.")
            return
            
        if not self.user and not password:
            QMessageBox.warning(self, "Error", "La contraseña es obligatoria para nuevos usuarios.")
            return
            
        db = LocalSessionLocal()
        try:
            # Check for existing username
            existing = db.query(User).filter(User.username == username).first()
            if existing and (not self.user or existing.id != self.user.id):
                QMessageBox.warning(self, "Error", "El nombre de usuario (Login) ya existe.")
                return
                
            if self.user:
                db_user = db.query(User).get(self.user.id)
                db_user.username = username
                db_user.full_name = fullname
                if password:
                    db_user.hashed_password = get_password_hash(password)
                db_user.role = self.role_input.currentText()
                db_user.store_id = self.store_input.currentText()
                db_user.is_active = self.active_check.isChecked()
                db_user.updated_at = datetime.utcnow()
            else:
                new_user = User(
                    id=str(uuid.uuid4()),
                    username=username,
                    full_name=fullname,
                    hashed_password=get_password_hash(password),
                    role=self.role_input.currentText(),
                    store_id=self.store_input.currentText(),
                    is_active=self.active_check.isChecked()
                )
                db.add(new_user)
                
            db.commit()
            self.accept()
        except Exception as e:
            db.rollback()
            QMessageBox.critical(self, "Error", str(e))
        finally:
            db.close()

class EmployeeManagerDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Gestión de Empleados y Sucursales")
        self.resize(700, 450)
        self.setStyleSheet("background-color: #f8fafc; color: #1e293b;")
        
        layout = QVBoxLayout(self)
        
        header = QHBoxLayout()
        title = QLabel("Cuentas de Acceso")
        title.setStyleSheet("font-size: 20px; font-weight: bold; color: #25408f;")
        header.addWidget(title)
        header.addStretch()
        
        btn_new = QPushButton("+ Nuevo Empleado")
        btn_new.setStyleSheet("background-color: #2563eb; color: white; padding: 8px 16px; border-radius: 4px; font-weight: bold;")
        btn_new.clicked.connect(self.add_user)
        header.addWidget(btn_new)
        layout.addLayout(header)
        
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["USUARIO", "NOMBRE", "SUCURSAL", "ROL", "ESTADO"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setStyleSheet("QTableWidget { background-color: white; border: 1px solid #cbd5e1; }")
        self.table.doubleClicked.connect(self.edit_user)
        layout.addWidget(self.table)
        
        btns = QHBoxLayout()
        btn_edit = QPushButton("Editar Seleccionado")
        btn_edit.setStyleSheet("background-color: #64748b; color: white; padding: 8px; border-radius: 4px;")
        btn_edit.clicked.connect(self.edit_user)
        
        btn_close = QPushButton("Cerrar")
        btn_close.setStyleSheet("background-color: #e2e8f0; color: #1e293b; padding: 8px; border-radius: 4px;")
        btn_close.clicked.connect(self.accept)
        
        btns.addWidget(btn_edit)
        btns.addStretch()
        btns.addWidget(btn_close)
        layout.addLayout(btns)
        
        self.users = []
        self.load_data()
        
    def load_data(self):
        db = LocalSessionLocal()
        try:
            self.users = db.query(User).all()
            self.table.setRowCount(len(self.users))
            for i, u in enumerate(self.users):
                self.table.setItem(i, 0, QTableWidgetItem(u.username))
                self.table.setItem(i, 1, QTableWidgetItem(u.full_name))
                self.table.setItem(i, 2, QTableWidgetItem(getattr(u, 'store_id', 'N/A')))
                self.table.setItem(i, 3, QTableWidgetItem(getattr(u, 'role', 'trabajador').upper()))
                status = "Activo" if getattr(u, 'is_active', True) else "Inactivo"
                self.table.setItem(i, 4, QTableWidgetItem(status))
        finally:
            db.close()
            
    def add_user(self):
        dlg = EmployeeEditorDialog(self)
        if dlg.exec() == QDialog.Accepted:
            self.load_data()
            
    def edit_user(self):
        row = self.table.currentRow()
        if row < 0: return
        user = self.users[row]
        dlg = EmployeeEditorDialog(self, user)
        if dlg.exec() == QDialog.Accepted:
            self.load_data()
