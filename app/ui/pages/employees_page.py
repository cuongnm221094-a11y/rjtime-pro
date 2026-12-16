"""Trang Quản lý Nhân viên & Phòng ban chuẩn Ronald Jack Pro.

Tính năng nổi bật:
- Lưu trữ toàn bộ danh sách nhân sự tải từ máy chấm công vào CSDL SQLite trên máy tính.
- Khóa cứng ID chấm công (enroll_id) không thể thay đổi sau khi tải về / đã tạo.
- Form chỉnh sửa nhanh ngay dưới bảng: sửa Mã nhân viên, Họ và tên, Tên hiển thị trên máy (không dấu),
  Phòng ban, Chức vụ, Mã thẻ, Lịch trình.
- Tích chọn nhiều nhân viên (hoặc lọc nhanh nhân viên vừa chỉnh sửa) để đẩy ngược thông tin lên máy chấm công
  (bảo toàn tuyệt đối dữ liệu vân tay/khuôn mặt đã đăng ký trên máy).
"""

from __future__ import annotations

from typing import Any, Callable

from PySide6.QtCore import QSize, Qt, QThread, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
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

from app.config import vietnamese_to_ascii
from app.database.db import Database
from app.devices.zk_lan import DeviceConnector
from app.ui.dialogs import CompanyDialog, DepartmentDialog, EmployeeDialog
from app.ui.icons import make_icon


class _EmpSyncWorker(QThread):
    succeeded = Signal(str)
    failed = Signal(str)

    def __init__(self, fn: Callable[[], str]) -> None:
        super().__init__()
        self.fn = fn

    def run(self) -> None:
        try:
            self.succeeded.emit(self.fn())
        except Exception as exc:
            self.failed.emit(str(exc))


class EmployeesPage(QWidget):
    data_changed = Signal()

    def __init__(self, db: Database, adms_server=None, parent=None) -> None:
        super().__init__(parent)
        self.db = db
        self.adms_server = adms_server
        self.connector = DeviceConnector(db)
        self._selected_dept_id: int | None = None
        self._departments: list[dict[str, Any]] = []
        self._schedules: list[dict[str, Any]] = []
        self._devices: list[dict[str, Any]] = []
        self._employees: list[dict[str, Any]] = []
        self._current_emp_id: int | None = None
        self._att_name_custom = False
        self._worker: _EmpSyncWorker | None = None
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        # ==============================================================
        # TOP BAR: ĐỒNG BỘ HAI CHIỀU VỚI MÁY CHẤM CÔNG
        # ==============================================================
        sync_card = QFrame()
        sync_card.setProperty("class", "Card")
        sync_row = QHBoxLayout(sync_card)
        sync_row.setContentsMargins(10, 7, 10, 7)
        sync_row.setSpacing(8)

        lbl_dev = QLabel("Máy chấm công đồng bộ:")
        lbl_dev.setStyleSheet("font-weight: 700; color: #1E4278;")
        self.device_combo = QComboBox()
        self.device_combo.setMinimumWidth(260)

        btn_dl = QPushButton("Tải NV từ máy về")
        btn_dl.setIcon(make_icon("download_users", 18))
        btn_dl.setIconSize(QSize(16, 16))
        btn_dl.setProperty("class", "PrimaryButton")
        btn_dl.setToolTip("Tải toàn bộ danh sách nhân viên từ máy chấm công về lưu trên máy tính")
        btn_dl.clicked.connect(self._download_users_from_device)

        btn_sel_pending = QPushButton("Chọn NV vừa sửa")
        btn_sel_pending.setToolTip("Tự động tích chọn các nhân viên có thay đổi chưa đẩy lên máy")
        btn_sel_pending.clicked.connect(self._check_pending_sync_employees)

        btn_ul = QPushButton("Đẩy NV đã chọn lên máy")
        btn_ul.setIcon(make_icon("upload_users", 18))
        btn_ul.setIconSize(QSize(16, 16))
        btn_ul.setProperty("class", "SuccessButton")
        btn_ul.setToolTip(
            "Đẩy ngược Tên chấm công & Mã thẻ của các nhân viên đang tích chọn lên máy chấm công "
            "(giữ nguyên ID chấm công & vân tay)"
        )
        btn_ul.clicked.connect(self._upload_checked_employees)

        btn_company = QPushButton("Thông tin công ty")
        btn_company.setIcon(make_icon("company", 16))
        btn_company.clicked.connect(self._edit_company)

        sync_row.addWidget(lbl_dev)
        sync_row.addWidget(self.device_combo)
        sync_row.addWidget(btn_dl)
        sync_row.addWidget(btn_sel_pending)
        sync_row.addWidget(btn_ul)
        sync_row.addStretch()
        sync_row.addWidget(btn_company)
        root.addWidget(sync_card)

        # ==============================================================
        # MAIN SPLIT: CÂY PHÒNG BAN (TRÁI) | BẢNG + FORM SỬA NHANH (PHẢI)
        # ==============================================================
        splitter = QSplitter(Qt.Horizontal)

        # LEFT: Department Tree
        left_card = QFrame()
        left_card.setProperty("class", "Card")
        left_card.setMinimumWidth(240)
        left_layout = QVBoxLayout(left_card)
        left_layout.setContentsMargins(8, 8, 8, 8)
        left_layout.setSpacing(6)

        left_header = QLabel("Sơ đồ Công ty / Phòng ban")
        left_header.setStyleSheet("font-weight: 700; color: #1E4278; font-size: 13px;")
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

        # RIGHT: Vertical Splitter (Table top + Inline Detail Editor bottom)
        right_splitter = QSplitter(Qt.Vertical)

        # RIGHT TOP: Employee List Table
        table_card = QFrame()
        table_card.setProperty("class", "Card")
        t_layout = QVBoxLayout(table_card)
        t_layout.setContentsMargins(10, 8, 10, 8)
        t_layout.setSpacing(6)

        bar = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Tìm theo ID chấm công, Mã NV, Họ và tên, Mã thẻ...")
        self.search_edit.textChanged.connect(self._load_employees)
        bar.addWidget(self.search_edit, 1)

        btn_chk_all = QPushButton("Chọn tất cả")
        btn_chk_all.clicked.connect(lambda: self._set_all_checked(True))
        btn_unchk_all = QPushButton("Bỏ chọn")
        btn_unchk_all.clicked.connect(lambda: self._set_all_checked(False))

        btn_add_e = QPushButton("+ Thêm NV mới")
        btn_add_e.setProperty("class", "PrimaryButton")
        btn_add_e.clicked.connect(self._add_employee)

        btn_del_e = QPushButton("Xóa NV")
        btn_del_e.setProperty("class", "DangerButton")
        btn_del_e.clicked.connect(self._delete_employee)

        for b in (btn_chk_all, btn_unchk_all, btn_add_e, btn_del_e):
            bar.addWidget(b)
        t_layout.addLayout(bar)

        self.emp_table = QTableWidget(0, 9)
        self.emp_table.setHorizontalHeaderLabels([
            "Chọn", "ID chấm công", "Mã NV", "Họ và tên", "Tên trên máy",
            "Phòng ban", "Chức vụ", "Mã thẻ", "Đồng bộ máy"
        ])
        self.emp_table.setColumnWidth(0, 48)
        self.emp_table.setColumnWidth(1, 105)
        self.emp_table.setColumnWidth(2, 78)
        self.emp_table.setColumnWidth(3, 175)
        self.emp_table.setColumnWidth(4, 155)
        self.emp_table.setColumnWidth(5, 160)
        self.emp_table.setColumnWidth(6, 115)
        self.emp_table.setColumnWidth(7, 85)
        self.emp_table.setColumnWidth(8, 138)
        self.emp_table.horizontalHeader().setStretchLastSection(True)
        self.emp_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.emp_table.setSelectionMode(QTableWidget.SingleSelection)
        self.emp_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.emp_table.verticalHeader().setVisible(False)
        self.emp_table.setAlternatingRowColors(True)
        self.emp_table.itemSelectionChanged.connect(self._on_employee_selected)
        self.emp_table.itemDoubleClicked.connect(lambda _: self._edit_employee_dialog())
        t_layout.addWidget(self.emp_table)
        right_splitter.addWidget(table_card)

        # RIGHT BOTTOM: Inline Quick Editor (Giống form Chi tiết nhân viên Ronald Jack Pro)
        editor_box = QGroupBox("Chi tiết Nhân viên đang chọn (ID chấm công cố định — Chỉ sửa Mã NV, Họ tên && thông tin)")
        ed_layout = QVBoxLayout(editor_box)
        ed_layout.setContentsMargins(10, 12, 10, 8)
        ed_layout.setSpacing(8)

        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(6)

        self.ed_enroll = QLineEdit()
        self.ed_enroll.setReadOnly(True)
        self.ed_enroll.setStyleSheet(
            "background-color: #E2E8F0; color: #334155; font-weight: 700; border: 1px solid #94A3B8;"
        )
        self.ed_enroll.setToolTip("ID chấm công gắn cố định theo máy chấm công, không thể thay đổi.")

        self.ed_code = QLineEdit()
        self.ed_code.setPlaceholderText("VD: NV001")
        self.ed_name = QLineEdit()
        self.ed_name.setPlaceholderText("Họ và tên đầy đủ có dấu")
        self.ed_name.textEdited.connect(self._on_inline_name_edited)

        self.ed_att_name = QLineEdit()
        self.ed_att_name.setMaxLength(24)
        self.ed_att_name.setPlaceholderText("Tên không dấu đẩy lên máy (<=24 ký tự)")
        self.ed_att_name.textEdited.connect(self._on_inline_att_name_edited)

        self.ed_dept = QComboBox()
        self.ed_pos = QLineEdit()
        self.ed_card = QLineEdit()
        self.ed_sched = QComboBox()
        self.ed_active = QCheckBox("Đang làm việc")
        self.ed_active.setChecked(True)

        grid.addWidget(QLabel("ID chấm công (Cố định):"), 0, 0)
        grid.addWidget(self.ed_enroll, 0, 1)
        grid.addWidget(QLabel("Mã nhân viên *:"), 0, 2)
        grid.addWidget(self.ed_code, 0, 3)
        grid.addWidget(QLabel("Họ và tên *:"), 0, 4)
        grid.addWidget(self.ed_name, 0, 5)

        grid.addWidget(QLabel("Tên trên máy (ASCII):"), 1, 0)
        grid.addWidget(self.ed_att_name, 1, 1)
        grid.addWidget(QLabel("Phòng ban:"), 1, 2)
        grid.addWidget(self.ed_dept, 1, 3)
        grid.addWidget(QLabel("Chức vụ:"), 1, 4)
        grid.addWidget(self.ed_pos, 1, 5)

        grid.addWidget(QLabel("Mã thẻ cảm ứng:"), 2, 0)
        grid.addWidget(self.ed_card, 2, 1)
        grid.addWidget(QLabel("Lịch trình làm việc:"), 2, 2)
        grid.addWidget(self.ed_sched, 2, 3)
        grid.addWidget(QLabel("Trạng thái:"), 2, 4)
        grid.addWidget(self.ed_active, 2, 5)

        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        grid.setColumnStretch(5, 2)
        ed_layout.addLayout(grid)

        ed_btn_row = QHBoxLayout()
        self.lbl_editor_hint = QLabel(
            "Lưu ý: ID chấm công cố định. Sửa Mã NV / Họ tên xong bấm 'Lưu & Đẩy ngay lên máy' hoặc đẩy hàng loạt ở thanh trên."
        )
        self.lbl_editor_hint.setStyleSheet("color: #475569; font-size: 11.5px; font-style: italic;")
        ed_btn_row.addWidget(self.lbl_editor_hint, 1)

        self.btn_save_inline = QPushButton("Lưu thay đổi (trên máy tính)")
        self.btn_save_inline.setProperty("class", "PrimaryButton")
        self.btn_save_inline.clicked.connect(lambda: self._save_inline_employee(push_after=False))

        self.btn_save_push = QPushButton("Lưu && Đẩy ngay lên máy")
        self.btn_save_push.setIcon(make_icon("upload_users", 16))
        self.btn_save_push.setProperty("class", "SuccessButton")
        self.btn_save_push.clicked.connect(lambda: self._save_inline_employee(push_after=True))

        ed_btn_row.addWidget(self.btn_save_inline)
        ed_btn_row.addWidget(self.btn_save_push)
        ed_layout.addLayout(ed_btn_row)

        right_splitter.addWidget(editor_box)
        right_splitter.setSizes([410, 175])

        splitter.addWidget(right_splitter)
        splitter.setSizes([255, 1040])
        root.addWidget(splitter, 1)

    # ------------------------------------------------------------------
    # Data Loading
    # ------------------------------------------------------------------
    def refresh(self) -> None:
        self._load_devices_combo()
        self._load_departments()
        self._load_editor_combos()
        self._load_employees()

    def _load_devices_combo(self) -> None:
        prev_dev_id = self.device_combo.currentData()
        self._devices = self.db.list_devices()
        self.device_combo.clear()
        for dev in self._devices:
            label = f"{dev['name']} [{dev['connection_mode']} - {dev['ip_address']}]"
            self.device_combo.addItem(label, dev["id"])
        if prev_dev_id is not None:
            idx = self.device_combo.findData(prev_dev_id)
            if idx >= 0:
                self.device_combo.setCurrentIndex(idx)

    def _load_departments(self) -> None:
        self._departments = self.db.list_departments()
        self.dept_tree.clear()

        company = self.db.get_company_info()
        root_item = QTreeWidgetItem([f"{company.get('name', 'Công ty')} (Tất cả)"])
        root_item.setIcon(0, make_icon("company", 16))
        root_item.setData(0, Qt.UserRole, None)
        self.dept_tree.addTopLevelItem(root_item)

        items_by_id: dict[int, QTreeWidgetItem] = {}
        for d in self._departments:
            node = QTreeWidgetItem([f"{d['name']} ({d['employee_count']})"])
            node.setIcon(0, make_icon("department", 16))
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

    def _load_editor_combos(self) -> None:
        self._schedules = self.db.list_schedules()
        self.ed_dept.clear()
        self.ed_dept.addItem("-- Chưa phân phòng --", None)
        for d in self._departments:
            self.ed_dept.addItem(f"{d['code']} - {d['name']}", d["id"])

        self.ed_sched.clear()
        self.ed_sched.addItem("-- Chưa gán lịch --", None)
        for s in self._schedules:
            self.ed_sched.addItem(s["name"], s["id"])

    def _load_employees(self) -> None:
        prev_checked = self._checked_employee_ids()
        prev_current = self._current_emp_id

        self._employees = self.db.list_employees(
            department_id=self._selected_dept_id,
            search=self.search_edit.text(),
        )
        self.emp_table.setRowCount(len(self._employees))
        select_row = -1

        for r, e in enumerate(self._employees):
            chk_item = QTableWidgetItem()
            chk_item.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            chk_item.setCheckState(Qt.Checked if e["id"] in prev_checked else Qt.Unchecked)
            chk_item.setData(Qt.UserRole, e["id"])
            self.emp_table.setItem(r, 0, chk_item)

            id_item = QTableWidgetItem(str(e["enroll_id"]))
            id_item.setTextAlignment(Qt.AlignCenter)
            id_item.setForeground(QColor("#1E4278"))
            id_item.setToolTip("ID chấm công cố định (không thể thay đổi)")
            self.emp_table.setItem(r, 1, id_item)

            self.emp_table.setItem(r, 2, QTableWidgetItem(e["emp_code"]))
            self.emp_table.setItem(r, 3, QTableWidgetItem(e["full_name"]))
            att_name = e.get("attendance_name") or vietnamese_to_ascii(e["full_name"])
            self.emp_table.setItem(r, 4, QTableWidgetItem(att_name))
            self.emp_table.setItem(r, 5, QTableWidgetItem(e["department_name"]))
            self.emp_table.setItem(r, 6, QTableWidgetItem(e["position"] or ""))
            self.emp_table.setItem(r, 7, QTableWidgetItem(e["card_no"] or ""))

            needs_sync = bool(e.get("needs_device_sync"))
            sync_item = QTableWidgetItem("Chưa đẩy lên máy" if needs_sync else "Đã đồng bộ")
            sync_item.setTextAlignment(Qt.AlignCenter)
            if needs_sync:
                sync_item.setBackground(QColor("#FEF3C7"))
                sync_item.setForeground(QColor("#B45309"))
            else:
                sync_item.setForeground(QColor("#047857"))
            self.emp_table.setItem(r, 8, sync_item)

            if prev_current == e["id"]:
                select_row = r

        if self._employees:
            self.emp_table.selectRow(select_row if select_row >= 0 else 0)
        else:
            self._populate_editor(None)

    # ------------------------------------------------------------------
    # Inline Editor Logic
    # ------------------------------------------------------------------
    def _on_employee_selected(self) -> None:
        row = self.emp_table.currentRow()
        if 0 <= row < len(self._employees):
            self._populate_editor(self._employees[row])
        else:
            self._populate_editor(None)

    def _populate_editor(self, emp: dict[str, Any] | None) -> None:
        self._att_name_custom = False
        if not emp:
            self._current_emp_id = None
            self.ed_enroll.clear()
            self.ed_code.clear()
            self.ed_name.clear()
            self.ed_att_name.clear()
            self.ed_pos.clear()
            self.ed_card.clear()
            self.btn_save_inline.setEnabled(False)
            self.btn_save_push.setEnabled(False)
            return

        self._current_emp_id = int(emp["id"])
        self.ed_enroll.setText(str(emp["enroll_id"]))
        self.ed_code.setText(emp["emp_code"])
        self.ed_name.setText(emp["full_name"])
        self.ed_att_name.setText(emp.get("attendance_name") or vietnamese_to_ascii(emp["full_name"]))
        self.ed_pos.setText(emp.get("position") or "")
        self.ed_card.setText(emp.get("card_no") or "")
        self.ed_active.setChecked(bool(emp.get("active", 1)))

        d_idx = self.ed_dept.findData(emp.get("department_id"))
        self.ed_dept.setCurrentIndex(d_idx if d_idx >= 0 else 0)

        s_idx = self.ed_sched.findData(emp.get("schedule_id"))
        self.ed_sched.setCurrentIndex(s_idx if s_idx >= 0 else 0)

        self.btn_save_inline.setEnabled(True)
        self.btn_save_push.setEnabled(True)

    def _on_inline_att_name_edited(self) -> None:
        self._att_name_custom = bool(self.ed_att_name.text().strip())

    def _on_inline_name_edited(self, text: str) -> None:
        if not self._att_name_custom:
            self.ed_att_name.setText(vietnamese_to_ascii(text))

    def _save_inline_employee(self, push_after: bool = False) -> None:
        if self._current_emp_id is None:
            return
        emp_code = self.ed_code.text().strip()
        full_name = self.ed_name.text().strip()
        if not emp_code or not full_name:
            QMessageBox.warning(self, "Thiếu thông tin", "Mã nhân viên và Họ và tên không được để trống.")
            return

        att_name = vietnamese_to_ascii(self.ed_att_name.text().strip() or full_name)
        payload = {
            "emp_code": emp_code,
            "full_name": full_name,
            "attendance_name": att_name,
            "department_id": self.ed_dept.currentData(),
            "position": self.ed_pos.text().strip(),
            "card_no": self.ed_card.text().strip(),
            "schedule_id": self.ed_sched.currentData(),
            "active": 1 if self.ed_active.isChecked() else 0,
        }
        try:
            self.db.save_employee(payload, employee_id=self._current_emp_id)
        except Exception as exc:
            QMessageBox.warning(self, "Lỗi lưu nhân viên", str(exc))
            return

        updated_emp = self.db.get_employee(self._current_emp_id)
        self.refresh()
        self.data_changed.emit()

        if push_after and updated_emp:
            dev = self._selected_sync_device()
            if not dev:
                return
            self._run_sync_bg(
                lambda: self._do_upload_job(dev, [updated_emp])
            )
        else:
            QMessageBox.information(
                self,
                "Đã lưu trên máy tính",
                f"Đã cập nhật nhân viên '{full_name}' (ID chấm công cố định: {self.ed_enroll.text()}).\n"
                "Trạng thái đã chuyển sang 'Chưa đẩy lên máy' — bạn có thể đẩy ngược lên máy chấm công bất cứ lúc nào.",
            )

    # ------------------------------------------------------------------
    # Checkbox Selection & Two-Way Device Sync
    # ------------------------------------------------------------------
    def _set_all_checked(self, checked: bool) -> None:
        state = Qt.Checked if checked else Qt.Unchecked
        for r in range(self.emp_table.rowCount()):
            item = self.emp_table.item(r, 0)
            if item:
                item.setCheckState(state)

    def _check_pending_sync_employees(self) -> None:
        count = 0
        for r, e in enumerate(self._employees):
            item = self.emp_table.item(r, 0)
            if not item:
                continue
            if e.get("needs_device_sync"):
                item.setCheckState(Qt.Checked)
                count += 1
            else:
                item.setCheckState(Qt.Unchecked)
        if count == 0:
            QMessageBox.information(self, "Đã đồng bộ hết", "Tất cả nhân viên hiện tại đều đã đồng bộ với máy chấm công.")

    def _checked_employee_ids(self) -> set[int]:
        ids: set[int] = set()
        for r in range(self.emp_table.rowCount()):
            item = self.emp_table.item(r, 0)
            if item and item.checkState() == Qt.Checked:
                ids.add(int(item.data(Qt.UserRole)))
        return ids

    def _selected_sync_device(self) -> dict[str, Any] | None:
        dev_id = self.device_combo.currentData()
        dev = next((d for d in self._devices if d["id"] == dev_id), None)
        if not dev:
            QMessageBox.warning(self, "Chưa có máy chấm công", "Vui lòng khai báo ít nhất 1 máy chấm công trước.")
            return None
        return dev

    def _run_sync_bg(self, fn: Callable[[], str]) -> None:
        if self._worker and self._worker.isRunning():
            QMessageBox.information(self, "Đang đồng bộ", "Vui lòng chờ tác vụ đồng bộ hiện tại hoàn tất.")
            return
        self.setCursor(Qt.WaitCursor)
        self._worker = _EmpSyncWorker(fn)
        self._worker.succeeded.connect(self._on_sync_done)
        self._worker.failed.connect(self._on_sync_err)
        self._worker.start()

    def _on_sync_done(self, msg: str) -> None:
        self.unsetCursor()
        self.refresh()
        self.data_changed.emit()
        QMessageBox.information(self, "Đồng bộ thành công", msg)

    def _on_sync_err(self, err: str) -> None:
        self.unsetCursor()
        QMessageBox.warning(self, "Lỗi đồng bộ máy chấm công", err)

    def _download_users_from_device(self) -> None:
        dev = self._selected_sync_device()
        if not dev:
            return

        def job() -> str:
            res = self.connector.download_users(dev)
            return (
                f"Đã tải danh sách nhân sự từ '{dev['name']}' về lưu trên máy tính:\n"
                f"• Tổng nhân viên trên máy: {res['total']}\n"
                f"• Lưu mới vào phần mềm: {res['created']}\n"
                f"• Cập nhật hồ sơ hiện có: {res['updated']}\n\n"
                "Bạn có thể chỉnh sửa Mã NV, Họ và tên rồi bấm 'Đẩy NV đã chọn lên máy' (ID chấm công được giữ cố định)."
            )

        self._run_sync_bg(job)

    def _do_upload_job(self, dev: dict[str, Any], emps: list[dict[str, Any]]) -> str:
        count = self.connector.upload_employees(dev, emps, adms_server=self.adms_server)
        extra = (
            "\n(Thiết bị ADMS: lệnh cập nhật đã được đưa vào hàng đợi và sẽ tự áp dụng khi máy kết nối)."
            if dev.get("connection_mode") == "ADMS"
            else "\n(Đã bảo toàn nguyên vẹn ID chấm công và dữ liệu vân tay/khuôn mặt trên máy)."
        )
        return f"Đã đẩy thành công {count} nhân viên lên máy '{dev['name']}'!{extra}"

    def _upload_checked_employees(self) -> None:
        dev = self._selected_sync_device()
        if not dev:
            return
        checked_ids = self._checked_employee_ids()
        selected_emps = [e for e in self._employees if e["id"] in checked_ids]
        if not selected_emps:
            # Nếu chưa tích ô nào nhưng đang chọn 1 dòng -> hỏi đẩy dòng hiện tại hoặc đẩy tất cả
            cur_emp = self._selected_employee_silent()
            if cur_emp:
                selected_emps = [cur_emp]
            else:
                QMessageBox.information(
                    self,
                    "Chưa chọn nhân viên",
                    "Vui lòng tích chọn ít nhất 1 nhân viên (hoặc bấm 'Chọn NV vừa sửa') để đẩy lên máy chấm công.",
                )
                return

        self._run_sync_bg(lambda: self._do_upload_job(dev, selected_emps))

    # ------------------------------------------------------------------
    # Department & Employee CRUD Dialogs
    # ------------------------------------------------------------------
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

    def _selected_employee_silent(self) -> dict[str, Any] | None:
        row = self.emp_table.currentRow()
        if 0 <= row < len(self._employees):
            return self._employees[row]
        return None

    def _add_employee(self) -> None:
        dlg = EmployeeDialog(self._departments, self.db.list_schedules(), parent=self)
        if dlg.exec():
            try:
                new_id = self.db.save_employee(dlg.get_data())
                self._current_emp_id = new_id
                self.refresh()
                self.data_changed.emit()
            except Exception as exc:
                QMessageBox.warning(self, "Lỗi thêm nhân viên", f"ID chấm công hoặc Mã NV có thể bị trùng.\n{exc}")

    def _edit_employee_dialog(self) -> None:
        emp = self._selected_employee_silent()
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
        emp = self._selected_employee_silent()
        if not emp:
            QMessageBox.information(self, "Chưa chọn nhân viên", "Vui lòng chọn một nhân viên trong bảng.")
            return
        if QMessageBox.question(self, "Xác nhận xóa", f"Xóa nhân viên '{emp['full_name']}' khỏi máy tính?") == QMessageBox.Yes:
            self.db.delete_employee(emp["id"])
            self._current_emp_id = None
            self.refresh()
            self.data_changed.emit()
