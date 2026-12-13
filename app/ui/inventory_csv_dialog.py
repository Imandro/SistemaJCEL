"""Diálogo de importación CSV para inventario."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressDialog,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
)

from app.services.inventory_csv import (
    import_inventory_rows,
    parse_inventory_csv,
    write_template,
)
from app.ui.loading import BackgroundLoader

STYLE = """
    QDialog { background-color: #f8fafc; }
    QLabel { color: #1e293b; }
    QLineEdit, QComboBox {
        background: white; color: #1e293b; border: 1px solid #cbd5e1;
        border-radius: 7px; padding: 8px 10px; font-size: 13px;
    }
    QComboBox QAbstractItemView {
        background: white; color: #1e293b;
        selection-background-color: #3b82f6; selection-color: white;
    }
"""

CATEGORY_LABELS = {
    "cellphone": "Celular",
    "spare_part": "Repuesto",
    "accessory": "Accesorio",
    "general": "General",
}


class ImportCsvDialog(QDialog):
    def __init__(self, parent=None, default_store="JCEL", is_admin=False, user_id=None):
        super().__init__(parent)
        self.setWindowTitle("Importar inventario desde CSV")
        self.resize(900, 660)
        self.setStyleSheet(STYLE)

        self.default_store = default_store or "JCEL"
        self.is_admin = is_admin
        self.user_id = user_id
        self.imported = False
        self._parsed = None
        self._loader = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(12)

        title = QLabel("Importar inventario desde CSV")
        title.setStyleSheet("font-size: 22px; font-weight: 900; color: #0f172a;")
        subtitle = QLabel(
            "Carga productos de forma masiva. El archivo debe separarse por punto y coma o coma "
            "y tener una columna 'Nombre'."
        )
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet("font-size: 12px; color: #64748b;")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        file_row = QHBoxLayout()
        self.file_input = QLineEdit()
        self.file_input.setReadOnly(True)
        self.file_input.setPlaceholderText("Selecciona un archivo .csv")
        self.btn_pick = QPushButton("Elegir archivo...")
        self.btn_pick.setCursor(Qt.PointingHandCursor)
        self.btn_pick.setStyleSheet(
            "background: #25408f; color: white; border-radius: 7px; padding: 9px 16px; font-weight: bold;"
        )
        self.btn_template = QPushButton("Descargar plantilla")
        self.btn_template.setCursor(Qt.PointingHandCursor)
        self.btn_template.setStyleSheet(
            "background: white; color: #334155; border: 1px solid #cbd5e1;"
            "border-radius: 7px; padding: 9px 14px; font-weight: bold;"
        )
        self.btn_pick.clicked.connect(self._pick_file)
        self.btn_template.clicked.connect(self._download_template)
        file_row.addWidget(self.file_input, stretch=1)
        file_row.addWidget(self.btn_pick)
        file_row.addWidget(self.btn_template)
        layout.addLayout(file_row)

        mode_row = QHBoxLayout()
        mode_row.addWidget(QLabel("Modo:"))
        self.mode_combo = QComboBox()
        self.mode_combo.addItem("Crear y actualizar (recomendado)", "upsert")
        self.mode_combo.addItem("Solo crear nuevos (omite existentes)", "create")
        self.mode_combo.addItem("Solo actualizar existentes (omite nuevos)", "update")
        mode_row.addWidget(self.mode_combo, stretch=1)
        layout.addLayout(mode_row)

        self.info_label = QLabel("Sin archivo seleccionado.")
        self.info_label.setStyleSheet("font-size: 12px; color: #475569; font-weight: 600;")
        layout.addWidget(self.info_label)

        preview_frame = QFrame()
        preview_frame.setStyleSheet("QFrame { background: white; border: 1px solid #e2e8f0; border-radius: 10px; }")
        preview_layout = QVBoxLayout(preview_frame)
        preview_layout.setContentsMargins(12, 12, 12, 12)
        preview_layout.setSpacing(8)

        preview_title = QLabel("Vista previa (primeras 50 filas válidas)")
        preview_title.setStyleSheet("font-size: 12px; font-weight: 800; color: #475569; border: none;")
        preview_layout.addWidget(preview_title)

        self.preview = QTableWidget()
        self.preview.setColumnCount(6)
        self.preview.setHorizontalHeaderLabels(
            ["NOMBRE", "SKU", "CATEGORÍA", "STOCK", "PRECIO", "SUCURSAL"]
        )
        self.preview.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.preview.verticalHeader().setVisible(False)
        self.preview.setShowGrid(False)
        self.preview.setEditTriggers(QTableWidget.NoEditTriggers)
        self.preview.setSelectionBehavior(QTableWidget.SelectRows)
        self.preview.setStyleSheet("""
            QTableWidget { border: none; background: white; color: #1e293b; font-size: 12px; }
            QHeaderView::section { background: #f8fafc; color: #64748b; font-weight: bold; font-size: 11px;
                border: none; border-bottom: 1px solid #e2e8f0; padding: 8px; }
            QTableWidget::item { padding: 7px; border-bottom: 1px solid #f1f5f9; }
        """)
        preview_layout.addWidget(self.preview, stretch=1)
        layout.addWidget(preview_frame, stretch=1)

        self.errors_box = QTextEdit()
        self.errors_box.setReadOnly(True)
        self.errors_box.setMaximumHeight(96)
        self.errors_box.setPlaceholderText("Los errores de validación aparecerán aquí.")
        self.errors_box.setStyleSheet(
            "background: #fff7ed; color: #9a3412; border: 1px solid #fed7aa;"
            "border-radius: 8px; padding: 8px; font-size: 11px;"
        )
        layout.addWidget(self.errors_box)

        buttons = QHBoxLayout()
        buttons.addStretch()
        self.btn_cancel = QPushButton("Cancelar")
        self.btn_cancel.setCursor(Qt.PointingHandCursor)
        self.btn_cancel.setStyleSheet(
            "background: #f1f5f9; color: #475569; border-radius: 7px; padding: 9px 16px; font-weight: bold;"
        )
        self.btn_import = QPushButton("Importar")
        self.btn_import.setCursor(Qt.PointingHandCursor)
        self.btn_import.setEnabled(False)
        self.btn_import.setStyleSheet(
            "background: #25408f; color: white; border-radius: 7px; padding: 9px 20px; font-weight: bold;"
        )
        self.btn_cancel.clicked.connect(self.reject)
        self.btn_import.clicked.connect(self._start_import)
        buttons.addWidget(self.btn_cancel)
        buttons.addWidget(self.btn_import)
        layout.addLayout(buttons)

    # ------------------------------------------------------------------ archivo
    def _pick_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar CSV de inventario", "", "Archivos CSV (*.csv);;Todos los archivos (*.*)"
        )
        if not path:
            return

        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            parsed = parse_inventory_csv(path)
        except Exception as exc:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "Archivo inválido", str(exc))
            return
        finally:
            if QApplication.overrideCursor() is not None:
                QApplication.restoreOverrideCursor()

        self._parsed = parsed
        self.file_input.setText(path)
        self._fill_preview(parsed)

    def _fill_preview(self, parsed):
        rows = parsed["rows"][:50]
        self.preview.setRowCount(len(rows))
        for index, row in enumerate(rows):
            values = [
                row.get("name", ""),
                row.get("sku", "") or row.get("barcode", "") or "",
                CATEGORY_LABELS.get(row.get("category"), row.get("category") or "General"),
                str(row.get("stock_quantity", "") if row.get("stock_quantity") is not None else ""),
                str(row.get("price", "") if row.get("price") is not None else ""),
                row.get("store_id", self.default_store),
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column in (3, 4, 5):
                    item.setTextAlignment(Qt.AlignCenter)
                self.preview.setItem(index, column, item)
            self.preview.setRowHeight(index, 30)

        errors = parsed["errors"]
        total = parsed["total"]
        valid = len(parsed["rows"])
        self.info_label.setText(
            f"{total} fila(s) detectada(s) · {valid} válida(s) · {len(errors)} con error."
        )
        if errors:
            preview = "\n".join(errors[:25])
            if len(errors) > 25:
                preview += f"\n... y {len(errors) - 25} error(es) más."
            self.errors_box.setPlainText(preview)
        else:
            self.errors_box.clear()
        self.btn_import.setEnabled(valid > 0)

    def _download_template(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Guardar plantilla CSV", "plantilla_inventario.csv", "Archivos CSV (*.csv)"
        )
        if not path:
            return
        if not path.lower().endswith(".csv"):
            path += ".csv"
        try:
            write_template(path)
            QMessageBox.information(self, "Plantilla creada", f"Plantilla guardada en:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Error", f"No se pudo crear la plantilla:\n{exc}")

    # ---------------------------------------------------------------- importar
    def _start_import(self):
        if not self._parsed or not self._parsed["rows"]:
            return
        mode = self.mode_combo.currentData()
        rows = self._parsed["rows"]

        self.btn_import.setEnabled(False)
        self.btn_pick.setEnabled(False)
        self.btn_cancel.setEnabled(False)
        self.mode_combo.setEnabled(False)

        self._progress = QProgressDialog("Importando inventario...", None, 0, 0, self)
        self._progress.setWindowTitle("Importar CSV")
        self._progress.setWindowModality(Qt.WindowModal)
        self._progress.setCancelButton(None)
        self._progress.setMinimumDuration(0)
        self._progress.show()

        self._loader = BackgroundLoader(
            lambda: import_inventory_rows(
                rows,
                mode,
                self.default_store,
                self.is_admin,
                self.user_id,
            )
        )
        self._loader.loaded.connect(self._on_import_done)
        self._loader.start()

    def _on_import_done(self, result):
        self._progress.close()
        if isinstance(result, Exception):
            self.btn_import.setEnabled(True)
            self.btn_pick.setEnabled(True)
            self.btn_cancel.setEnabled(True)
            self.mode_combo.setEnabled(True)
            QMessageBox.critical(self, "Error de importación", str(result))
            return

        errors = result.get("errors", [])
        summary = (
            f"Creados: {result.get('created', 0)}\n"
            f"Actualizados: {result.get('updated', 0)}\n"
            f"Omitidos: {result.get('skipped', 0)}\n"
            f"Con error: {len(errors)}"
        )
        if errors:
            detail = "\n".join(errors[:10])
            if len(errors) > 10:
                detail += f"\n... y {len(errors) - 10} más."
            summary += f"\n\nDetalle:\n{detail}"

        QMessageBox.information(self, "Importación completada", summary)
        self.imported = (result.get("created", 0) + result.get("updated", 0)) > 0
        self.accept()
