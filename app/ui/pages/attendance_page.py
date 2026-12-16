"""Trang Dữ liệu chấm công thô, Chấm công bổ sung, Quản lý Nghỉ phép & Ngày lễ."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QDate, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.config import PUNCH_STATES, VERIFY_MODES
from app.database.db import Database
from app.ui.dialogs import HolidayDialog, LeaveDialog, ManualPunchDialog


class AttendancePage(QWidget):
    data_changed = Signal()

    def __init__(self, db: Database, parent=None) -> None:
        super().__init__(parent)
        self.db = db
        self._logs: list[dict[str, Any]] = []
        self._leaves: list[dict[str, Any]] = []
        self._holidays: list[dict[str, Any]] = []
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        title = QLabel("Dữ liệu Giờ chấm gốc, Nghỉ phép & Ngày lễ")
        title.setProperty("class", "PageTitle")
        sub = QLabel("Tra cứu nhật ký vào/ra từ máy chấm công, khai báo quên chấm công, đơn nghỉ phép và lịch nghỉ lễ")
        sub.setProperty("class", "PageSubtitle")
        root.addWidget(title)
        root.addWidget(sub)

        self.tabs = QTabWidget()

        # ==============================================================
        # TAB 1: DỮ LIỆU GIỜ CHẤM GỐC + BỔ SUNG
        # ==============================================================
        tab_logs = QWidget()
        l_layout = QVBoxLayout(tab_logs)

        filter_row = QHBoxLayout()
        today = QDate.currentDate()
        self.from_date = QDateEdit(QDate(today.year(), today.month(), 1))
        self.to_date = QDateEdit(today)
        for de in (self.from_date, self.to_date):
            de.setCalendarPopup(True)
            de.setDisplayFormat("yyyy-MM-dd")

        self.source_combo = QComboBox()
        self.source_combo.addItem("Tất cả nguồn", None)
        for src in ("LAN", "ADMS", "USB", "MANUAL", "SIMULATOR"):
            self.source_combo.addItem(src, src)

        btn_filter = QPushButton("Lọc dữ liệu")
        btn_filter.setProperty("class", "PrimaryButton")
        btn_filter.clicked.connect(self._load_logs)

        btn_manual = QPushButton("+ Chấm công bổ sung")
        btn_manual.setProperty("class", "SuccessButton")
        btn_manual.clicked.connect(self._add_manual_punch)

        btn_del_log = QPushButton("Xóa dòng chọn")
        btn_del_log.setProperty("class", "DangerButton")
        btn_del_log.clicked.connect(self._delete_log)

        filter_row.addWidget(QLabel("Từ ngày:"))
        filter_row.addWidget(self.from_date)
        filter_row.addWidget(QLabel("Đến ngày:"))
        filter_row.addWidget(self.to_date)
        filter_row.addWidget(QLabel("Nguồn:"))
        filter_row.addWidget(self.source_combo)
        filter_row.addWidget(btn_filter)
        filter_row.addStretch()
        filter_row.addWidget(btn_manual)
        filter_row.addWidget(btn_del_log)
        l_layout.addLayout(filter_row)

        self.log_table = QTableWidget(0, 9)
        self.log_table.setHorizontalHeaderLabels([
            "ID", "Mã chấm công", "Mã NV", "Họ và tên", "Phòng ban", "Thời gian chấm", "Trạng thái", "Xác thực", "Nguồn / Ghi chú"
        ])
        self.log_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.log_table.horizontalHeader().setSectionResizeMode(8, QHeaderView.Stretch)
        self.log_table.setColumnWidth(0, 50)
        self.log_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.log_table.setSelectionMode(QTableWidget.SingleSelection)
        self.log_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.log_table.verticalHeader().setVisible(False)
        self.log_table.setAlternatingRowColors(True)
        l_layout.addWidget(self.log_table)
        self.tabs.addTab(tab_logs, "1. Dữ liệu chấm công gốc")

        # ==============================================================
        # TAB 2: NGHỈ PHÉP & CÔNG TÁC
        # ==============================================================
        tab_leaves = QWidget()
        lv_layout = QVBoxLayout(tab_leaves)
        lv_bar = QHBoxLayout()
        btn_add_lv = QPushButton("+ Khai báo Nghỉ phép / Công tác")
        btn_add_lv.setProperty("class", "PrimaryButton")
        btn_add_lv.clicked.connect(self._add_leave)
        btn_del_lv = QPushButton("Xóa đơn nghỉ")
        btn_del_lv.setProperty("class", "DangerButton")
        btn_del_lv.clicked.connect(self._delete_leave)
        lv_bar.addWidget(btn_add_lv)
        lv_bar.addWidget(btn_del_lv)
        lv_bar.addStretch()
        lv_layout.addLayout(lv_bar)

        self.leave_table = QTableWidget(0, 8)
        self.leave_table.setHorizontalHeaderLabels([
            "Mã NV", "Họ và tên", "Phòng ban", "Từ ngày", "Đến ngày", "Loại nghỉ", "Công hưởng", "Lý do"
        ])
        self.leave_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.leave_table.horizontalHeader().setSectionResizeMode(7, QHeaderView.Stretch)
        self.leave_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.leave_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.leave_table.verticalHeader().setVisible(False)
        self.leave_table.setAlternatingRowColors(True)
        lv_layout.addWidget(self.leave_table)
        self.tabs.addTab(tab_leaves, "2. Quản lý Nghỉ phép && Công tác")

        # ==============================================================
        # TAB 3: NGÀY LỄ
        # ==============================================================
        tab_hols = QWidget()
        h_layout = QVBoxLayout(tab_hols)
        h_bar = QHBoxLayout()
        btn_add_h = QPushButton("+ Thêm Ngày lễ")
        btn_add_h.setProperty("class", "PrimaryButton")
        btn_add_h.clicked.connect(self._add_holiday)
        btn_del_h = QPushButton("Xóa Ngày lễ")
        btn_del_h.setProperty("class", "DangerButton")
        btn_del_h.clicked.connect(self._delete_holiday)
        h_bar.addWidget(btn_add_h)
        h_bar.addWidget(btn_del_h)
        h_bar.addStretch()
        h_layout.addLayout(h_bar)

        self.hol_table = QTableWidget(0, 3)
        self.hol_table.setHorizontalHeaderLabels(["Ngày lễ", "Tên ngày lễ", "Tính công lễ"])
        self.hol_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.hol_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.hol_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.hol_table.verticalHeader().setVisible(False)
        self.hol_table.setAlternatingRowColors(True)
        h_layout.addWidget(self.hol_table)
        self.tabs.addTab(tab_hols, "3. Danh mục Ngày lễ")

        root.addWidget(self.tabs, 1)

    def refresh(self) -> None:
        self._load_logs()
        self._load_leaves()
        self._load_holidays()

    def _load_logs(self) -> None:
        self._logs = self.db.list_attendance_logs(
            start_date=self.from_date.date().toString("yyyy-MM-dd"),
            end_date=self.to_date.date().toString("yyyy-MM-dd"),
            source=self.source_combo.currentData(),
            limit=3000,
        )
        self.log_table.setRowCount(len(self._logs))
        for r, log in enumerate(self._logs):
            self.log_table.setItem(r, 0, QTableWidgetItem(str(log["id"])))
            self.log_table.setItem(r, 1, QTableWidgetItem(str(log["enroll_id"])))
            self.log_table.setItem(r, 2, QTableWidgetItem(log["emp_code"]))
            self.log_table.setItem(r, 3, QTableWidgetItem(log["full_name"]))
            self.log_table.setItem(r, 4, QTableWidgetItem(log["department_name"]))
            self.log_table.setItem(r, 5, QTableWidgetItem(log["punch_time"]))
            self.log_table.setItem(r, 6, QTableWidgetItem(PUNCH_STATES.get(log["punch_state"], str(log["punch_state"]))))
            self.log_table.setItem(r, 7, QTableWidgetItem(VERIFY_MODES.get(log["verify_mode"], str(log["verify_mode"]))))
            note_txt = f"[{log['source']}] {log['note']}" if log["note"] else log["source"]
            self.log_table.setItem(r, 8, QTableWidgetItem(note_txt))

    def _load_leaves(self) -> None:
        self._leaves = self.db.list_leave_records()
        self.leave_table.setRowCount(len(self._leaves))
        for r, lv in enumerate(self._leaves):
            self.leave_table.setItem(r, 0, QTableWidgetItem(lv["emp_code"]))
            self.leave_table.setItem(r, 1, QTableWidgetItem(lv["full_name"]))
            self.leave_table.setItem(r, 2, QTableWidgetItem(lv["department_name"]))
            self.leave_table.setItem(r, 3, QTableWidgetItem(lv["start_date"]))
            self.leave_table.setItem(r, 4, QTableWidgetItem(lv["end_date"]))
            self.leave_table.setItem(r, 5, QTableWidgetItem(lv["leave_type"]))
            self.leave_table.setItem(r, 6, QTableWidgetItem(str(lv["work_units"])))
            self.leave_table.setItem(r, 7, QTableWidgetItem(lv["reason"] or ""))

    def _load_holidays(self) -> None:
        self._holidays = self.db.list_holidays()
        self.hol_table.setRowCount(len(self._holidays))
        for r, h in enumerate(self._holidays):
            self.hol_table.setItem(r, 0, QTableWidgetItem(h["holiday_date"]))
            self.hol_table.setItem(r, 1, QTableWidgetItem(h["name"]))
            self.hol_table.setItem(r, 2, QTableWidgetItem("Hưởng 1.0 công" if h["paid"] else "Không hưởng công"))

    def _add_manual_punch(self) -> None:
        emps = self.db.list_employees(active_only=True)
        if not emps:
            QMessageBox.information(self, "Chưa có nhân viên", "Vui lòng thêm nhân viên trước.")
            return
        dlg = ManualPunchDialog(emps, parent=self)
        if dlg.exec():
            inserted, _ = self.db.insert_attendance_logs([dlg.get_data()])
            if inserted:
                self._load_logs()
                self.data_changed.emit()
                QMessageBox.information(self, "Thành công", "Đã lưu giờ chấm công bổ sung.")
            else:
                QMessageBox.warning(self, "Trùng dữ liệu", "Thời điểm chấm công này của nhân viên đã tồn tại.")

    def _delete_log(self) -> None:
        row = self.log_table.currentRow()
        if not (0 <= row < len(self._logs)):
            return
        log = self._logs[row]
        if QMessageBox.question(self, "Xác nhận", f"Xóa lượt chấm '{log['punch_time']}' của {log['full_name']}?") == QMessageBox.Yes:
            self.db.delete_attendance_log(log["id"])
            self._load_logs()
            self.data_changed.emit()

    def _add_leave(self) -> None:
        emps = self.db.list_employees(active_only=True)
        if not emps:
            return
        dlg = LeaveDialog(emps, parent=self)
        if dlg.exec():
            self.db.save_leave_record(dlg.get_data())
            self._load_leaves()
            self.data_changed.emit()

    def _delete_leave(self) -> None:
        row = self.leave_table.currentRow()
        if not (0 <= row < len(self._leaves)):
            return
        lv = self._leaves[row]
        if QMessageBox.question(self, "Xác nhận", f"Xóa đơn nghỉ của {lv['full_name']}?") == QMessageBox.Yes:
            self.db.delete_leave_record(lv["id"])
            self._load_leaves()
            self.data_changed.emit()

    def _add_holiday(self) -> None:
        dlg = HolidayDialog(parent=self)
        if dlg.exec():
            d = dlg.get_data()
            try:
                self.db.save_holiday(d["holiday_date"], d["name"], d["paid"])
                self._load_holidays()
                self.data_changed.emit()
            except Exception as exc:
                QMessageBox.warning(self, "Lỗi thêm ngày lễ", str(exc))

    def _delete_holiday(self) -> None:
        row = self.hol_table.currentRow()
        if not (0 <= row < len(self._holidays)):
            return
        h = self._holidays[row]
        if QMessageBox.question(self, "Xác nhận", f"Xóa ngày lễ '{h['name']}'?") == QMessageBox.Yes:
            self.db.delete_holiday(h["id"])
            self._load_holidays()
            self.data_changed.emit()
