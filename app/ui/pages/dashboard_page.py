"""Trang Tổng quan (Dashboard) — KPI nhân sự, trạng thái máy chấm công và lượt chấm mới nhất."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.config import PUNCH_STATES, VERIFY_MODES
from app.database.db import Database


class _KpiCard(QFrame):
    def __init__(self, title: str, accent_color: str = "#2563EB") -> None:
        super().__init__()
        self.setObjectName("kpiCard")
        self.setStyleSheet(
            f"#kpiCard {{ background: #FFFFFF; border: 1px solid #E2E8F0; "
            f"border-left: 4px solid {accent_color}; border-radius: 10px; padding: 10px; }}"
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 4, 6, 4)
        layout.setSpacing(4)
        self.lbl_title = QLabel(title)
        self.lbl_title.setProperty("class", "KpiLabel")
        self.lbl_value = QLabel("0")
        self.lbl_value.setProperty("class", "KpiValue")
        self.lbl_sub = QLabel("")
        self.lbl_sub.setStyleSheet("color: #64748B; font-size: 11px;")
        layout.addWidget(self.lbl_title)
        layout.addWidget(self.lbl_value)
        layout.addWidget(self.lbl_sub)

    def set_value(self, value: str, subtitle: str = "") -> None:
        self.lbl_value.setText(value)
        self.lbl_sub.setText(subtitle)


class DashboardPage(QWidget):
    navigate_requested = Signal(int)

    def __init__(self, db: Database, parent=None) -> None:
        super().__init__(parent)
        self.db = db
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(14)

        # Header
        header_row = QHBoxLayout()
        title_box = QVBoxLayout()
        self.lbl_company = QLabel("Tổng quan hệ thống chấm công")
        self.lbl_company.setProperty("class", "PageTitle")
        self.lbl_company.setStyleSheet("font-size: 17px; font-weight: 700; color: #0F172A;")
        self.lbl_date = QLabel(f"Hôm nay: {datetime.now().strftime('%d/%m/%Y')}")
        self.lbl_date.setProperty("class", "PageSubtitle")
        title_box.addWidget(self.lbl_company)
        title_box.addWidget(self.lbl_date)
        header_row.addLayout(title_box, 1)

        btn_sync = QPushButton("Tải máy chấm công")
        btn_sync.setProperty("class", "PrimaryButton")
        btn_sync.clicked.connect(lambda: self.navigate_requested.emit(1))

        btn_report = QPushButton("Tính công / Excel")
        btn_report.setProperty("class", "SuccessButton")
        btn_report.clicked.connect(lambda: self.navigate_requested.emit(5))

        btn_refresh = QPushButton("Làm mới")
        btn_refresh.clicked.connect(self.refresh)

        header_row.addWidget(btn_sync)
        header_row.addWidget(btn_report)
        header_row.addWidget(btn_refresh)
        root.addLayout(header_row)

        # KPI Row
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(12)
        self.kpi_emp = _KpiCard("Nhân sự đang làm việc", "#2563EB")
        self.kpi_today = _KpiCard("Đã chấm công hôm nay", "#059669")
        self.kpi_devices = _KpiCard("Máy chấm công", "#D97706")
        self.kpi_logs = _KpiCard("Tổng bản ghi chấm công", "#7C3AED")
        for card in (self.kpi_emp, self.kpi_today, self.kpi_devices, self.kpi_logs):
            kpi_row.addWidget(card)
        root.addLayout(kpi_row)

        # Bottom split: Device Status + Recent Punches
        body_row = QHBoxLayout()
        body_row.setSpacing(14)

        # Left panel: Devices
        dev_card = QFrame()
        dev_card.setProperty("class", "Card")
        dev_layout = QVBoxLayout(dev_card)
        dev_layout.setContentsMargins(12, 12, 12, 12)
        dev_title = QLabel("Trạng thái Máy chấm công (LAN / ADMS / Giả lập)")
        dev_title.setStyleSheet("font-size: 14px; font-weight: 700; color: #1E3A5F;")
        dev_layout.addWidget(dev_title)

        self.dev_table = QTableWidget(0, 4)
        self.dev_table.setHorizontalHeaderLabels(["Tên máy", "Chế độ", "IP / SN", "Trạng thái"])
        self.dev_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.dev_table.setColumnWidth(1, 82)
        self.dev_table.setColumnWidth(2, 125)
        self.dev_table.setColumnWidth(3, 120)
        self.dev_table.verticalHeader().setVisible(False)
        self.dev_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.dev_table.setAlternatingRowColors(True)
        dev_layout.addWidget(self.dev_table)
        body_row.addWidget(dev_card, 5)

        # Right panel: Latest punches
        log_card = QFrame()
        log_card.setProperty("class", "Card")
        log_layout = QVBoxLayout(log_card)
        log_layout.setContentsMargins(12, 12, 12, 12)
        log_title = QLabel("Lượt chấm công gần đây nhất")
        log_title.setStyleSheet("font-size: 14px; font-weight: 700; color: #1E3A5F;")
        log_layout.addWidget(log_title)

        self.log_table = QTableWidget(0, 4)
        self.log_table.setHorizontalHeaderLabels(["Thời gian", "Họ và tên", "Xác thực", "Nguồn"])
        self.log_table.setColumnWidth(0, 145)
        self.log_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.log_table.setColumnWidth(2, 85)
        self.log_table.setColumnWidth(3, 88)
        self.log_table.verticalHeader().setVisible(False)
        self.log_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.log_table.setAlternatingRowColors(True)
        log_layout.addWidget(self.log_table)
        body_row.addWidget(log_card, 6)

        root.addLayout(body_row, 1)

    def refresh(self) -> None:
        company = self.db.get_company_info()
        self.lbl_company.setText(company.get("name") or "Tổng quan hệ thống chấm công")
        self.lbl_date.setText(
            f"Hôm nay: {datetime.now().strftime('%d/%m/%Y')}  •  {company.get('address', '')}"
        )

        stats = self.db.get_dashboard_stats()
        self.kpi_emp.set_value(
            str(stats["total_employees"]),
            f"{stats['total_departments']} phòng ban • {stats['total_shifts']} ca làm việc",
        )
        self.kpi_today.set_value(
            f"{stats['today_checked_in']} / {stats['total_employees']}",
            f"{stats['today_punches']} lượt chấm trong ngày",
        )
        self.kpi_devices.set_value(
            f"{stats['online_devices']} / {stats['total_devices']}",
            "Đang kết nối / Tổng số máy",
        )
        self.kpi_logs.set_value(
            f"{stats['total_logs']:,}",
            "Dữ liệu lưu trong SQLite nội bộ",
        )

        # Devices
        devices = self.db.list_devices()
        self.dev_table.setRowCount(len(devices))
        for r, dev in enumerate(devices):
            self.dev_table.setItem(r, 0, QTableWidgetItem(dev["name"]))
            self.dev_table.setItem(r, 1, QTableWidgetItem(dev["connection_mode"]))
            ip_sn = dev["ip_address"] if dev["connection_mode"] != "ADMS" else (dev["serial_number"] or dev["ip_address"])
            self.dev_table.setItem(r, 2, QTableWidgetItem(ip_sn))
            st_item = QTableWidgetItem(dev["status"])
            if "Online" in dev["status"] or "Đã kết nối" in dev["status"]:
                st_item.setForeground(Qt.darkGreen)
            self.dev_table.setItem(r, 3, st_item)

        # Recent logs
        logs = self.db.list_attendance_logs(limit=25)
        self.log_table.setRowCount(len(logs))
        for r, log in enumerate(logs):
            self.log_table.setItem(r, 0, QTableWidgetItem(log["punch_time"]))
            self.log_table.setItem(r, 1, QTableWidgetItem(f"{log['full_name']} ({log['enroll_id']})"))
            self.log_table.setItem(r, 2, QTableWidgetItem(VERIFY_MODES.get(log["verify_mode"], str(log["verify_mode"]))))
            self.log_table.setItem(r, 3, QTableWidgetItem(log["source"]))
