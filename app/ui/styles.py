"""Giao diện QSS phong cách Ronald Jack Pro (Office / DevExpress Blue Ribbon Windows)."""

APP_STYLESHEET = """
QMainWindow {
    background-color: #DCE8F7;
}

QWidget {
    font-family: "Segoe UI", "Tahoma", "DejaVu Sans", Arial, sans-serif;
    font-size: 12.5px;
    color: #152B49;
}

/* ============================================================
   RONALD JACK PRO OFFICE BLUE RIBBON BAR
   ============================================================ */
#RibbonContainer {
    background-color: #BFD7F2;
    border-bottom: 1px solid #7BA2CE;
}

#RibbonHeader {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #2B579A, stop:1 #1E4278);
    padding: 4px 12px;
}

#RibbonBrand {
    color: #FFFFFF;
    font-size: 13px;
    font-weight: 700;
    letter-spacing: 0.3px;
}

#RibbonBrandSub {
    color: #BFD7F2;
    font-size: 11px;
}

QTabWidget#RibbonTabs::pane {
    border: none;
    border-top: 1px solid #8DB2E3;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #EDF4FC, stop:0.55 #DCEAF9, stop:1 #C9DEF4);
    margin: 0px;
    padding: 2px 4px;
}

QTabWidget#RibbonTabs > QTabBar {
    background-color: #2B579A;
}

QTabWidget#RibbonTabs > QTabBar::tab {
    background-color: transparent;
    color: #E2EEFA;
    padding: 6px 16px;
    margin-top: 2px;
    margin-left: 3px;
    border-top-left-radius: 4px;
    border-top-right-radius: 4px;
    font-weight: 600;
    font-size: 12.5px;
}

QTabWidget#RibbonTabs > QTabBar::tab:hover {
    background-color: #3A6CB5;
    color: #FFFFFF;
}

QTabWidget#RibbonTabs > QTabBar::tab:selected {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #FFFFFF, stop:1 #EDF4FC);
    color: #1E4278;
    border: 1px solid #8DB2E3;
    border-bottom: none;
    font-weight: 700;
}

QFrame.RibbonGroup {
    background-color: transparent;
    border: none;
    border-right: 1px solid #9CBCE0;
    padding: 2px 6px 0px 4px;
}

QLabel.RibbonGroupTitle {
    color: #365B88;
    font-size: 10.5px;
    font-weight: 600;
    padding-top: 1px;
}

QToolButton.RibbonButton {
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 4px;
    color: #152B49;
    font-size: 11.5px;
    font-weight: 500;
    padding: 4px 6px;
    min-width: 68px;
}

QToolButton.RibbonButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #FFFDF2, stop:0.5 #FFEAA3, stop:1 #FFD76B);
    border: 1px solid #D9A74A;
}

QToolButton.RibbonButton:pressed {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #F9C661, stop:1 #FFE291);
    border: 1px solid #B8862B;
}

/* ============================================================
   MDI DOCUMENT WORKSPACE TABS (Cửa sổ làm việc kiểu RJ Pro)
   ============================================================ */
QTabWidget#WorkspaceTabs::pane {
    border: 1px solid #8DB2E3;
    background-color: #F4F8FD;
    top: -1px;
}

QTabWidget#WorkspaceTabs > QTabBar::tab {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #E3EFFC, stop:1 #C9DEF4);
    color: #1E3A5F;
    border: 1px solid #8DB2E3;
    border-bottom: none;
    border-top-left-radius: 4px;
    border-top-right-radius: 4px;
    padding: 6px 14px;
    margin-right: 2px;
    margin-top: 3px;
    font-weight: 500;
}

QTabWidget#WorkspaceTabs > QTabBar::tab:selected {
    background-color: #FFFFFF;
    color: #0F2B5B;
    font-weight: 700;
    border-top: 2px solid #2563EB;
}

QTabWidget#WorkspaceTabs > QTabBar::tab:hover:!selected {
    background-color: #EEF5FD;
}

/* ============================================================
   INNER PAGE COMPONENTS
   ============================================================ */
QLabel.PageTitle {
    font-size: 16px;
    font-weight: 700;
    color: #1E4278;
}

QLabel.PageSubtitle {
    font-size: 12px;
    color: #4A6482;
}

QFrame.Card {
    background-color: #FFFFFF;
    border: 1px solid #B3CBE6;
    border-radius: 6px;
}

QLabel.KpiValue {
    font-size: 24px;
    font-weight: 700;
    color: #152B49;
}

QLabel.KpiLabel {
    font-size: 12px;
    color: #4A6482;
    font-weight: 600;
}

/* Buttons */
QPushButton {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #FFFFFF, stop:1 #E6F0FA);
    color: #152B49;
    border: 1px solid #8DB2E3;
    border-radius: 4px;
    padding: 5px 12px;
    font-weight: 600;
}
QPushButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #FFFDF2, stop:1 #FFE699);
    border-color: #D9A74A;
}
QPushButton:pressed {
    background-color: #FAD87A;
}
QPushButton:disabled {
    background-color: #EEF2F7;
    color: #94A3B8;
    border-color: #CBD5E1;
}

QPushButton.PrimaryButton {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #3B82F6, stop:1 #1D4ED8);
    color: #FFFFFF;
    border: 1px solid #1E40AF;
}
QPushButton.PrimaryButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #2563EB, stop:1 #1E40AF);
    border-color: #1E3A8A;
}

QPushButton.SuccessButton {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #10B981, stop:1 #047857);
    color: #FFFFFF;
    border: 1px solid #065F46;
}
QPushButton.SuccessButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #059669, stop:1 #065F46);
}

QPushButton.DangerButton {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #EF4444, stop:1 #B91C1C);
    color: #FFFFFF;
    border: 1px solid #991B1B;
}
QPushButton.DangerButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #DC2626, stop:1 #991B1B);
}

QPushButton.WarningButton {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #F59E0B, stop:1 #B45309);
    color: #FFFFFF;
    border: 1px solid #92400E;
}
QPushButton.WarningButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #D97706, stop:1 #92400E);
}

/* Inputs */
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit, QTimeEdit, QDateTimeEdit, QTextEdit, QPlainTextEdit {
    background-color: #FFFFFF;
    border: 1px solid #9CBCE0;
    border-radius: 3px;
    padding: 4px 7px;
    min-height: 20px;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QDateEdit:focus, QTimeEdit:focus {
    border: 1.5px solid #2563EB;
}

/* Tables & Trees (DevExpress Grid look) */
QTableWidget, QTreeWidget, QListWidget {
    background-color: #FFFFFF;
    alternate-background-color: #F4F8FD;
    border: 1px solid #9CBCE0;
    border-radius: 3px;
    gridline-color: #D6E4F5;
    selection-background-color: #FFE8A6;
    selection-color: #152B49;
}

QHeaderView::section {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #E8F1FC, stop:0.5 #D4E5F9, stop:1 #BDD6F2);
    color: #152B49;
    padding: 6px 7px;
    border: none;
    border-right: 1px solid #9CBCE0;
    border-bottom: 1px solid #8DB2E3;
    font-weight: 700;
    font-size: 12px;
}

QTableWidget::item {
    padding: 3px 6px;
}

/* Inner Tabs */
QTabWidget::pane {
    border: 1px solid #9CBCE0;
    border-radius: 3px;
    background-color: #FFFFFF;
    top: -1px;
}
QTabBar::tab {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #EBF3FC, stop:1 #D2E3F7);
    color: #1E3A5F;
    padding: 6px 14px;
    margin-right: 2px;
    border: 1px solid #9CBCE0;
    border-bottom: none;
    border-top-left-radius: 4px;
    border-top-right-radius: 4px;
    font-weight: 500;
}
QTabBar::tab:selected {
    background-color: #FFFFFF;
    color: #1D4ED8;
    font-weight: 700;
    border-top: 2px solid #2563EB;
}

/* GroupBox */
QGroupBox {
    font-weight: 700;
    color: #1E4278;
    border: 1px solid #9CBCE0;
    border-radius: 5px;
    margin-top: 10px;
    padding-top: 12px;
    background-color: #FFFFFF;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 6px;
}

/* StatusBar kiểu Office Blue */
QStatusBar {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #D6E6F7, stop:1 #BCD4F0);
    border-top: 1px solid #8DB2E3;
    color: #152B49;
    font-weight: 500;
    padding: 2px 8px;
}
"""
