"""Giao diện QSS chuyên nghiệp cho ứng dụng Desktop Windows RJTime Pro."""

APP_STYLESHEET = """
QMainWindow {
    background-color: #F1F5F9;
}

QWidget {
    font-family: "Segoe UI", "DejaVu Sans", "Liberation Sans", Arial, sans-serif;
    font-size: 13px;
    color: #0F172A;
}

/* Top MenuBar */
QMenuBar {
    background-color: #FFFFFF;
    border-bottom: 1px solid #E2E8F0;
    padding: 3px 6px;
}
QMenuBar::item {
    padding: 5px 12px;
    border-radius: 4px;
}
QMenuBar::item:selected {
    background-color: #E2E8F0;
}
QMenu {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    padding: 4px;
}
QMenu::item {
    padding: 6px 24px 6px 14px;
    border-radius: 4px;
}
QMenu::item:selected {
    background-color: #EFF6FF;
    color: #1D4ED8;
}

/* Left Navigation Sidebar */
#Sidebar {
    background-color: #0F2540;
    min-width: 220px;
    max-width: 220px;
}
#SidebarBrandTitle {
    color: #FFFFFF;
    font-size: 18px;
    font-weight: 700;
    letter-spacing: 0.4px;
}
#SidebarBrandSub {
    color: #93C5FD;
    font-size: 11px;
}
QPushButton.NavButton {
    background-color: transparent;
    color: #CBD5E1;
    border: none;
    border-radius: 8px;
    text-align: left;
    padding: 11px 14px;
    font-size: 13px;
    font-weight: 500;
}
QPushButton.NavButton:hover {
    background-color: #1B3B63;
    color: #FFFFFF;
}
QPushButton.NavButton[active="true"] {
    background-color: #2563EB;
    color: #FFFFFF;
    font-weight: 600;
}

/* Page Header */
QLabel.PageTitle {
    font-size: 20px;
    font-weight: 700;
    color: #0F172A;
}
QLabel.PageSubtitle {
    font-size: 12px;
    color: #64748B;
}

/* Cards */
QFrame.Card {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
}
QFrame.KpiCard {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
    padding: 14px;
}
QLabel.KpiValue {
    font-size: 26px;
    font-weight: 700;
    color: #0F172A;
}
QLabel.KpiLabel {
    font-size: 12px;
    color: #64748B;
    font-weight: 500;
}

/* Buttons */
QPushButton {
    background-color: #FFFFFF;
    color: #1E293B;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 6px 14px;
    font-weight: 500;
}
QPushButton:hover {
    background-color: #F8FAFC;
    border-color: #94A3B8;
}
QPushButton:pressed {
    background-color: #E2E8F0;
}
QPushButton:disabled {
    background-color: #F1F5F9;
    color: #94A3B8;
    border-color: #E2E8F0;
}
QPushButton.PrimaryButton {
    background-color: #2563EB;
    color: #FFFFFF;
    border: 1px solid #1D4ED8;
    font-weight: 600;
}
QPushButton.PrimaryButton:hover {
    background-color: #1D4ED8;
}
QPushButton.SuccessButton {
    background-color: #059669;
    color: #FFFFFF;
    border: 1px solid #047857;
    font-weight: 600;
}
QPushButton.SuccessButton:hover {
    background-color: #047857;
}
QPushButton.DangerButton {
    background-color: #DC2626;
    color: #FFFFFF;
    border: 1px solid #B91C1C;
    font-weight: 600;
}
QPushButton.DangerButton:hover {
    background-color: #B91C1C;
}
QPushButton.WarningButton {
    background-color: #D97706;
    color: #FFFFFF;
    border: 1px solid #B45309;
    font-weight: 600;
}
QPushButton.WarningButton:hover {
    background-color: #B45309;
}

/* Inputs */
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit, QTimeEdit, QDateTimeEdit, QTextEdit, QPlainTextEdit {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 5px 8px;
    min-height: 22px;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QDateEdit:focus, QTimeEdit:focus {
    border: 1.5px solid #2563EB;
}

/* Tables & Trees */
QTableWidget, QTreeWidget {
    background-color: #FFFFFF;
    alternate-background-color: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 8px;
    gridline-color: #E2E8F0;
    selection-background-color: #DBEAFE;
    selection-color: #0F172A;
}
QHeaderView::section {
    background-color: #1E3A5F;
    color: #FFFFFF;
    padding: 7px 8px;
    border: none;
    border-right: 1px solid #2B4C77;
    font-weight: 600;
    font-size: 12px;
}
QTableWidget::item {
    padding: 4px 6px;
}

/* Tabs */
QTabWidget::pane {
    border: 1px solid #E2E8F0;
    border-radius: 8px;
    background-color: #FFFFFF;
    top: -1px;
}
QTabBar::tab {
    background-color: #E2E8F0;
    color: #334155;
    padding: 8px 16px;
    margin-right: 4px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    font-weight: 500;
}
QTabBar::tab:selected {
    background-color: #FFFFFF;
    color: #1D4ED8;
    font-weight: 700;
    border: 1px solid #E2E8F0;
    border-bottom: 2px solid #2563EB;
}

/* GroupBox */
QGroupBox {
    font-weight: 600;
    color: #1E3A5F;
    border: 1px solid #CBD5E1;
    border-radius: 8px;
    margin-top: 10px;
    padding-top: 12px;
    background-color: #FFFFFF;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
}

/* StatusBar */
QStatusBar {
    background-color: #FFFFFF;
    border-top: 1px solid #E2E8F0;
    color: #334155;
    padding: 2px 8px;
}
"""
