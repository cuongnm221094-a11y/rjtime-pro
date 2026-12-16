"""Trang chủ (Tổng quan) phong cách Ronald Jack Pro: Quy trình 4 bước, KPI và trạng thái máy."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QSize, Qt, Signal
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

from app.config import VERIFY_MODES
from app.database.db import Database
from app.ui.icons import make_icon


class _KpiCard(QFrame):
    def __init__(self, title: str, accent_color: str = "#2563EB") -> None:
        super().__init__()
        self.setObjectName("kpiCard")
        self.setStyleSheet(
            f"#kpiCard {{ background: #FFFFFF; border: 1px solid #B3CBE6; "
            f"border-left: 4px solid {accent_color}; border-radius: 6px; padding: 8px 10px; }}"
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 2, 6, 2)
        layout.setSpacing(2)
        self.lbl_title = QLabel(title)
        self.lbl_title.setProperty("class", "KpiLabel")
        self.lbl_value = QLabel("0")
        self.lbl_value.setProperty("class", "KpiValue")
        self.lbl_sub = QLabel("")
        self.lbl_sub.setStyleSheet("color: #4A6482; font-size: 11px;")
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
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)

        # Banner công ty + Quy trình 4 bước chuẩn Ronald Jack Pro
        banner = QFrame()
        banner.setObjectName("HomeBanner")
        banner.setStyleSheet(
            "#HomeBanner { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1E4278, stop:1 #2B6CB0); "
            "border-radius: 6px; padding: 10px 14px; }"
        )
        b_layout = QVBoxLayout(banner)
        b_layout.setContentsMargins(6, 4, 6, 4)
        b_layout.setSpacing(8)

        top_info = QHBoxLayout()
        tbox = QVBoxLayout()
        tbox.setSpacing(2)
        self.lbl_company = QLabel("CÔNG TY TNHH CÔNG NGHỆ & GIẢI PHÁP VIỆT NAM")
        self.lbl_company.setStyleSheet("color: #FFFFFF; font-size: 16px; font-weight: 700;")
        self.lbl_date = QLabel(f"Hôm nay: {datetime.now().strftime('%d/%m/%Y')}")
        self.lbl_date.setStyleSheet("color: #DBEAFE; font-size: 12px;")
        tbox.addWidget(self.lbl_company)
        tbox.addWidget(self.lbl_date)
        top_info.addLayout(tbox, 1)

        btn_refresh = QPushButton("Làm mới")
        btn_refresh.setIcon(make_icon("refresh", 16))
        btn_refresh.clicked.connect(self.refresh)
        top_info.addWidget(btn_refresh)
        b_layout.addLayout(top_info)

        # Quy trình 4 bước sử dụng nhanh
        steps_row = QHBoxLayout()
        steps_row.setSpacing(8)
        workflow_steps = [
            ("Bước 1: Kết nối && Tải máy chấm công", "download_att", 1),
            ("Bước 2: Quản lý Phòng ban && Nhân viên", "employees", 2),
            ("Bước 3: Khai báo Ca && Sắp xếp lịch", "schedule", 3),
            ("Bước 4: Xem công && Xuất báo biểu Excel", "excel", 5),
        ]
        for label, icon_name, target_idx in workflow_steps:
            btn = QPushButton(label)
            btn.setIcon(make_icon(icon_name, 20))
            btn.setIconSize(QSize(18, 18))
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyleSheet(
                "QPushButton { background: rgba(255,255,255,0.95); color: #152B49; border: 1px solid #93C5FD; "
                "border-radius: 5px; padding: 7px 10px; font-weight: 700; font-size: 12px; text-align: left; }"
                "QPushButton:hover { background: #FFF8DC; border-color: #D9A74A; }"
            )
            btn.clicked.connect(lambda _checked=False, idx=target_idx: self.navigate_requested.emit(idx))
            steps_row.addWidget(btn)
        b_layout.addLayout(steps_row)
        root.addWidget(banner)

        # KPI Row
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(10)
        self.kpi_emp = _KpiCard("Nhân sự đang làm việc", "#2563EB")
        self.kpi_today = _KpiCard("Đã chấm công hôm nay", "#059669")
        self.kpi_devices = _KpiCard("Máy chấm công", "#D97706")
        self.kpi_logs = _KpiCard("Tổng bản ghi chấm công", "#7C3AED")
        for card in (self.kpi_emp, self.kpi_today, self.kpi_devices, self.kpi_logs):
            kpi_row.addWidget(card)
        root.addLayout(kpi_row)

        # Bottom split: Device Status + Recent Punches
        body_row = QHBoxLayout()
        body_row.setSpacing(10)

        dev_card = QFrame()
        dev_card.setProperty("class", "Card")
        dev_layout = QVBoxLayout(dev_card)
        dev_layout.setContentsMargins(10, 10, 10, 10)
        dev_title = QLabel("Danh sách Máy chấm công (LAN / ADMS / Giả lập)")
        dev_title.setStyleSheet("font-size: 13px; font-weight: 700; color: #1E4278;")
        dev_layout.addWidget(dev_title)

        self.dev_table = QTableWidget(0, 4)
        self.dev_table.setHorizontalHeaderLabels(["Tên máy chấm công", "Chế độ", "IP / Serial", "Trạng thái"])
        self.dev_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.dev_table.setColumnWidth(1, 82)
        self.dev_table.setColumnWidth(2, 128)
        self.dev_table.setColumnWidth(3, 125)
        self.dev_table.verticalHeader().setVisible(False)
        self.dev_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.dev_table.setAlternatingRowColors(True)
        dev_layout.addWidget(self.dev_table)
        body_row.addWidget(dev_card, 5)

        log_card = QFrame()
        log_card.setProperty("class", "Card")
        log_layout = QVBoxLayout(log_card)
        log_layout.setContentsMargins(10, 10, 10, 10)
        log_title = QLabel("Dữ liệu chấm công vào/ra gần đây nhất")
        log_title.setStyleSheet("font-size: 13px; font-weight: 700; color: #1E4278;")
        log_layout.addWidget(log_title)

        self.log_table = QTableWidget(0, 4)
        self.log_table.setHorizontalHeaderLabels(["Thời gian chấm", "Họ và tên (ID)", "Xác thực", "Nguồn"])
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
        self.lbl_company.setText((company.get("name") or "PHẦN MỀM CHẤM CÔNG RJTIME PRO").upper())
        self.lbl_date.setText(
            f"Hôm nay: {datetime.now().strftime('%d/%m/%Y')}  •  {company.get('address', '')}  •  ĐT: {company.get('phone', '')}"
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
            "Lưu trữ trong SQLite nội bộ",
        )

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

        logs = self.db.list_attendance_logs(limit=25)
        self.log_table.setRowCount(len(logs))
        for r, log in enumerate(logs):
            self.log_table.setItem(r, 0, QTableWidgetItem(log["punch_time"]))
            self.log_table.setItem(r, 1, QTableWidgetItem(f"{log['full_name']} ({log['enroll_id']})"))
            self.log_table.setItem(r, 2, QTableWidgetItem(VERIFY_MODES.get(log["verify_mode"], str(log["verify_mode"]))))
            self.log_table.setItem(r, 3, QTableWidgetItem(log["source"]))
