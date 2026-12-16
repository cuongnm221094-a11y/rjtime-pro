"""Trang Tính công & Xem báo cáo (Tổng hợp tháng, Ma trận 1..31, Chi tiết ngày) + Xuất Excel (.xlsx)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from PySide6.QtCore import QDate, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QFileDialog,
    QFrame,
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

from app.config import EXPORT_DIR
from app.database.db import Database
from app.engine.calculator import (
    AttendanceCalculator,
    build_matrix_report,
    build_monthly_summary,
    weekday_vi,
)
from app.engine.excel_exporter import export_attendance_excel


class ReportsPage(QWidget):
    def __init__(self, db: Database, parent=None) -> None:
        super().__init__(parent)
        self.db = db
        self.calculator = AttendanceCalculator(db)
        self._results: list[dict[str, Any]] = []
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        title = QLabel("Tính công & Xuất Báo cáo Excel")
        title.setProperty("class", "PageTitle")
        sub = QLabel("Tổng hợp ngày công, đi trễ, về sớm, tăng ca (TC1/TC2/TC3), bảng công ma trận theo ngày và xuất Excel chuẩn Ronald Jack Pro")
        sub.setProperty("class", "PageSubtitle")
        root.addWidget(title)
        root.addWidget(sub)

        # Toolbar card
        bar_card = QFrame()
        bar_card.setProperty("class", "Card")
        bar_layout = QHBoxLayout(bar_card)
        bar_layout.setContentsMargins(12, 10, 12, 10)

        today = QDate.currentDate()
        self.from_date = QDateEdit(QDate(today.year(), today.month(), 1))
        self.to_date = QDateEdit(today)
        for de in (self.from_date, self.to_date):
            de.setCalendarPopup(True)
            de.setDisplayFormat("yyyy-MM-dd")

        self.dept_combo = QComboBox()
        self.dept_combo.setMinimumWidth(160)

        btn_calc = QPushButton("Tính công")
        btn_calc.setProperty("class", "PrimaryButton")
        btn_calc.clicked.connect(self.calculate_and_show)

        btn_export = QPushButton("Xuất Excel (.xlsx)")
        btn_export.setProperty("class", "SuccessButton")
        btn_export.clicked.connect(self.export_excel)

        bar_layout.addWidget(QLabel("Từ ngày:"))
        bar_layout.addWidget(self.from_date)
        bar_layout.addWidget(QLabel("Đến ngày:"))
        bar_layout.addWidget(self.to_date)
        bar_layout.addWidget(QLabel("Phòng ban:"))
        bar_layout.addWidget(self.dept_combo)
        bar_layout.addStretch()
        bar_layout.addWidget(btn_calc)
        bar_layout.addWidget(btn_export)
        root.addWidget(bar_card)

        self.lbl_summary_bar = QLabel("Bấm 'Tính công & Xem bảng công' để tính toán theo dữ liệu mới nhất.")
        self.lbl_summary_bar.setStyleSheet("color: #1E3A5F; font-weight: 600; padding: 2px 4px;")
        root.addWidget(self.lbl_summary_bar)

        # Report tabs
        self.tabs = QTabWidget()

        # Tab 1: Tổng hợp tháng
        self.sum_table = QTableWidget(0, 16)
        self.sum_table.setHorizontalHeaderLabels([
            "Mã NV", "Họ và tên", "Phòng ban", "Tổng công", "Giờ làm",
            "Trễ (p)", "Lần trễ", "Sớm (p)", "Lần sớm",
            "TC1 (h)", "TC2 (h)", "TC3 (h)", "Phép (P)", "Công tác", "Lễ (L)", "Vắng / Thiếu"
        ])
        self.sum_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.sum_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.sum_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.sum_table.verticalHeader().setVisible(False)
        self.sum_table.setAlternatingRowColors(True)
        self.tabs.addTab(self.sum_table, "1. Bảng Tổng Hợp Công")

        # Tab 2: Bảng công ma trận 1..31
        self.mat_table = QTableWidget(0, 5)
        self.mat_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.mat_table.verticalHeader().setVisible(False)
        self.tabs.addTab(self.mat_table, "2. Bảng Công Ma Trận Theo Ngày")

        # Tab 3: Chi tiết từng ngày
        self.det_table = QTableWidget(0, 17)
        self.det_table.setHorizontalHeaderLabels([
            "Ngày", "Thứ", "Mã NV", "Họ và tên", "Ca",
            "Vào 1", "Ra 1", "Vào 2", "Ra 2", "Trễ (p)", "Sớm (p)",
            "Giờ làm", "Công", "TC1", "TC2", "Ký hiệu", "Ghi chú"
        ])
        self.det_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.det_table.horizontalHeader().setSectionResizeMode(16, QHeaderView.Stretch)
        self.det_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.det_table.verticalHeader().setVisible(False)
        self.det_table.setAlternatingRowColors(True)
        self.tabs.addTab(self.det_table, "3. Chi Tiết Chấm Công Từng Ngày")

        root.addWidget(self.tabs, 1)

    def refresh(self) -> None:
        current_dept = self.dept_combo.currentData()
        self.dept_combo.clear()
        self.dept_combo.addItem("Tất cả phòng ban", None)
        for d in self.db.list_departments():
            self.dept_combo.addItem(f"{d['code']} - {d['name']}", d["id"])
        if current_dept is not None:
            idx = self.dept_combo.findData(current_dept)
            if idx >= 0:
                self.dept_combo.setCurrentIndex(idx)
        self.calculate_and_show()

    def calculate_and_show(self) -> None:
        start_str = self.from_date.date().toString("yyyy-MM-dd")
        end_str = self.to_date.date().toString("yyyy-MM-dd")
        dept_id = self.dept_combo.currentData()

        try:
            self._results = self.calculator.calculate_range(
                start_date=start_str,
                end_date=end_str,
                department_id=dept_id,
                save_to_db=True,
            )
        except Exception as exc:
            QMessageBox.warning(self, "Lỗi tính công", str(exc))
            return

        self._render_summary()
        self._render_matrix(start_str, end_str)
        self._render_detail()

        total_emps = len({r["employee_id"] for r in self._results})
        total_units = round(sum(float(r.get("work_units") or 0) for r in self._results), 2)
        total_missing = sum(1 for r in self._results if r.get("symbol") == "THIEU")
        total_absent = sum(1 for r in self._results if r.get("symbol") == "V")
        self.lbl_summary_bar.setText(
            f"Kỳ công {start_str} → {end_str}  |  {total_emps} nhân viên  |  "
            f"Tổng công: {total_units}  |  Vắng: {total_absent} ngày  |  Thiếu lượt chấm: {total_missing}"
        )

    def _render_summary(self) -> None:
        rows = build_monthly_summary(self._results)
        self.sum_table.setRowCount(len(rows))
        for r, item in enumerate(rows):
            vals = [
                item["emp_code"], item["full_name"], item["department_name"],
                f"{item['total_work_units']:.2f}", f"{item['total_worked_hours']:.1f}",
                str(item["total_late_minutes"]), str(item["late_count"]),
                str(item["total_early_minutes"]), str(item["early_count"]),
                f"{item['total_ot_weekday']:.1f}", f"{item['total_ot_weekend']:.1f}",
                f"{item['total_ot_holiday']:.1f}", f"{item['leave_days']:.1f}",
                f"{item['business_trip_days']:.1f}", f"{item['holiday_days']:.1f}",
                f"{item['absent_days']}V / {item['missing_punch_days']}T",
            ]
            for c, txt in enumerate(vals):
                cell = QTableWidgetItem(txt)
                if c not in (1, 2):
                    cell.setTextAlignment(Qt.AlignCenter)
                if c == 15 and (item["absent_days"] > 0 or item["missing_punch_days"] > 0):
                    cell.setBackground(QColor("#FEE2E2"))
                    cell.setForeground(QColor("#B91C1C"))
                self.sum_table.setItem(r, c, cell)

    def _render_matrix(self, start_str: str, end_str: str) -> None:
        dates, rows = build_matrix_report(self._results, start_str, end_str)
        headers = ["Mã NV", "Họ và tên"]
        for d in dates:
            day_num = d.split("-")[2]
            wd = weekday_vi(d).replace("Thứ ", "T").replace("Chủ nhật", "CN")
            headers.append(f"{day_num}\n{wd}")
        headers.extend(["Tổng công", "TC (h)"])

        self.mat_table.setColumnCount(len(headers))
        self.mat_table.setHorizontalHeaderLabels(headers)
        self.mat_table.setRowCount(len(rows))

        self.mat_table.setColumnWidth(0, 75)
        self.mat_table.setColumnWidth(1, 185)
        for col_i in range(2, 2 + len(dates)):
            self.mat_table.setColumnWidth(col_i, 44)
        self.mat_table.setColumnWidth(2 + len(dates), 78)
        self.mat_table.setColumnWidth(3 + len(dates), 64)

        for r, item in enumerate(rows):
            self.mat_table.setItem(r, 0, QTableWidgetItem(item["emp_code"]))
            self.mat_table.setItem(r, 1, QTableWidgetItem(item["full_name"]))
            for idx, d in enumerate(dates, start=2):
                sym = item["days"].get(d, "")
                cell = QTableWidgetItem(sym)
                cell.setTextAlignment(Qt.AlignCenter)
                if sym == "V":
                    cell.setBackground(QColor("#FEE2E2"))
                    cell.setForeground(QColor("#B91C1C"))
                elif sym == "THIEU":
                    cell.setBackground(QColor("#FEF3C7"))
                    cell.setForeground(QColor("#B45309"))
                elif sym in ("P", "P/2", "CT"):
                    cell.setBackground(QColor("#DBEAFE"))
                    cell.setForeground(QColor("#1D4ED8"))
                elif sym.startswith("L") or sym == "TC2":
                    cell.setBackground(QColor("#DCFCE7"))
                    cell.setForeground(QColor("#15803D"))
                elif sym in ("CN", "OFF"):
                    cell.setBackground(QColor("#F1F5F9"))
                    cell.setForeground(QColor("#64748B"))
                self.mat_table.setItem(r, idx, cell)

            c_u = QTableWidgetItem(f"{item['total_work_units']:.2f}")
            c_u.setTextAlignment(Qt.AlignCenter)
            c_u.setBackground(QColor("#EBF4FF"))
            self.mat_table.setItem(r, 2 + len(dates), c_u)

            c_o = QTableWidgetItem(f"{item['total_ot_hours']:.1f}")
            c_o.setTextAlignment(Qt.AlignCenter)
            c_o.setBackground(QColor("#EBF4FF"))
            self.mat_table.setItem(r, 3 + len(dates), c_o)

    def _render_detail(self) -> None:
        self.det_table.setRowCount(len(self._results))
        for r, item in enumerate(self._results):
            vals = [
                item["work_date"], weekday_vi(item["work_date"]), item["emp_code"], item["full_name"],
                item["shift_code"], item["in_time_1"], item["out_time_1"], item["in_time_2"], item["out_time_2"],
                str(item["late_minutes"]), str(item["early_minutes"]),
                f"{item['worked_hours']:.2f}", f"{item['work_units']:.2f}",
                f"{item['ot_weekday_hours']:.1f}", f"{item['ot_weekend_hours']:.1f}",
                item["symbol"], item["note"],
            ]
            sym = item["symbol"]
            for c, txt in enumerate(vals):
                cell = QTableWidgetItem(txt)
                if c not in (3, 16):
                    cell.setTextAlignment(Qt.AlignCenter)
                if sym == "V":
                    cell.setBackground(QColor("#FEE2E2"))
                elif sym == "THIEU":
                    cell.setBackground(QColor("#FEF3C7"))
                elif sym in ("P", "CT"):
                    cell.setBackground(QColor("#DBEAFE"))
                self.det_table.setItem(r, c, cell)

    def export_excel(self) -> None:
        if not self._results:
            self.calculate_and_show()
        start_str = self.from_date.date().toString("yyyy-MM-dd")
        end_str = self.to_date.date().toString("yyyy-MM-dd")
        default_name = f"BangChamCong_{start_str}_den_{end_str}_{datetime.now().strftime('%H%M')}.xlsx"
        dest, _ = QFileDialog.getSaveFileName(
            self,
            "Lưu Báo cáo Chấm công Excel",
            str(Path(EXPORT_DIR) / default_name),
            "Excel Workbook (*.xlsx)",
        )
        if not dest:
            return
        if not dest.lower().endswith(".xlsx"):
            dest += ".xlsx"

        try:
            raw_logs = self.db.list_attendance_logs(
                start_date=start_str,
                end_date=end_str,
                department_id=self.dept_combo.currentData(),
                limit=50000,
            )
            out_path = export_attendance_excel(
                dest_path=dest,
                company=self.db.get_company_info(),
                results=self._results,
                raw_logs=raw_logs,
                start_date=start_str,
                end_date=end_str,
            )
            QMessageBox.information(
                self,
                "Xuất Excel thành công",
                f"Đã xuất báo cáo 4 sheet chuẩn Ronald Jack Pro tại:\n{out_path}",
            )
        except Exception as exc:
            QMessageBox.critical(self, "Lỗi xuất Excel", str(exc))
