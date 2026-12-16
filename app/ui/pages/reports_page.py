"""Trang Xem công và Xuất báo biểu chuẩn bố cục Ronald Jack Pro.

Bố cục 2 cột đặc trưng của Ronald Jack Pro:
- Cột trái: Cây Phòng ban + Danh sách Nhân viên tích chọn (CheckBox Chọn tất cả / Từng nhân viên)
- Cột phải: Chọn Từ ngày -> Đến ngày + Nút 'Xem công' + 'Xuất lưới ra Excel' + 3 tab báo biểu
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from PySide6.QtCore import QDate, QSize, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QDateEdit,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTreeWidget,
    QTreeWidgetItem,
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
from app.ui.icons import make_icon


class ReportsPage(QWidget):
    def __init__(self, db: Database, parent=None) -> None:
        super().__init__(parent)
        self.db = db
        self.calculator = AttendanceCalculator(db)
        self._selected_dept_id: int | None = None
        self._results: list[dict[str, Any]] = []
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        splitter = QSplitter(Qt.Horizontal)

        # ==============================================================
        # LEFT PANEL: CÂY PHÒNG BAN + DANH SÁCH TÍCH CHỌN NHÂN VIÊN
        # ==============================================================
        left_card = QFrame()
        left_card.setProperty("class", "Card")
        left_card.setMinimumWidth(250)
        left_layout = QVBoxLayout(left_card)
        left_layout.setContentsMargins(8, 8, 8, 8)
        left_layout.setSpacing(6)

        lbl_tree = QLabel("1. Chọn Công ty / Phòng ban")
        lbl_tree.setStyleSheet("font-weight: 700; color: #1E4278;")
        left_layout.addWidget(lbl_tree)

        self.dept_tree = QTreeWidget()
        self.dept_tree.setHeaderHidden(True)
        self.dept_tree.setMaximumHeight(185)
        self.dept_tree.itemClicked.connect(self._on_dept_clicked)
        left_layout.addWidget(self.dept_tree)

        lbl_emps = QLabel("2. Chọn Nhân viên xem công")
        lbl_emps.setStyleSheet("font-weight: 700; color: #1E4278;")
        left_layout.addWidget(lbl_emps)

        self.emp_search = QLineEdit()
        self.emp_search.setPlaceholderText("Tìm nhanh mã NV / họ tên...")
        self.emp_search.textChanged.connect(self._load_employee_checklist)
        left_layout.addWidget(self.emp_search)

        chk_row = QHBoxLayout()
        btn_all = QPushButton("Chọn tất cả")
        btn_all.clicked.connect(lambda: self._check_all(True))
        btn_none = QPushButton("Bỏ chọn")
        btn_none.clicked.connect(lambda: self._check_all(False))
        chk_row.addWidget(btn_all)
        chk_row.addWidget(btn_none)
        left_layout.addLayout(chk_row)

        self.emp_checklist = QListWidget()
        left_layout.addWidget(self.emp_checklist, 1)

        splitter.addWidget(left_card)

        # ==============================================================
        # RIGHT PANEL: THANH LỌC NGÀY + 3 TAB BÁO BIỂU
        # ==============================================================
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(8)

        bar_card = QFrame()
        bar_card.setProperty("class", "Card")
        bar_layout = QHBoxLayout(bar_card)
        bar_layout.setContentsMargins(10, 8, 10, 8)
        bar_layout.setSpacing(8)

        today = QDate.currentDate()
        self.from_date = QDateEdit(QDate(today.year(), today.month(), 1))
        self.to_date = QDateEdit(today)
        for de in (self.from_date, self.to_date):
            de.setCalendarPopup(True)
            de.setDisplayFormat("dd/MM/yyyy")

        btn_calc = QPushButton("Xem công")
        btn_calc.setIcon(make_icon("report", 18))
        btn_calc.setIconSize(QSize(16, 16))
        btn_calc.setProperty("class", "PrimaryButton")
        btn_calc.clicked.connect(self.calculate_and_show)

        btn_export = QPushButton("Xuất lưới ra Excel (.xlsx)")
        btn_export.setIcon(make_icon("excel", 18))
        btn_export.setIconSize(QSize(16, 16))
        btn_export.setProperty("class", "SuccessButton")
        btn_export.clicked.connect(self.export_excel)

        bar_layout.addWidget(QLabel("Từ ngày:"))
        bar_layout.addWidget(self.from_date)
        bar_layout.addWidget(QLabel("Đến ngày:"))
        bar_layout.addWidget(self.to_date)
        bar_layout.addWidget(btn_calc)
        bar_layout.addWidget(btn_export)
        bar_layout.addStretch()
        right_layout.addWidget(bar_card)

        self.lbl_summary_bar = QLabel("Chọn phòng ban / nhân viên bên trái rồi bấm 'Xem công'.")
        self.lbl_summary_bar.setStyleSheet(
            "background: #E8F1FC; border: 1px solid #B3CBE6; border-radius: 4px; "
            "color: #1E4278; font-weight: 700; padding: 5px 10px;"
        )
        right_layout.addWidget(self.lbl_summary_bar)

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
        self.tabs.addTab(self.mat_table, "2. Bảng Công Ma Trận (1-31)")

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

        right_layout.addWidget(self.tabs, 1)
        splitter.addWidget(right_panel)
        splitter.setSizes([285, 1020])
        root.addWidget(splitter, 1)

    def refresh(self) -> None:
        self._load_department_tree()
        self._load_employee_checklist()
        self.calculate_and_show()

    def _load_department_tree(self) -> None:
        depts = self.db.list_departments()
        self.dept_tree.clear()

        company = self.db.get_company_info()
        root_item = QTreeWidgetItem([f"{company.get('name', 'Công ty')} (Tất cả)"])
        root_item.setIcon(0, make_icon("company", 16))
        root_item.setData(0, Qt.UserRole, None)
        self.dept_tree.addTopLevelItem(root_item)

        nodes: dict[int, QTreeWidgetItem] = {}
        for d in depts:
            node = QTreeWidgetItem([f"{d['name']} ({d['employee_count']})"])
            node.setIcon(0, make_icon("department", 16))
            node.setData(0, Qt.UserRole, d["id"])
            nodes[d["id"]] = node

        for d in depts:
            node = nodes[d["id"]]
            pid = d.get("parent_id")
            if pid and pid in nodes:
                nodes[pid].addChild(node)
            else:
                root_item.addChild(node)

        self.dept_tree.expandAll()

    def _on_dept_clicked(self, item: QTreeWidgetItem) -> None:
        self._selected_dept_id = item.data(0, Qt.UserRole)
        self._load_employee_checklist()
        self.calculate_and_show()

    def _load_employee_checklist(self) -> None:
        emps = self.db.list_employees(
            department_id=self._selected_dept_id,
            search=self.emp_search.text(),
            active_only=True,
        )
        self.emp_checklist.clear()
        for e in emps:
            item = QListWidgetItem(f"{e['emp_code']} - {e['full_name']}")
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked)
            item.setData(Qt.UserRole, e["id"])
            self.emp_checklist.addItem(item)

    def _check_all(self, checked: bool) -> None:
        state = Qt.Checked if checked else Qt.Unchecked
        for i in range(self.emp_checklist.count()):
            self.emp_checklist.item(i).setCheckState(state)

    def _checked_employee_ids(self) -> set[int]:
        ids: set[int] = set()
        for i in range(self.emp_checklist.count()):
            item = self.emp_checklist.item(i)
            if item.checkState() == Qt.Checked:
                ids.add(int(item.data(Qt.UserRole)))
        return ids

    def calculate_and_show(self) -> None:
        start_str = self.from_date.date().toString("yyyy-MM-dd")
        end_str = self.to_date.date().toString("yyyy-MM-dd")
        checked_ids = self._checked_employee_ids()

        try:
            all_res = self.calculator.calculate_range(
                start_date=start_str,
                end_date=end_str,
                department_id=self._selected_dept_id,
                save_to_db=True,
            )
        except Exception as exc:
            QMessageBox.warning(self, "Lỗi tính công", str(exc))
            return

        if checked_ids:
            self._results = [r for r in all_res if r["employee_id"] in checked_ids]
        else:
            self._results = []

        self._render_summary()
        self._render_matrix(start_str, end_str)
        self._render_detail()

        total_emps = len({r["employee_id"] for r in self._results})
        total_units = round(sum(float(r.get("work_units") or 0) for r in self._results), 2)
        total_missing = sum(1 for r in self._results if r.get("symbol") == "THIEU")
        total_absent = sum(1 for r in self._results if r.get("symbol") == "V")
        self.lbl_summary_bar.setText(
            f"Kỳ công: {self.from_date.date().toString('dd/MM/yyyy')} → {self.to_date.date().toString('dd/MM/yyyy')}  |  "
            f"Đã chọn: {total_emps} nhân viên  |  Tổng công: {total_units}  |  Vắng: {total_absent} ngày  |  Thiếu chấm: {total_missing}"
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

        self.mat_table.setColumnWidth(0, 70)
        self.mat_table.setColumnWidth(1, 165)
        for col_i in range(2, 2 + len(dates)):
            self.mat_table.setColumnWidth(col_i, 48)
        self.mat_table.setColumnWidth(2 + len(dates), 76)
        self.mat_table.setColumnWidth(3 + len(dates), 62)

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
            c_u.setBackground(QColor("#E8F1FC"))
            self.mat_table.setItem(r, 2 + len(dates), c_u)

            c_o = QTableWidgetItem(f"{item['total_ot_hours']:.1f}")
            c_o.setTextAlignment(Qt.AlignCenter)
            c_o.setBackground(QColor("#E8F1FC"))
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
        if not self._results:
            QMessageBox.information(self, "Chưa có dữ liệu", "Vui lòng tích chọn ít nhất 1 nhân viên bên trái để xuất Excel.")
            return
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
                department_id=self._selected_dept_id,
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
