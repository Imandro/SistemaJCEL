POS_DIALOG_MODERN_STYLESHEET = '''
QDialog {
    background-color: #f1f5f9;
}
QLabel {
    color: #334155;
    font-weight: 600;
    font-size: 12px;
}
QWidget#SaleScrollContents {
    background-color: transparent;
}
QScrollArea#SaleScrollArea {
    background-color: transparent;
    border: none;
}
QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 4px 2px 4px 2px;
    border-radius: 5px;
    border: none;
}
QScrollBar::handle:vertical {
    background: #94a3b8;
    min-height: 36px;
    border-radius: 5px;
    border: none;
}
QScrollBar::handle:vertical:hover {
    background: #64748b;
}
QScrollBar::handle:vertical:pressed {
    background: #475569;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    border: none;
    background: none;
    height: 0px;
}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: none;
}
QScrollBar:horizontal {
    background: transparent;
    height: 10px;
    margin: 2px 4px 2px 4px;
    border-radius: 5px;
    border: none;
}
QScrollBar::handle:horizontal {
    background: #94a3b8;
    min-width: 36px;
    border-radius: 5px;
    border: none;
}
QScrollBar::handle:horizontal:hover {
    background: #64748b;
}
QScrollBar::handle:horizontal:pressed {
    background: #475569;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    border: none;
    background: none;
    width: 0px;
}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
    background: none;
}
QLabel#SaleSectionTitle {
    color: #1e3a8a;
    font-size: 17px;
    font-weight: 800;
    letter-spacing: -0.02em;
}
QLabel#SaleMetaHint {
    color: #64748b;
    font-size: 12px;
    font-weight: normal;
}
QLabel#SaleTotalLabel {
    color: #0f172a;
    font-size: 18px;
    font-weight: 800;
}
QLabel#SaleFeedbackLabel {
    color: #059669;
    font-size: 12px;
    font-weight: 600;
}
QLineEdit#SaleScanField {
    background-color: #ffffff;
    border: 2px solid #93c5fd;
    border-radius: 14px;
    padding: 14px 18px;
    font-size: 15px;
    font-weight: 500;
    color: #0f172a;
    selection-background-color: #3b82f6;
    selection-color: #ffffff;
}
QLineEdit#SaleScanField:focus {
    border: 2px solid #2563eb;
    background-color: #fafbff;
}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
    padding: 8px 12px;
    color: #0f172a;
    font-size: 13px;
    min-height: 18px;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QDateEdit:focus {
    border: 1px solid #3b82f6;
}
QComboBox::drop-down {
    border: none;
    width: 28px;
    border-top-right-radius: 10px;
    border-bottom-right-radius: 10px;
}
QComboBox::down-arrow {
    width: 0;
    height: 0;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 6px solid #64748b;
    margin-right: 10px;
}
QComboBox QAbstractItemView {
    background-color: #ffffff;
    color: #0f172a;
    selection-background-color: #3b82f6;
    selection-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    outline: 0;
}
QLineEdit::placeholder {
    color: #94a3b8;
}
QTextEdit {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
    padding: 8px;
    color: #0f172a;
}
QPushButton#SaleBtnPrimary {
    background-color: #2563eb;
    color: #ffffff;
    border: none;
    border-radius: 12px;
    padding: 12px 28px;
    font-weight: 700;
    font-size: 14px;
    min-height: 22px;
}
QPushButton#SaleBtnPrimary:hover {
    background-color: #1d4ed8;
}
QPushButton#SaleBtnPrimary:pressed {
    background-color: #1e40af;
}
QPushButton#SaleBtnPrimary:disabled {
    background-color: #cbd5e1;
    color: #94a3b8;
}
QPushButton#SaleBtnSecondary {
    background-color: #ffffff;
    color: #475569;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
    padding: 12px 24px;
    font-weight: 600;
    font-size: 14px;
    min-height: 22px;
}
QPushButton#SaleBtnSecondary:hover {
    background-color: #f8fafc;
    border-color: #cbd5e1;
    color: #334155;
}
QPushButton#SaleBtnSuccess {
    background-color: #059669;
    color: #ffffff;
    border: none;
    border-radius: 10px;
    padding: 10px 20px;
    font-weight: 700;
    font-size: 13px;
}
QPushButton#SaleBtnSuccess:hover {
    background-color: #047857;
}
QPushButton#SaleBtnDangerOutline {
    background-color: #ffffff;
    color: #dc2626;
    border: 1px solid #fecaca;
    border-radius: 10px;
    padding: 10px 20px;
    font-weight: 700;
    font-size: 13px;
}
QPushButton#SaleBtnDangerOutline:hover {
    background-color: #fef2f2;
    border-color: #f87171;
}
QPushButton#SaleBtnLink {
    background-color: transparent;
    color: #2563eb;
    border: none;
    text-align: left;
    font-weight: 600;
    font-size: 13px;
    padding: 6px 2px;
}
QPushButton#SaleBtnLink:hover {
    color: #1d4ed8;
}
QPushButton#SaleBtnLink:checked {
    color: #1e40af;
}
QTableWidget#SaleCartTable {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
    gridline-color: #f1f5f9;
    font-size: 13px;
    outline: none;
}
QTableWidget#SaleCartTable::item {
    padding: 8px 6px;
    border-bottom: 1px solid #f1f5f9;
}
QTableWidget#SaleCartTable::item:selected {
    background-color: #e0e7ff;
    color: #1e1b4b;
}
QHeaderView::section {
    background-color: #f8fafc;
    color: #64748b;
    font-weight: 700;
    font-size: 11px;
    padding: 10px 8px;
    border: none;
    border-bottom: 1px solid #e2e8f0;
}
'''
