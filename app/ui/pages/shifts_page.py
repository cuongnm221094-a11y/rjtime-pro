"""Trang Khai báo Ca làm việc & Lịch trình tuần + Gán lịch hàng loạt cho nhân viên."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.database.db import Database
from app.ui.dialogs import ScheduleDialog, ShiftDialog


class ShiftsPage(QWidget):
    data_changed = Signal()

    def __init__(self, db: Database, parent=None) -> None:
        super().__init__(parent)
        self.db = db
        self._shifts: list[dict[str, Any]] = []
        self._schedules: list[dict[str, Any]] = []
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        title = QLabel("Khai báo Ca làm việc & Sắp xếp Lịch trình")
        title.setProperty("class", "PageTitle")
        sub = QLabel("Thiết lập Ca hành chính, Ca gãy 4 lần chấm, Ca qua đêm, quy định ân hạn trễ/sớm và gán lịch cho nhân viên")
        sub.setProperty("class", "PageSubtitle")
        root.addWidget(title)
        root.addWidget(sub)

        self.tabs = QTabWidget()

        # ==============================================================
        # TAB 1: CA LÀM VIỆC
        # ==============================================================
        tab_shifts = QWidget()
        s_layout = QVBoxLayout(tab_shifts)

        s_bar = QHBoxLayout()
        btn_add_s = QPushButton("+ Thêm ca làm việc")
        btn_add_s.setProperty("class", "PrimaryButton")
        btn_add_s.clicked.connect(self._add_shift)
        btn_edit_s = QPushButton("Sửa ca")
        btn_edit_s.clicked.connect(self._edit_shift)
        btn_del_s = QPushButton("Xóa ca")
        btn_del_s.setProperty("class", "DangerButton")
        btn_del_s.clicked.connect(self._delete_shift)
        for b in (btn_add_s, btn_edit_s, btn_del_s):
            s_bar.addWidget(b)
        s_bar.addStretch()
        s_layout.addLayout(s_bar)

        self.shift_table = QTableWidget(0, 10)
        self.shift_table.setHorizontalHeaderLabels([
            "Mã ca", "Tên ca làm việc", "Vào - Ra", "Nghỉ giữa ca", "Loại ca",
            "Ân hạn trễ", "Ân hạn sớm", "Tính TC sau", "Giờ chuẩn", "Công chuẩn"
        ])
        self.shift_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.shift_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.shift_table.setSelectionMode(QTableWidget.SingleSelection)
        self.shift_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.shift_table.verticalHeader().setVisible(False)
        self.shift_table.setAlternatingRowColors(True)
        self.shift_table.itemDoubleClicked.connect(lambda _: self._edit_shift())
        s_layout.addWidget(self.shift_table)
        self.tabs.addTab(tab_shifts, "1. Danh mục Ca làm việc")

        # ==============================================================
        # TAB 2: LỊCH TRÌNH TUẦN
        # ==============================================================
        tab_scheds = QWidget()
        sc_layout = QVBoxLayout(tab_scheds)

        sc_bar = QHBoxLayout()
        btn_add_sc = QPushButton("+ Thêm lịch trình")
        btn_add_sc.setProperty("class", "PrimaryButton")
        btn_add_sc.clicked.connect(self._add_schedule)
        btn_edit_sc = QPushButton("Sửa lịch trình")
        btn_edit_sc.clicked.connect(self._edit_schedule)
        btn_del_sc = QPushButton("Xóa lịch trình")
        btn_del_sc.setProperty("class", "DangerButton")
        btn_del_sc.clicked.connect(self._delete_schedule)
        for b in (btn_add_sc, btn_edit_sc, btn_del_sc):
            sc_bar.addWidget(b)
        sc_bar.addStretch()
        sc_layout.addLayout(sc_bar)

        self.sched_table = QTableWidget(0, 9)
        self.sched_table.setHorizontalHeaderLabels([
            "Tên lịch trình", "Tự nhận ca", "T2", "T3", "T4", "T5", "T6", "T7", "CN"
        ])
        self.sched_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.sched_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.sched_table.setSelectionMode(QTableWidget.SingleSelection)
        self.sched_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.sched_table.verticalHeader().setVisible(False)
        self.sched_table.setAlternatingRowColors(True)
        self.sched_table.itemDoubleClicked.connect(lambda _: self._edit_schedule())
        sc_layout.addWidget(self.sched_table)
        self.tabs.addTab(tab_scheds, "2. Lịch trình theo Thứ")

        # ==============================================================
        # TAB 3: SẮP XẾP LỊCH CHO NHÂN VIÊN
        # ==============================================================
        tab_assign = QWidget()
        a_layout = QVBoxLayout(tab_assign)

        top_assign = QHBoxLayout()
        top_assign.addWidget(QLabel("Chọn Lịch trình áp dụng:"))
        self.assign_sched_combo = QComboBox()
        self.assign_sched_combo.setMinimumWidth(280)
        top_assign.addWidget(self.assign_sched_combo)

        btn_sel_all = QPushButton("Chọn tất cả")
        btn_sel_all.clicked.connect(lambda: self._check_all_emps(True))
        btn_unsel_all = QPushButton("Bỏ chọn")
        btn_unsel_all.clicked.connect(lambda: self._check_all_emps(False))

        btn_apply = QPushButton("Áp dụng lịch cho nhân viên đã chọn")
        btn_apply.setProperty("class", "SuccessButton")
        btn_apply.clicked.connect(self._apply_schedule)

        top_assign.addWidget(btn_sel_all)
        top_assign.addWidget(btn_unsel_all)
        top_assign.addWidget(btn_apply)
        top_assign.addStretch()
        a_layout.addLayout(top_assign)

        self.emp_list = QListWidget()
        a_layout.addWidget(self.emp_list)
        self.tabs.addTab(tab_assign, "3. Sắp xếp Lịch cho Nhân viên")

        root.addWidget(self.tabs, 1)

    def refresh(self) -> None:
        self._shifts = self.db.list_shifts()
        shift_map = {s["id"]: s["code"] for s in self._shifts}

        self.shift_table.setRowCount(len(self._shifts))
        for r, s in enumerate(self._shifts):
            self.shift_table.setItem(r, 0, QTableWidgetItem(s["code"]))
            self.shift_table.setItem(r, 1, QTableWidgetItem(s["name"]))
            self.shift_table.setItem(r, 2, QTableWidgetItem(f"{s['start_time']} - {s['end_time']}"))
            brk = f"{s['break_start']} - {s['break_end']}" if s.get("break_start") and s.get("break_end") else "Không"
            self.shift_table.setItem(r, 3, QTableWidgetItem(brk))
            kind_parts = []
            if s.get("is_overnight"):
                kind_parts.append("Qua đêm")
            if s.get("require_break_punches"):
                kind_parts.append("Ca gãy 4 lần")
            if not kind_parts:
                kind_parts.append("Ca thường")
            self.shift_table.setItem(r, 4, QTableWidgetItem(", ".join(kind_parts)))
            self.shift_table.setItem(r, 5, QTableWidgetItem(f"{s['late_grace_min']} phút"))
            self.shift_table.setItem(r, 6, QTableWidgetItem(f"{s['early_grace_min']} phút"))
            self.shift_table.setItem(r, 7, QTableWidgetItem(f"{s['ot_after_min']} phút"))
            self.shift_table.setItem(r, 8, QTableWidgetItem(f"{s['standard_hours']}h"))
            self.shift_table.setItem(r, 9, QTableWidgetItem(str(s["standard_work_units"])))

        self._schedules = self.db.list_schedules()
        self.sched_table.setRowCount(len(self._schedules))
        self.assign_sched_combo.clear()
        for r, sc in enumerate(self._schedules):
            self.assign_sched_combo.addItem(sc["name"], sc["id"])
            self.sched_table.setItem(r, 0, QTableWidgetItem(sc["name"]))
            self.sched_table.setItem(r, 1, QTableWidgetItem("Có" if sc["auto_detect_shift"] else "Không"))
            day_keys = ("mon_shift_id", "tue_shift_id", "wed_shift_id", "thu_shift_id", "fri_shift_id", "sat_shift_id", "sun_shift_id")
            for idx, key in enumerate(day_keys, start=2):
                sid = sc.get(key)
                self.sched_table.setItem(r, idx, QTableWidgetItem(shift_map.get(sid, "Nghỉ")))

        # Danh sách nhân viên để gán lịch
        self.emp_list.clear()
        for e in self.db.list_employees(active_only=True):
            item = QListWidgetItem(
                f"{e['emp_code']} - {e['full_name']}  |  {e['department_name']}  |  Lịch hiện tại: {e['schedule_name']}"
            )
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Unchecked)
            item.setData(Qt.UserRole, e["id"])
            self.emp_list.addItem(item)

    def _add_shift(self) -> None:
        dlg = ShiftDialog(parent=self)
        if dlg.exec():
            try:
                self.db.save_shift(dlg.get_data())
                self.refresh()
                self.data_changed.emit()
            except Exception as exc:
                QMessageBox.warning(self, "Lỗi lưu ca", str(exc))

    def _edit_shift(self) -> None:
        row = self.shift_table.currentRow()
        if not (0 <= row < len(self._shifts)):
            QMessageBox.information(self, "Chọn ca", "Vui lòng chọn một ca làm việc để sửa.")
            return
        sh = self._shifts[row]
        dlg = ShiftDialog(shift=sh, parent=self)
        if dlg.exec():
            try:
                self.db.save_shift(dlg.get_data(), shift_id=sh["id"])
                self.refresh()
                self.data_changed.emit()
            except Exception as exc:
                QMessageBox.warning(self, "Lỗi cập nhật ca", str(exc))

    def _delete_shift(self) -> None:
        row = self.shift_table.currentRow()
        if not (0 <= row < len(self._shifts)):
            return
        sh = self._shifts[row]
        if QMessageBox.question(self, "Xác nhận", f"Xóa ca làm việc '{sh['name']}'?") == QMessageBox.Yes:
            self.db.delete_shift(sh["id"])
            self.refresh()
            self.data_changed.emit()

    def _add_schedule(self) -> None:
        dlg = ScheduleDialog(self._shifts, parent=self)
        if dlg.exec():
            try:
                self.db.save_schedule(dlg.get_data())
                self.refresh()
                self.data_changed.emit()
            except Exception as exc:
                QMessageBox.warning(self, "Lỗi lưu lịch trình", str(exc))

    def _edit_schedule(self) -> None:
        row = self.sched_table.currentRow()
        if not (0 <= row < len(self._schedules)):
            QMessageBox.information(self, "Chọn lịch trình", "Vui lòng chọn một lịch trình để sửa.")
            return
        sc = self._schedules[row]
        dlg = ScheduleDialog(self._shifts, sched=sc, parent=self)
        if dlg.exec():
            try:
                self.db.save_schedule(dlg.get_data(), schedule_id=sc["id"])
                self.refresh()
                self.data_changed.emit()
            except Exception as exc:
                QMessageBox.warning(self, "Lỗi cập nhật", str(exc))

    def _delete_schedule(self) -> None:
        row = self.sched_table.currentRow()
        if not (0 <= row < len(self._schedules)):
            return
        sc = self._schedules[row]
        if QMessageBox.question(self, "Xác nhận", f"Xóa lịch trình '{sc['name']}'?") == QMessageBox.Yes:
            self.db.delete_schedule(sc["id"])
            self.refresh()
            self.data_changed.emit()

    def _check_all_emps(self, checked: bool) -> None:
        state = Qt.Checked if checked else Qt.Unchecked
        for i in range(self.emp_list.count()):
            self.emp_list.item(i).setCheckState(state)

    def _apply_schedule(self) -> None:
        sched_id = self.assign_sched_combo.currentData()
        if not sched_id:
            return
        selected_ids = [
            self.emp_list.item(i).data(Qt.UserRole)
            for i in range(self.emp_list.count())
            if self.emp_list.item(i).checkState() == Qt.Checked
        ]
        if not selected_ids:
            QMessageBox.information(self, "Chưa chọn nhân viên", "Hãy tích chọn ít nhất 1 nhân viên để gán lịch.")
            return
        updated = self.db.assign_schedule_to_employees(selected_ids, sched_id)
        self.refresh()
        self.data_changed.emit()
        QMessageBox.information(self, "Đã gán lịch trình", f"Đã cập nhật lịch trình cho {updated} nhân viên.")
