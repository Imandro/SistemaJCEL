# styles.py
JCEL_STYLESHEET = """
QMainWindow {
    background-color: #f8fafc;
}

/* --- SIDEBAR --- */
#Sidebar {
    background-color: #0f172a;
    border: none;
}

#Sidebar QLabel {
    color: #f8fafc;
}

#Sidebar QPushButton#NavButton {
    text-align: left;
    padding: 8px 18px 8px 22px;
    font-size: 12px;
    color: #94a3b8;
    font-weight: 500;
    border: none;
    border-radius: 0px;
    margin: 1px 8px 1px 0px;
    background: transparent;
}

#Sidebar QPushButton#NavButton:hover {
    background-color: #1e293b;
    color: #f8fafc;
}

#Sidebar QPushButton#NavButton:checked {
    background-color: #1e293b;
    color: #dbeafe;
    font-weight: 700;
}

#Sidebar QPushButton#NavButton::icon {
    padding-left: 2px;
}

#LogoText {
    font-size: 28px;
    font-weight: 900;
    color: #3b82f6;
    letter-spacing: -1px;
}

#UserProfile {
    background-color: #1e293b;
    border-radius: 10px;
    margin: 6px 12px;
    padding: 6px;
}

#UserProfile QLabel {
    color: #f8fafc;
}

/* --- COMMON ELEMENTS --- */
QLabel {
    color: #334155;
}

QLineEdit {
    background-color: white;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 10px;
    color: #1e293b;
}

QLineEdit:focus {
    border: 2px solid #3b82f6;
}

QComboBox {
    background-color: white;
    color: #334155;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 8px;
}

/* --- TABLES --- */
QTableWidget {
    background-color: white;
    gridline-color: #f1f5f9;
    color: #1e293b;
    border: none;
    font-size: 13px;
    border-radius: 12px;
}

QHeaderView::section {
    background-color: white;
    color: #64748b;
    padding: 15px;
    border: none;
    border-bottom: 2px solid #f1f5f9;
    font-weight: 700;
    text-transform: uppercase;
    font-size: 11px;
}

QTableWidget::item {
    padding: 15px;
    border-bottom: 1px solid #f1f5f9;
}

QTableWidget::item:selected {
    background-color: #eff6ff;
    color: #2563eb;
}

/* --- BADGES --- */
QLabel#BadgeSuccess {
    background-color: #dcfce7;
    color: #15803d;
    padding: 4px 12px;
    border-radius: 10px;
    font-weight: bold;
    font-size: 11px;
}

QLabel#BadgeWarning {
    background-color: #fef3c7;
    color: #b45309;
    padding: 4px 12px;
    border-radius: 10px;
    font-weight: bold;
    font-size: 11px;
}

QLabel#BadgeDanger {
    background-color: #fee2e2;
    color: #b91c1c;
    padding: 4px 12px;
    border-radius: 10px;
    font-weight: bold;
    font-size: 11px;
}

QLabel#BadgeInfo {
    background-color: #dbeafe;
    color: #1d4ed8;
    padding: 4px 12px;
    border-radius: 10px;
    font-weight: bold;
    font-size: 11px;
}

/* --- SCROLLBARS (pulidas, discretas) --- */
QAbstractScrollArea::corner {
    background: transparent;
    border: none;
}

QScrollBar:vertical {
    border: none;
    background: transparent;
    width: 10px;
    margin: 4px 2px 4px 2px;
    border-radius: 5px;
}
QScrollBar::handle:vertical {
    background: #94a3b8;
    min-height: 36px;
    border-radius: 5px;
}
QScrollBar::handle:vertical:hover {
    background: #64748b;
}
QScrollBar::handle:vertical:pressed {
    background: #475569;
}
QScrollBar::groove:vertical {
    background: transparent;
    border: none;
    border-radius: 5px;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
    width: 0px;
    background: transparent;
    border: none;
}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: transparent;
}

QScrollBar:horizontal {
    border: none;
    background: transparent;
    height: 10px;
    margin: 2px 4px 2px 4px;
    border-radius: 5px;
}
QScrollBar::handle:horizontal {
    background: #94a3b8;
    min-width: 36px;
    border-radius: 5px;
}
QScrollBar::handle:horizontal:hover {
    background: #64748b;
}
QScrollBar::handle:horizontal:pressed {
    background: #475569;
}
QScrollBar::groove:horizontal {
    background: transparent;
    border: none;
    border-radius: 5px;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
    height: 0px;
    background: transparent;
    border: none;
}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
    background: transparent;
}

QTableView QScrollBar:vertical, QTableWidget QScrollBar:vertical,
QTextEdit QScrollBar:vertical, QPlainTextEdit QScrollBar:vertical,
QListView QScrollBar:vertical, QTreeView QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 4px 2px 4px 2px;
}
QTableView QScrollBar:horizontal, QTableWidget QScrollBar:horizontal,
QTextEdit QScrollBar:horizontal, QPlainTextEdit QScrollBar:horizontal,
QListView QScrollBar:horizontal, QTreeView QScrollBar:horizontal {
    background: transparent;
    height: 10px;
    margin: 2px 4px 2px 4px;
}

/* Barra en sidebar oscuro */
#Sidebar QScrollBar:vertical, #Sidebar QScrollBar:horizontal {
    background: transparent;
}
#Sidebar QScrollBar::handle:vertical,
#Sidebar QScrollBar::handle:horizontal {
    background: #475569;
    border-radius: 5px;
}
#Sidebar QScrollBar::handle:vertical:hover,
#Sidebar QScrollBar::handle:horizontal:hover {
    background: #64748b;
}
#Sidebar QScrollBar::handle:vertical:pressed,
#Sidebar QScrollBar::handle:horizontal:pressed {
    background: #94a3b8;
}
#Sidebar QAbstractScrollArea::corner {
    background: transparent;
}

/* --- TABS (consistentes) --- */
QTabWidget::pane {
    border: 1px solid #e2e8f0;
    border-radius: 12px;
    background: #ffffff;
    top: -1px;
}
QTabBar {
    background: transparent;
}
QTabBar::tab {
    background: #f1f5f9;
    color: #475569;
    padding: 10px 18px;
    border-radius: 8px;
    margin-right: 6px;
    margin-bottom: 8px;
    font-weight: 700;
}
QTabBar::tab:hover {
    background: #e2e8f0;
    color: #1e293b;
}
QTabBar::tab:selected {
    background: #2563eb;
    color: #ffffff;
}
QTabBar::tab:disabled {
    color: #94a3b8;
}

/* Área inferior sidebar: sucursal / moneda (fondo sólido, no “fantasma”) */
#Sidebar #SidebarStoreSection,
#Sidebar #SidebarFooterCurrency {
    background-color: #1e293b;
    border-radius: 10px;
    margin-left: 12px;
    margin-right: 12px;
}

#Sidebar #SidebarStoreSection {
    padding: 2px 0 4px;
    margin-bottom: 4px;
    border: 1px solid #334155;
}

#Sidebar #SidebarFooterCurrency {
    border: 1px solid #334155;
    margin-bottom: 8px;
}

/*
 * Combos del pie del sidebar: el desplegable es ventana aparte → estilos por objectName,
 * fondo opaco en la lista y scrollbars iguales al resto de la app.
 */
QComboBox#SidebarStoreCombo,
QComboBox#SidebarCurrencyCombo {
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #475569;
    border-radius: 8px;
    padding: 8px 12px;
    padding-right: 36px;
    min-height: 22px;
    font-size: 13px;
    font-weight: 600;
}

QComboBox#SidebarStoreCombo:hover,
QComboBox#SidebarCurrencyCombo:hover {
    border: 1px solid #3b82f6;
    background-color: #f8fafc;
}

QComboBox#SidebarStoreCombo:focus,
QComboBox#SidebarCurrencyCombo:focus {
    border: 2px solid #3b82f6;
}

QComboBox#SidebarStoreCombo::drop-down,
QComboBox#SidebarCurrencyCombo::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: center right;
    width: 32px;
    border: none;
    border-left: 1px solid #e2e8f0;
    border-top-right-radius: 7px;
    border-bottom-right-radius: 7px;
    background-color: #f1f5f9;
}

QComboBox#SidebarStoreCombo::drop-down:hover,
QComboBox#SidebarCurrencyCombo::drop-down:hover {
    background-color: #e2e8f0;
}

QComboBox#SidebarStoreCombo::down-arrow,
QComboBox#SidebarCurrencyCombo::down-arrow {
    image: url(app/assets/combo_arrow.png);
    width: 12px;
    height: 8px;
}

QComboBox#SidebarCurrencyCombo {
    font-size: 12px;
    font-weight: 600;
    padding: 6px 10px;
    padding-right: 34px;
    min-height: 18px;
}

QComboBox#SidebarStoreCombo QAbstractItemView,
QComboBox#SidebarCurrencyCombo QAbstractItemView {
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 4px;
    outline: none;
    selection-background-color: #eff6ff;
    selection-color: #1d4ed8;
}

QComboBox#SidebarStoreCombo QAbstractItemView::item,
QComboBox#SidebarCurrencyCombo QAbstractItemView::item {
    padding: 10px 12px;
    border-radius: 6px;
    min-height: 20px;
}

QComboBox#SidebarStoreCombo QAbstractItemView::item:hover,
QComboBox#SidebarCurrencyCombo QAbstractItemView::item:hover {
    background-color: #f1f5f9;
}

QComboBox#SidebarStoreCombo QAbstractItemView QScrollBar:vertical,
QComboBox#SidebarCurrencyCombo QAbstractItemView QScrollBar:vertical {
    background: #f1f5f9;
    width: 10px;
    margin: 4px 3px 4px 0;
    border-radius: 6px;
    border: none;
}

QComboBox#SidebarStoreCombo QAbstractItemView QScrollBar::handle:vertical,
QComboBox#SidebarCurrencyCombo QAbstractItemView QScrollBar::handle:vertical {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #60a5fa, stop:1 #3b82f6);
    min-height: 36px;
    border-radius: 5px;
    margin: 3px;
}

QComboBox#SidebarStoreCombo QAbstractItemView QScrollBar::handle:vertical:hover,
QComboBox#SidebarCurrencyCombo QAbstractItemView QScrollBar::handle:vertical:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #3b82f6, stop:1 #2563eb);
}

QComboBox#SidebarStoreCombo QAbstractItemView QScrollBar::add-line:vertical,
QComboBox#SidebarStoreCombo QAbstractItemView QScrollBar::sub-line:vertical,
QComboBox#SidebarCurrencyCombo QAbstractItemView QScrollBar::add-line:vertical,
QComboBox#SidebarCurrencyCombo QAbstractItemView QScrollBar::sub-line:vertical {
    height: 0;
    background: transparent;
    border: none;
}

QComboBox#SidebarStoreCombo QAbstractItemView QScrollBar::add-page:vertical,
QComboBox#SidebarStoreCombo QAbstractItemView QScrollBar::sub-page:vertical,
QComboBox#SidebarCurrencyCombo QAbstractItemView QScrollBar::add-page:vertical,
QComboBox#SidebarCurrencyCombo QAbstractItemView QScrollBar::sub-page:vertical {
    background: transparent;
}

/* --- SPINBOXES --- */
QSpinBox, QDoubleSpinBox {
    background-color: white;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 6px 10px;
    color: #1e293b;
    min-height: 24px;
}

QSpinBox::up-button, QDoubleSpinBox::up-button {
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 26px;
    border-left: 1px solid #e2e8f0;
    border-bottom: 1px solid #e2e8f0;
    border-top-right-radius: 6px;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #ffffff, stop:1 #f8fafc);
}

QSpinBox::down-button, QDoubleSpinBox::down-button {
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: 26px;
    border-left: 1px solid #e2e8f0;
    border-top: none;
    border-bottom-right-radius: 6px;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #f8fafc, stop:1 #f1f5f9);
}

QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {
    background: #eff6ff;
    border-left: 1px solid #93c5fd;
}
QSpinBox::up-button:pressed, QDoubleSpinBox::up-button:pressed,
QSpinBox::down-button:pressed, QDoubleSpinBox::down-button:pressed {
    background: #dbeafe;
}

QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {
    image: none;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-bottom: 6px solid #475569;
    width: 0px;
    height: 0px;
    margin-bottom: 1px;
}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {
    image: none;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 6px solid #475569;
    width: 0px;
    height: 0px;
    margin-top: 1px;
}

"""
