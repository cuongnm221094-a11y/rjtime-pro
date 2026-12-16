"""Các hộp thoại nhập liệu (CRUD Dialogs) dùng chung cho RJTime Pro."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from PySide6.QtCore import QDate, QDateTime, QTime
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDateTimeEdit,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QLineEdit,
    QMessageBox,
    QSpinBox,
    QTimeEdit,
    QVBoxLayout,
)

from app.config import LEAVE_TYPES, vietnamese_to_ascii


def _make_buttons(dialog: QDialog) -> QDialogButtonBox:
    box = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
    box.button(QDialogButtonBox.Save).setText("Lưu")
    box.button(QDialogButtonBox.Save).setProperty("class", "PrimaryButton")
    box.button(QDialogButtonBox.Cancel).setText("Hủy")
    box.accepted.connect(dialog.accept)
    box.rejected.connect(dialog.reject)
    return box


class CompanyDialog(QDialog):
    def __init__(self, company: dict[str, Any], parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Thông tin công ty")
        self.setMinimumWidth(460)
        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.name_edit = QLineEdit(company.get("name", ""))
        self.addr_edit = QLineEdit(company.get("address", ""))
        self.phone_edit = QLineEdit(company.get("phone", ""))
        self.tax_edit = QLineEdit(company.get("tax_code", ""))

        form.addRow("Tên công ty *:", self.name_edit)
        form.addRow("Địa chỉ:", self.addr_edit)
        form.addRow("Điện thoại:", self.phone_edit)
        form.addRow("Mã số thuế:", self.tax_edit)
        layout.addLayout(form)
        layout.addWidget(_make_buttons(self))

    def get_data(self) -> dict[str, str]:
        return {
            "name": self.name_edit.text().strip(),
            "address": self.addr_edit.text().strip(),
            "phone": self.phone_edit.text().strip(),
            "tax_code": self.tax_edit.text().strip(),
        }


class DepartmentDialog(QDialog):
    def __init__(self, departments: list[dict[str, Any]], dept: dict[str, Any] | None = None, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Sửa phòng ban" if dept else "Thêm phòng ban")
        self.setMinimumWidth(400)
        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.code_edit = QLineEdit((dept or {}).get("code", ""))
        self.name_edit = QLineEdit((dept or {}).get("name", ""))
        self.parent_combo = QComboBox()
        self.parent_combo.addItem("-- Không (Cấp cao nhất) --", None)
        current_id = (dept or {}).get("id")
        for d in departments:
            if d["id"] != current_id:
                self.parent_combo.addItem(f"{d['code']} - {d['name']}", d["id"])
        if dept and dept.get("parent_id"):
            idx = self.parent_combo.findData(dept["parent_id"])
            if idx >= 0:
                self.parent_combo.setCurrentIndex(idx)

        form.addRow("Mã phòng ban *:", self.code_edit)
        form.addRow("Tên phòng ban *:", self.name_edit)
        form.addRow("Trực thuộc:", self.parent_combo)
        layout.addLayout(form)
        layout.addWidget(_make_buttons(self))

    def accept(self) -> None:
        if not self.code_edit.text().strip() or not self.name_edit.text().strip():
            QMessageBox.warning(self, "Thiếu thông tin", "Vui lòng nhập Mã và Tên phòng ban.")
            return
        super().accept()

    def get_data(self) -> dict[str, Any]:
        return {
            "code": self.code_edit.text().strip(),
            "name": self.name_edit.text().strip(),
            "parent_id": self.parent_combo.currentData(),
        }


class EmployeeDialog(QDialog):
    def __init__(
        self,
        departments: list[dict[str, Any]],
        schedules: list[dict[str, Any]],
        emp: dict[str, Any] | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._is_edit = emp is not None
        self.setWindowTitle("Cập nhật thông tin nhân viên" if emp else "Thêm nhân viên mới")
        self.setMinimumWidth(490)
        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.enroll_edit = QLineEdit(str((emp or {}).get("enroll_id", "")))
        if self._is_edit:
            self.enroll_edit.setReadOnly(True)
            self.enroll_edit.setStyleSheet("background-color: #E2E8F0; color: #475569; font-weight: 700;")
            self.enroll_edit.setToolTip("ID chấm công cố định theo máy chấm công, không thể thay đổi.")
        else:
            self.enroll_edit.setPlaceholderText("VD: 1001 (trùng ID trên máy chấm công)")

        self.code_edit = QLineEdit((emp or {}).get("emp_code", ""))
        self.code_edit.setPlaceholderText("VD: NV001")
        self.name_edit = QLineEdit((emp or {}).get("full_name", ""))
        self.att_name_edit = QLineEdit(
            (emp or {}).get("attendance_name") or vietnamese_to_ascii((emp or {}).get("full_name", ""))
        )
        self.att_name_edit.setMaxLength(24)
        self.att_name_edit.setPlaceholderText("Tên không dấu hiển thị trên máy chấm công (tối đa 24 ký tự)")
        self._att_name_custom = False
        self.att_name_edit.textEdited.connect(self._on_att_name_edited)
        self.name_edit.textEdited.connect(self._on_full_name_edited)

        self.pos_edit = QLineEdit((emp or {}).get("position", "Nhân viên"))
        self.card_edit = QLineEdit((emp or {}).get("card_no", ""))

        self.dept_combo = QComboBox()
        self.dept_combo.addItem("-- Chưa phân phòng --", None)
        for d in departments:
            self.dept_combo.addItem(f"{d['code']} - {d['name']}", d["id"])
        if emp and emp.get("department_id"):
            idx = self.dept_combo.findData(emp["department_id"])
            if idx >= 0:
                self.dept_combo.setCurrentIndex(idx)

        self.sched_combo = QComboBox()
        self.sched_combo.addItem("-- Chưa gán lịch --", None)
        for s in schedules:
            self.sched_combo.addItem(s["name"], s["id"])
        if emp and emp.get("schedule_id"):
            idx = self.sched_combo.findData(emp["schedule_id"])
            if idx >= 0:
                self.sched_combo.setCurrentIndex(idx)
        elif schedules:
            self.sched_combo.setCurrentIndex(1)

        self.hire_date = QDateEdit()
        self.hire_date.setCalendarPopup(True)
        self.hire_date.setDisplayFormat("yyyy-MM-dd")
        hd = (emp or {}).get("hire_date") or date.today().strftime("%Y-%m-%d")
        self.hire_date.setDate(QDate.fromString(hd, "yyyy-MM-dd") or QDate.currentDate())

        self.active_chk = QCheckBox("Đang làm việc")
        self.active_chk.setChecked(bool((emp or {}).get("active", 1)))

        enroll_label = "ID chấm công (Cố định):" if self._is_edit else "ID chấm công (ID máy) *:"
        form.addRow(enroll_label, self.enroll_edit)
        form.addRow("Mã nhân viên *:", self.code_edit)
        form.addRow("Họ và tên *:", self.name_edit)
        form.addRow("Tên trên máy (không dấu):", self.att_name_edit)
        form.addRow("Phòng ban:", self.dept_combo)
        form.addRow("Chức vụ:", self.pos_edit)
        form.addRow("Mã thẻ cảm ứng:", self.card_edit)
        form.addRow("Lịch trình làm việc:", self.sched_combo)
        form.addRow("Ngày vào làm:", self.hire_date)
        form.addRow("Trạng thái:", self.active_chk)

        layout.addLayout(form)
        layout.addWidget(_make_buttons(self))

    def _on_att_name_edited(self) -> None:
        self._att_name_custom = bool(self.att_name_edit.text().strip())

    def _on_full_name_edited(self, text: str) -> None:
        if not self._att_name_custom:
            self.att_name_edit.setText(vietnamese_to_ascii(text))

    def accept(self) -> None:
        if not self.enroll_edit.text().strip() or not self.code_edit.text().strip() or not self.name_edit.text().strip():
            QMessageBox.warning(self, "Thiếu thông tin", "Vui lòng nhập ID chấm công, Mã NV và Họ tên.")
            return
        super().accept()

    def get_data(self) -> dict[str, Any]:
        full_name = self.name_edit.text().strip()
        att_name = self.att_name_edit.text().strip() or vietnamese_to_ascii(full_name)
        return {
            "enroll_id": self.enroll_edit.text().strip(),
            "emp_code": self.code_edit.text().strip(),
            "full_name": full_name,
            "attendance_name": vietnamese_to_ascii(att_name),
            "department_id": self.dept_combo.currentData(),
            "position": self.pos_edit.text().strip(),
            "card_no": self.card_edit.text().strip(),
            "schedule_id": self.sched_combo.currentData(),
            "hire_date": self.hire_date.date().toString("yyyy-MM-dd"),
            "active": 1 if self.active_chk.isChecked() else 0,
        }


class DeviceDialog(QDialog):
    def __init__(self, device: dict[str, Any] | None = None, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Cấu hình máy chấm công" if device else "Thêm máy chấm công")
        self.setMinimumWidth(460)
        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.name_edit = QLineEdit((device or {}).get("name", ""))
        self.name_edit.setPlaceholderText("VD: MCC Cổng Chính - Ronald Jack X628C")
        self.mode_combo = QComboBox()
        self.mode_combo.addItem("LAN (Kết nối trực tiếp TCP/UDP cổng 4370)", "LAN")
        self.mode_combo.addItem("ADMS (Máy tự đẩy dữ liệu qua HTTP /iclock/cdata)", "ADMS")
        self.mode_combo.addItem("SIMULATOR (Máy giả lập để test không cần phần cứng)", "SIMULATOR")
        mode_val = (device or {}).get("connection_mode", "LAN")
        idx = self.mode_combo.findData(mode_val)
        if idx >= 0:
            self.mode_combo.setCurrentIndex(idx)

        self.ip_edit = QLineEdit((device or {}).get("ip_address", "192.168.1.201"))
        self.port_spin = QSpinBox()
        self.port_spin.setRange(1, 65535)
        self.port_spin.setValue(int((device or {}).get("port", 4370)))
        self.comm_spin = QSpinBox()
        self.comm_spin.setRange(0, 999999)
        self.comm_spin.setValue(int((device or {}).get("comm_key", 0)))
        self.sn_edit = QLineEdit((device or {}).get("serial_number", ""))
        self.sn_edit.setPlaceholderText("Serial trên thân máy (bắt buộc với ADMS)")
        self.loc_edit = QLineEdit((device or {}).get("location", ""))

        form.addRow("Tên máy chấm công *:", self.name_edit)
        form.addRow("Chế độ kết nối:", self.mode_combo)
        form.addRow("Địa chỉ IP:", self.ip_edit)
        form.addRow("Cổng (Port):", self.port_spin)
        form.addRow("Mã kết nối (Comm Key):", self.comm_spin)
        form.addRow("Số Serial (SN):", self.sn_edit)
        form.addRow("Vị trí lắp đặt:", self.loc_edit)

        layout.addLayout(form)
        layout.addWidget(_make_buttons(self))

    def accept(self) -> None:
        if not self.name_edit.text().strip():
            QMessageBox.warning(self, "Thiếu thông tin", "Vui lòng nhập Tên máy chấm công.")
            return
        super().accept()

    def get_data(self) -> dict[str, Any]:
        return {
            "name": self.name_edit.text().strip(),
            "connection_mode": self.mode_combo.currentData(),
            "ip_address": self.ip_edit.text().strip(),
            "port": self.port_spin.value(),
            "comm_key": self.comm_spin.value(),
            "serial_number": self.sn_edit.text().strip(),
            "location": self.loc_edit.text().strip(),
        }


def _to_qtime(hhmm: str, fallback: str = "08:00") -> QTime:
    t = QTime.fromString(hhmm or fallback, "HH:mm")
    return t if t.isValid() else QTime.fromString(fallback, "HH:mm")


class ShiftDialog(QDialog):
    def __init__(self, shift: dict[str, Any] | None = None, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Sửa ca làm việc" if shift else "Thêm ca làm việc")
        self.setMinimumWidth(480)
        layout = QVBoxLayout(self)
        form = QFormLayout()

        s = shift or {}
        self.code_edit = QLineEdit(s.get("code", ""))
        self.name_edit = QLineEdit(s.get("name", ""))
        self.start_time = QTimeEdit(_to_qtime(s.get("start_time", "08:00"), "08:00"))
        self.end_time = QTimeEdit(_to_qtime(s.get("end_time", "17:00"), "17:00"))
        self.has_break_chk = QCheckBox("Có giờ nghỉ giữa ca (trưa)")
        self.has_break_chk.setChecked(bool(s.get("break_start") and s.get("break_end")))
        self.break_start = QTimeEdit(_to_qtime(s.get("break_start", "12:00"), "12:00"))
        self.break_end = QTimeEdit(_to_qtime(s.get("break_end", "13:00"), "13:00"))
        self.overnight_chk = QCheckBox("Ca qua đêm (kết thúc sang ngày hôm sau)")
        self.overnight_chk.setChecked(bool(s.get("is_overnight", 0)))
        self.four_punch_chk = QCheckBox("Ca gãy (chấm 4 lần: vào/ra sáng & vào/ra chiều)")
        self.four_punch_chk.setChecked(bool(s.get("require_break_punches", 0)))

        self.ci_start = QTimeEdit(_to_qtime(s.get("check_in_start", "06:00"), "06:00"))
        self.ci_end = QTimeEdit(_to_qtime(s.get("check_in_end", "11:30"), "11:30"))
        self.co_start = QTimeEdit(_to_qtime(s.get("check_out_start", "13:30"), "13:30"))
        self.co_end = QTimeEdit(_to_qtime(s.get("check_out_end", "23:30"), "23:30"))

        for te in (self.start_time, self.end_time, self.break_start, self.break_end, self.ci_start, self.ci_end, self.co_start, self.co_end):
            te.setDisplayFormat("HH:mm")

        self.late_grace = QSpinBox()
        self.late_grace.setRange(0, 120)
        self.late_grace.setValue(int(s.get("late_grace_min", 5)))
        self.early_grace = QSpinBox()
        self.early_grace.setRange(0, 120)
        self.early_grace.setValue(int(s.get("early_grace_min", 5)))
        self.ot_after = QSpinBox()
        self.ot_after.setRange(0, 240)
        self.ot_after.setValue(int(s.get("ot_after_min", 30)))

        self.std_hours = QDoubleSpinBox()
        self.std_hours.setRange(1.0, 24.0)
        self.std_hours.setSingleStep(0.5)
        self.std_hours.setValue(float(s.get("standard_hours", 8.0)))

        self.std_units = QDoubleSpinBox()
        self.std_units.setRange(0.25, 2.0)
        self.std_units.setSingleStep(0.25)
        self.std_units.setValue(float(s.get("standard_work_units", 1.0)))

        form.addRow("Mã ca *:", self.code_edit)
        form.addRow("Tên ca *:", self.name_edit)
        form.addRow("Giờ bắt đầu ca:", self.start_time)
        form.addRow("Giờ kết thúc ca:", self.end_time)
        form.addRow("", self.has_break_chk)
        form.addRow("Bắt đầu nghỉ trưa:", self.break_start)
        form.addRow("Kết thúc nghỉ trưa:", self.break_end)
        form.addRow("", self.overnight_chk)
        form.addRow("", self.four_punch_chk)
        form.addRow("Khung nhận Vào (từ):", self.ci_start)
        form.addRow("Khung nhận Vào (đến):", self.ci_end)
        form.addRow("Khung nhận Ra (từ):", self.co_start)
        form.addRow("Khung nhận Ra (đến):", self.co_end)
        form.addRow("Cho phép đi trễ (phút):", self.late_grace)
        form.addRow("Cho phép về sớm (phút):", self.early_grace)
        form.addRow("Tính tăng ca sau (phút):", self.ot_after)
        form.addRow("Số giờ chuẩn của ca:", self.std_hours)
        form.addRow("Hệ số công chuẩn:", self.std_units)

        layout.addLayout(form)
        layout.addWidget(_make_buttons(self))

    def accept(self) -> None:
        if not self.code_edit.text().strip() or not self.name_edit.text().strip():
            QMessageBox.warning(self, "Thiếu thông tin", "Vui lòng nhập Mã ca và Tên ca.")
            return
        super().accept()

    def get_data(self) -> dict[str, Any]:
        return {
            "code": self.code_edit.text().strip().upper(),
            "name": self.name_edit.text().strip(),
            "start_time": self.start_time.time().toString("HH:mm"),
            "end_time": self.end_time.time().toString("HH:mm"),
            "break_start": self.break_start.time().toString("HH:mm") if self.has_break_chk.isChecked() else "",
            "break_end": self.break_end.time().toString("HH:mm") if self.has_break_chk.isChecked() else "",
            "is_overnight": 1 if self.overnight_chk.isChecked() else 0,
            "require_break_punches": 1 if self.four_punch_chk.isChecked() else 0,
            "check_in_start": self.ci_start.time().toString("HH:mm"),
            "check_in_end": self.ci_end.time().toString("HH:mm"),
            "check_out_start": self.co_start.time().toString("HH:mm"),
            "check_out_end": self.co_end.time().toString("HH:mm"),
            "late_grace_min": self.late_grace.value(),
            "early_grace_min": self.early_grace.value(),
            "ot_after_min": self.ot_after.value(),
            "standard_hours": self.std_hours.value(),
            "standard_work_units": self.std_units.value(),
        }


class ScheduleDialog(QDialog):
    def __init__(self, shifts: list[dict[str, Any]], sched: dict[str, Any] | None = None, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Sửa lịch trình làm việc" if sched else "Thêm lịch trình làm việc")
        self.setMinimumWidth(460)
        layout = QVBoxLayout(self)
        form = QFormLayout()

        s = sched or {}
        self.name_edit = QLineEdit(s.get("name", ""))
        self.desc_edit = QLineEdit(s.get("description", ""))
        self.auto_chk = QCheckBox("Tự động nhận ca gần nhất theo giờ chấm vào")
        self.auto_chk.setChecked(bool(s.get("auto_detect_shift", 0)))

        form.addRow("Tên lịch trình *:", self.name_edit)
        form.addRow("Mô tả:", self.desc_edit)
        form.addRow("", self.auto_chk)

        self.day_combos: dict[str, QComboBox] = {}
        day_labels = [
            ("mon_shift_id", "Thứ 2:"),
            ("tue_shift_id", "Thứ 3:"),
            ("wed_shift_id", "Thứ 4:"),
            ("thu_shift_id", "Thứ 5:"),
            ("fri_shift_id", "Thứ 6:"),
            ("sat_shift_id", "Thứ 7:"),
            ("sun_shift_id", "Chủ nhật:"),
        ]
        for key, label in day_labels:
            combo = QComboBox()
            combo.addItem("-- Ngày nghỉ --", None)
            for sh in shifts:
                combo.addItem(f"{sh['code']} - {sh['name']}", sh["id"])
            val = s.get(key)
            if val:
                idx = combo.findData(val)
                if idx >= 0:
                    combo.setCurrentIndex(idx)
            self.day_combos[key] = combo
            form.addRow(label, combo)

        layout.addLayout(form)
        layout.addWidget(_make_buttons(self))

    def accept(self) -> None:
        if not self.name_edit.text().strip():
            QMessageBox.warning(self, "Thiếu thông tin", "Vui lòng nhập Tên lịch trình.")
            return
        super().accept()

    def get_data(self) -> dict[str, Any]:
        data = {
            "name": self.name_edit.text().strip(),
            "description": self.desc_edit.text().strip(),
            "auto_detect_shift": 1 if self.auto_chk.isChecked() else 0,
        }
        for key, combo in self.day_combos.items():
            data[key] = combo.currentData()
        return data


class ManualPunchDialog(QDialog):
    """Hộp thoại khai báo quên chấm công / chấm công bổ sung."""

    def __init__(self, employees: list[dict[str, Any]], parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Chấm công bổ sung (Quên chấm công)")
        self.setMinimumWidth(420)
        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.emp_combo = QComboBox()
        for e in employees:
            self.emp_combo.addItem(f"{e['emp_code']} - {e['full_name']} (ID {e['enroll_id']})", e["enroll_id"])

        self.dt_edit = QDateTimeEdit(QDateTime.currentDateTime())
        self.dt_edit.setCalendarPopup(True)
        self.dt_edit.setDisplayFormat("yyyy-MM-dd HH:mm:ss")

        self.state_combo = QComboBox()
        self.state_combo.addItem("Vào (Check-In)", 0)
        self.state_combo.addItem("Ra (Check-Out)", 1)

        self.note_edit = QLineEdit("Quên chấm công - HR bổ sung")

        form.addRow("Nhân viên:", self.emp_combo)
        form.addRow("Thời gian chấm:", self.dt_edit)
        form.addRow("Loại chấm:", self.state_combo)
        form.addRow("Lý do / Ghi chú:", self.note_edit)

        layout.addLayout(form)
        layout.addWidget(_make_buttons(self))

    def get_data(self) -> dict[str, Any]:
        return {
            "enroll_id": self.emp_combo.currentData(),
            "punch_time": self.dt_edit.dateTime().toString("yyyy-MM-dd HH:mm:ss"),
            "device_id": None,
            "device_sn": "MANUAL",
            "verify_mode": 0,
            "punch_state": self.state_combo.currentData(),
            "work_code": "0",
            "source": "MANUAL",
            "note": self.note_edit.text().strip(),
        }


class LeaveDialog(QDialog):
    def __init__(self, employees: list[dict[str, Any]], parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Khai báo Nghỉ phép / Công tác")
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.emp_combo = QComboBox()
        for e in employees:
            self.emp_combo.addItem(f"{e['emp_code']} - {e['full_name']}", e["id"])

        self.start_date = QDateEdit(QDate.currentDate())
        self.end_date = QDateEdit(QDate.currentDate())
        for de in (self.start_date, self.end_date):
            de.setCalendarPopup(True)
            de.setDisplayFormat("yyyy-MM-dd")

        self.type_combo = QComboBox()
        for code, (label, units) in LEAVE_TYPES.items():
            self.type_combo.addItem(f"{code} - {label} (Công: {units})", (code, units))

        self.reason_edit = QLineEdit()
        self.reason_edit.setPlaceholderText("VD: Nghỉ phép năm / Đi công tác tỉnh...")

        form.addRow("Nhân viên:", self.emp_combo)
        form.addRow("Từ ngày:", self.start_date)
        form.addRow("Đến ngày:", self.end_date)
        form.addRow("Loại nghỉ:", self.type_combo)
        form.addRow("Lý do:", self.reason_edit)

        layout.addLayout(form)
        layout.addWidget(_make_buttons(self))

    def accept(self) -> None:
        if self.end_date.date() < self.start_date.date():
            QMessageBox.warning(self, "Ngày không hợp lệ", "Đến ngày phải lớn hơn hoặc bằng Từ ngày.")
            return
        super().accept()

    def get_data(self) -> dict[str, Any]:
        code, units = self.type_combo.currentData()
        return {
            "employee_id": self.emp_combo.currentData(),
            "start_date": self.start_date.date().toString("yyyy-MM-dd"),
            "end_date": self.end_date.date().toString("yyyy-MM-dd"),
            "leave_type": code,
            "work_units": units,
            "reason": self.reason_edit.text().strip(),
        }


class HolidayDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Thêm Ngày lễ")
        self.setMinimumWidth(380)
        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.date_edit = QDateEdit(QDate.currentDate())
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("VD: Giỗ Tổ Hùng Vương")
        self.paid_chk = QCheckBox("Hưởng nguyên công ngày lễ (1.0 công)")
        self.paid_chk.setChecked(True)

        form.addRow("Ngày lễ:", self.date_edit)
        form.addRow("Tên ngày lễ *:", self.name_edit)
        form.addRow("", self.paid_chk)

        layout.addLayout(form)
        layout.addWidget(_make_buttons(self))

    def accept(self) -> None:
        if not self.name_edit.text().strip():
            QMessageBox.warning(self, "Thiếu thông tin", "Vui lòng nhập Tên ngày lễ.")
            return
        super().accept()

    def get_data(self) -> dict[str, Any]:
        return {
            "holiday_date": self.date_edit.date().toString("yyyy-MM-dd"),
            "name": self.name_edit.text().strip(),
            "paid": 1 if self.paid_chk.isChecked() else 0,
        }
