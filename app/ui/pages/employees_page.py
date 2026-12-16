"""Trang Quản lý Nhân sự & Cây Phòng ban (giống bố cục Tổ chức của Ronald Jack Pro)."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.database.db import Database
from app.ui.dialogs import CompanyDialog, DepartmentDialog, EmployeeDialog


class EmployeesPage(QWidget):
    data_changed = Signal()

    def __init__(self, db: Database, parent=None) -> None:
        super().__init__(parent)
        self.db = db
        self._selected_dept_id: int | None = None
        self._departments: list[dict[str, Any]] = []
        self._employees: list[dict[str, Any]] = []
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        # Header
        header_row = QHBoxLayout()
        tbox = QVBoxLayout()
        title = QLabel("Quản lý Công ty, Phòng ban & Nhân viên")
        title.setProperty("class", "PageTitle")
        sub = QLabel("Tổ chức sơ đồ phòng ban và khai báo mã chấm công (Enroll ID) tương ứng với thiết bị Ronald Jack")
        sub.setProperty("class", "PageSubtitle")
        tbox.addWidget(title)
        tbox.addWidget(sub)
        header_row.addLayout(tbox)
        header_row.addStretch()

        btn_company = QPushButton("Thông tin công ty")
        btn_company.clicked.connect(self._edit_company)
        header_row.addWidget(btn_company)
        root.addLayout(header_row)

        splitter = QSplitter(Qt.Horizontal)

        # LEFT: Department Tree
        left_card = QFrame()
        left_card.setProperty("class", "Card")
        left_layout = QVBoxLayout(left_card)
        left_layout.setContentsMargins(10, 10, 10, 10)

        left_header = QLabel("Sơ đồ Phòng ban")
        left_header.setStyleSheet("font-weight: 700; color: #1E3A5F; font-size: 14px;")
        left_layout.addWidget(left_header)

        dept_btns = QHBoxLayout()
        btn_add_d = QPushButton("+ Thêm")
        btn_add_d.setProperty("class", "PrimaryButton")
        btn_add_d.clicked.connect(self._add_department)
        btn_edit_d = QPushButton("Sửa")
        btn_edit_d.clicked.connect(self._edit_department)
        btn_del_d = QPushButton("Xóa")
        btn_del_d.setProperty("class", "DangerButton")
        btn_del_d.clicked.connect(self._delete_department)
        for b in (btn_add_d, btn_edit_d, btn_del_d):
            dept_btns.addWidget(b)
        left_layout.addLayout(dept_btns)

        self.dept_tree = QTreeWidget()
        self.dept_tree.setHeaderHidden(True)
        self.dept_tree.itemClicked.connect(self._on_dept_clicked)
        left_layout.addWidget(self.dept_tree)
        splitter.addWidget(left_card)

        # RIGHT: Employee Table
        right_card = QFrame()
        right_card.setProperty("class", "Card")
        right_layout = QVBoxLayout(right_card)
        right_layout.setContentsMargins(12, 10, 12, 10)

        bar = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Tìm theo Mã NV, Mã chấm công, Họ tên, Số thẻ...")
        self.search_edit.textChanged.connect(self._load_employees)
        bar.addWidget(self.search_edit, 1)

        btn_add_e = QPushButton("+ Thêm nhân viên")
        btn_add_e.setProperty("class", "PrimaryButton")
        btn_add_e.clicked.connect(self._add_employee)

        btn_edit_e = QPushButton("Sửa")
        btn_edit_e.clicked.connect(self._edit_employee)

        btn_del_e = QPushButton("Xóa")
        btn_del_e.setProperty("class", "DangerButton")
        btn_del_e.clicked.connect(self._delete_employee)

        for b in (btn_add_e, btn_edit_e, btn_del_e):
            bar.addWidget(b)
        right_layout.addLayout(bar)

        self.emp_table = QTableWidget(0, 8)
        self.emp_table.setHorizontalHeaderLabels([
            "ID Máy", "Mã NV", "Họ và tên", "Phòng ban", "Chức vụ", "Mã thẻ", "Lịch trình", "Trạng thái"
        ])
        self.emp_table.setColumnWidth(0, 62)
        self.emp_table.setColumnWidth(1, 68)
        self.emp_table.setColumnWidth(2, 175)
        self.emp_table.setColumnWidth(3, 175)
        self.emp_table.setColumnWidth(4, 130)
        self.emp_table.setColumnWidth(5, 85)
        self.emp_table.setColumnWidth(6, 170)
        self.emp_table.setColumnWidth(7, 105)
        self.emp_table.horizontalHeader().setStretchLastSection(True)
        self.emp_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.emp_table.setSelectionMode(QTableWidget.SingleSelection)
        self.emp_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.emp_table.verticalHeader().setVisible(False)
        self.emp_table.setAlternatingRowColors(True)
        self.emp_table.itemDoubleClicked.connect(lambda _: self._edit_employee())
        right_layout.addWidget(self.emp_table)

        splitter.addWidget(right_card)
        splitter.setSizes([280, 720])
        root.addWidget(splitter, 1)

    def refresh(self) -> None:
        self._load_departments()
        self._load_employees()

    def _load_departments(self) -> None:
        self._departments = self.db.list_departments()
        self.dept_tree.clear()

        company = self.db.get_company_info()
        root_item = QTreeWidgetItem([f"{company.get('name', 'Công ty')} (Tất cả)"])
        root_item.setData(0, Qt.UserRole, None)
        self.dept_tree.addTopLevelItem(root_item)

        items_by_id: dict[int, QTreeWidgetItem] = {}
        for d in self._departments:
            node = QTreeWidgetItem([f"{d['name']} ({d['employee_count']})"])
            node.setData(0, Qt.UserRole, d["id"])
            items_by_id[d["id"]] = node

        for d in self._departments:
            node = items_by_id[d["id"]]
            parent_id = d.get("parent_id")
            if parent_id and parent_id in items_by_id:
                items_by_id[parent_id].addChild(node)
            else:
                root_item.addChild(node)

        self.dept_tree.expandAll()

    def _load_employees(self) -> None:
        self._employees = self.db.list_employees(
            department_id=self._selected_dept_id,
            search=self.search_edit.text(),
        )
        self.emp_table.setRowCount(len(self._employees))
        for r, e in enumerate(self._employees):
            self.emp_table.setItem(r, 0, QTableWidgetItem(str(e["enroll_id"])))
            self.emp_table.setItem(r, 1, QTableWidgetItem(e["emp_code"]))
            self.emp_table.setItem(r, 2, QTableWidgetItem(e["full_name"]))
            self.emp_table.setItem(r, 3, QTableWidgetItem(e["department_name"]))
            self.emp_table.setItem(r, 4, QTableWidgetItem(e["position"] or ""))
            self.emp_table.setItem(r, 5, QTableWidgetItem(e["card_no"] or ""))
            self.emp_table.setItem(r, 6, QTableWidgetItem(e["schedule_name"]))
            st_item = QTableWidgetItem("Đang làm việc" if e["active"] else "Đã nghỉ việc")
            st_item.setForeground(Qt.darkGreen if e["active"] else Qt.gray)
            self.emp_table.setItem(r, 7, st_item)

    def _on_dept_clicked(self, item: QTreeWidgetItem) -> None:
        self._selected_dept_id = item.data(0, Qt.UserRole)
        self._load_employees()

    def _edit_company(self) -> None:
        dlg = CompanyDialog(self.db.get_company_info(), parent=self)
        if dlg.exec():
            data = dlg.get_data()
            self.db.update_company_info(data["name"], data["address"], data["phone"], data["tax_code"])
            self.refresh()
            self.data_changed.emit()

    def _add_department(self) -> None:
        dlg = DepartmentDialog(self._departments, parent=self)
        if dlg.exec():
            d = dlg.get_data()
            try:
                self.db.save_department(d["code"], d["name"], d["parent_id"])
                self.refresh()
                self.data_changed.emit()
            except Exception as exc:
                QMessageBox.warning(self, "Lỗi lưu phòng ban", str(exc))

    def _edit_department(self) -> None:
        if self._selected_dept_id is None:
            QMessageBox.information(self, "Chọn phòng ban", "Vui lòng chọn một phòng ban trong cây để sửa.")
            return
        dept = next((d for d in self._departments if d["id"] == self._selected_dept_id), None)
        if not dept:
            return
        dlg = DepartmentDialog(self._departments, dept=dept, parent=self)
        if dlg.exec():
            d = dlg.get_data()
            try:
                self.db.save_department(d["code"], d["name"], d["parent_id"], dept_id=dept["id"])
                self.refresh()
                self.data_changed.emit()
            except Exception as exc:
                QMessageBox.warning(self, "Lỗi cập nhật", str(exc))

    def _delete_department(self) -> None:
        if self._selected_dept_id is None:
            QMessageBox.information(self, "Chọn phòng ban", "Vui lòng chọn một phòng ban để xóa.")
            return
        if QMessageBox.question(self, "Xác nhận", "Xóa phòng ban đã chọn? (Nhân viên sẽ chuyển về 'Chưa phân phòng').") == QMessageBox.Yes:
            self.db.delete_department(self._selected_dept_id)
            self._selected_dept_id = None
            self.refresh()
            self.data_changed.emit()

    def _selected_employee(self) -> dict[str, Any] | None:
        row = self.emp_table.currentRow()
        if 0 <= row < len(self._employees):
            return self._employees[row]
        QMessageBox.information(self, "Chưa chọn nhân viên", "Vui lòng chọn một nhân viên trong bảng.")
        return None

    def _add_employee(self) -> None:
        dlg = EmployeeDialog(self._departments, self.db.list_schedules(), parent=self)
        if dlg.exec():
            try:
                self.db.save_employee(dlg.get_data())
                self.refresh()
                self.data_changed.emit()
            except Exception as exc:
                QMessageBox.warning(self, "Lỗi thêm nhân viên", f"Mã chấm công hoặc Mã NV có thể bị trùng.\n{exc}")

    def _edit_employee(self) -> None:
        emp = self._selected_employee()
        if not emp:
            return
        dlg = EmployeeDialog(self._departments, self.db.list_schedules(), emp=emp, parent=self)
        if dlg.exec():
            try:
                self.db.save_employee(dlg.get_data(), employee_id=emp["id"])
                self.refresh()
                self.data_changed.emit()
            except Exception as exc:
                QMessageBox.warning(self, "Lỗi cập nhật", str(exc))

    def _delete_employee(self) -> None:
        emp = self._selected_employee()
        if not emp:
            return
        if QMessageBox.question(self, "Xác nhận xóa", f"Xóa nhân viên '{emp['full_name']}'?") == QMessageBox.Yes:
            self.db.delete_employee(emp["id"])
            self.refresh()
            self.data_changed.emit()
