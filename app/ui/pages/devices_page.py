"""Trang Quản lý Máy chấm công: LAN (cổng 4370), ADMS Push Server (/iclock/cdata) và Import USB."""

from __future__ import annotations

import socket
from pathlib import Path
from typing import Any, Callable

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.config import DATA_DIR, DEFAULT_ADMS_PORT
from app.database.db import Database
from app.devices.adms_server import ADMSPushServer, send_test_adms_push
from app.devices.usb_importer import generate_sample_attlog_file, import_usb_attendance_file
from app.devices.zk_lan import DeviceConnector
from app.ui.dialogs import DeviceDialog


class _DeviceTaskWorker(QThread):
    succeeded = Signal(str)
    failed = Signal(str)

    def __init__(self, fn: Callable[[], str]) -> None:
        super().__init__()
        self.fn = fn

    def run(self) -> None:
        try:
            msg = self.fn()
            self.succeeded.emit(msg)
        except Exception as exc:
            self.failed.emit(str(exc))


def _get_local_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


class DevicesPage(QWidget):
    data_changed = Signal()
    adms_status_changed = Signal(bool, int)

    def __init__(self, db: Database, adms_server: ADMSPushServer, parent=None) -> None:
        super().__init__(parent)
        self.db = db
        self.adms_server = adms_server
        self.connector = DeviceConnector(db)
        self._devices: list[dict[str, Any]] = []
        self._worker: _DeviceTaskWorker | None = None
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        # Title
        title = QLabel("Quản lý Máy chấm công & Kết nối Dữ liệu")
        title.setProperty("class", "PageTitle")
        sub = QLabel("Hỗ trợ đầy đủ: Mạng LAN (TCP/UDP cổng 4370), ADMS Push Server (/iclock/cdata), và Nhập file USB (attlog.dat)")
        sub.setProperty("class", "PageSubtitle")
        root.addWidget(title)
        root.addWidget(sub)

        splitter = QSplitter(Qt.Vertical)

        # ==============================================================
        # TOP: DANH SÁCH MÁY & THAO TÁC LAN / GIẢ LẬP
        # ==============================================================
        top_box = QGroupBox("1. Danh sách Thiết bị && Kết nối Mạng LAN (Cổng 4370) / Chế độ Giả lập")
        top_layout = QVBoxLayout(top_box)

        btn_row1 = QHBoxLayout()
        btn_add = QPushButton("+ Thêm máy")
        btn_add.setProperty("class", "PrimaryButton")
        btn_add.clicked.connect(self._add_device)

        btn_edit = QPushButton("Sửa cấu hình")
        btn_edit.clicked.connect(self._edit_device)

        btn_del = QPushButton("Xóa máy")
        btn_del.setProperty("class", "DangerButton")
        btn_del.clicked.connect(self._delete_device)

        btn_test = QPushButton("Kiểm tra kết nối")
        btn_test.clicked.connect(self._test_connection)

        btn_dl_att = QPushButton("Tải dữ liệu chấm công")
        btn_dl_att.setProperty("class", "SuccessButton")
        btn_dl_att.clicked.connect(self._download_attendance)

        for b in (btn_add, btn_edit, btn_del, btn_test, btn_dl_att):
            btn_row1.addWidget(b)
        btn_row1.addStretch()
        top_layout.addLayout(btn_row1)

        btn_row2 = QHBoxLayout()
        btn_dl_usr = QPushButton("Tải NV từ máy")
        btn_dl_usr.clicked.connect(self._download_users)

        btn_ul_usr = QPushButton("Đẩy NV lên máy")
        btn_ul_usr.clicked.connect(self._upload_users)

        btn_sync_time = QPushButton("Đồng bộ giờ máy")
        btn_sync_time.clicked.connect(self._sync_time)

        btn_clear = QPushButton("Xóa log trên máy")
        btn_clear.setProperty("class", "WarningButton")
        btn_clear.clicked.connect(self._clear_logs)

        for b in (btn_dl_usr, btn_ul_usr, btn_sync_time, btn_clear):
            btn_row2.addWidget(b)
        btn_row2.addStretch()
        top_layout.addLayout(btn_row2)

        self.dev_table = QTableWidget(0, 9)
        self.dev_table.setHorizontalHeaderLabels([
            "ID", "Tên máy chấm công", "Chế độ", "IP", "Cổng", "Serial (SN)", "Trạng thái", "NV / Log", "Đồng bộ cuối"
        ])
        self.dev_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.dev_table.setColumnWidth(0, 45)
        self.dev_table.setColumnWidth(2, 95)
        self.dev_table.setColumnWidth(3, 115)
        self.dev_table.setColumnWidth(4, 60)
        self.dev_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.dev_table.setSelectionMode(QTableWidget.SingleSelection)
        self.dev_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.dev_table.verticalHeader().setVisible(False)
        self.dev_table.setAlternatingRowColors(True)
        top_layout.addWidget(self.dev_table)

        splitter.addWidget(top_box)

        # ==============================================================
        # BOTTOM: ADMS PUSH SERVER + IMPORT USB
        # ==============================================================
        bottom_widget = QWidget()
        bottom_row = QHBoxLayout(bottom_widget)
        bottom_row.setContentsMargins(0, 0, 0, 0)
        bottom_row.setSpacing(12)

        # ADMS Box
        adms_box = QGroupBox("2. ADMS / iClock Push Server (Nhận dữ liệu chấm công tự động)")
        adms_layout = QVBoxLayout(adms_box)

        ctrl_row = QHBoxLayout()
        ctrl_row.addWidget(QLabel("Cổng HTTP:"))
        self.adms_port_spin = QSpinBox()
        self.adms_port_spin.setRange(1024, 65535)
        self.adms_port_spin.setValue(DEFAULT_ADMS_PORT)
        ctrl_row.addWidget(self.adms_port_spin)

        self.btn_adms_toggle = QPushButton("Khởi động ADMS Server")
        self.btn_adms_toggle.setProperty("class", "SuccessButton")
        self.btn_adms_toggle.clicked.connect(self.toggle_adms_server)
        ctrl_row.addWidget(self.btn_adms_toggle)

        self.btn_adms_test = QPushButton("Gửi gói ADMS mẫu")
        self.btn_adms_test.clicked.connect(self._send_test_adms)
        ctrl_row.addWidget(self.btn_adms_test)
        ctrl_row.addStretch()
        adms_layout.addLayout(ctrl_row)

        local_ip = _get_local_ip()
        self.lbl_adms_hint = QLabel(
            f"Cấu hình trên máy chấm công Ronald Jack (Cloud Server / ADMS): Server IP = {local_ip} | Port = {DEFAULT_ADMS_PORT} | Endpoint: /iclock/cdata"
        )
        self.lbl_adms_hint.setStyleSheet("color: #334155; font-size: 12px; padding: 4px; background: #EFF6FF; border-radius: 5px;")
        self.lbl_adms_hint.setWordWrap(True)
        adms_layout.addWidget(self.lbl_adms_hint)

        self.adms_log_view = QPlainTextEdit()
        self.adms_log_view.setReadOnly(True)
        self.adms_log_view.setPlaceholderText("Nhật ký kết nối ADMS Push Server sẽ hiển thị thời gian thực tại đây...")
        self.adms_log_view.setMaximumBlockCount(300)
        adms_layout.addWidget(self.adms_log_view)
        bottom_row.addWidget(adms_box, 3)

        # USB Box
        usb_box = QGroupBox("3. Nhập dữ liệu từ USB (attlog.dat / CSV)")
        usb_layout = QVBoxLayout(usb_box)

        usb_info = QLabel(
            "Hỗ trợ đọc trực tiếp file *_attlog.dat xuất từ USB của mọi dòng máy Ronald Jack / ZKTeco, "
            "hoặc file CSV/TXT. Tự động lọc bỏ các bản ghi trùng lặp."
        )
        usb_info.setWordWrap(True)
        usb_info.setStyleSheet("color: #475569; font-size: 12px;")
        usb_layout.addWidget(usb_info)

        self.usb_path_edit = QLineEdit()
        self.usb_path_edit.setPlaceholderText("Chọn file attlog.dat hoặc .csv ...")
        usb_layout.addWidget(self.usb_path_edit)

        usb_btn_row = QHBoxLayout()
        btn_browse = QPushButton("Chọn file USB...")
        btn_browse.clicked.connect(self._browse_usb_file)
        btn_import = QPushButton("Nhập vào CSDL")
        btn_import.setProperty("class", "PrimaryButton")
        btn_import.clicked.connect(self._import_usb_file)
        usb_btn_row.addWidget(btn_browse)
        usb_btn_row.addWidget(btn_import)
        usb_layout.addLayout(usb_btn_row)

        btn_sample_usb = QPushButton("Tạo file 1_attlog.dat mẫu để test")
        btn_sample_usb.clicked.connect(self._create_sample_usb)
        usb_layout.addWidget(btn_sample_usb)

        self.lbl_usb_result = QLabel("")
        self.lbl_usb_result.setWordWrap(True)
        self.lbl_usb_result.setStyleSheet("color: #059669; font-weight: 600;")
        usb_layout.addWidget(self.lbl_usb_result)
        usb_layout.addStretch()

        bottom_row.addWidget(usb_box, 2)
        splitter.addWidget(bottom_widget)
        splitter.setSizes([340, 260])

        root.addWidget(splitter, 1)

    def refresh(self) -> None:
        self._devices = self.db.list_devices()
        self.dev_table.setRowCount(len(self._devices))
        for r, dev in enumerate(self._devices):
            self.dev_table.setItem(r, 0, QTableWidgetItem(str(dev["id"])))
            self.dev_table.setItem(r, 1, QTableWidgetItem(dev["name"]))
            self.dev_table.setItem(r, 2, QTableWidgetItem(dev["connection_mode"]))
            self.dev_table.setItem(r, 3, QTableWidgetItem(dev["ip_address"]))
            self.dev_table.setItem(r, 4, QTableWidgetItem(str(dev["port"])))
            self.dev_table.setItem(r, 5, QTableWidgetItem(dev["serial_number"] or "-"))
            st_item = QTableWidgetItem(dev["status"])
            if "Online" in dev["status"] or "Đã kết nối" in dev["status"]:
                st_item.setForeground(Qt.darkGreen)
            self.dev_table.setItem(r, 6, st_item)
            self.dev_table.setItem(r, 7, QTableWidgetItem(f"{dev['user_count']} NV / {dev['log_count']} log"))
            self.dev_table.setItem(r, 8, QTableWidgetItem(dev["last_sync"] or "-"))
        if self._devices and self.dev_table.currentRow() < 0:
            self.dev_table.selectRow(0)
        self._sync_adms_button_state()

    def _selected_device(self) -> dict[str, Any] | None:
        row = self.dev_table.currentRow()
        if 0 <= row < len(self._devices):
            return self._devices[row]
        QMessageBox.information(self, "Chưa chọn máy", "Vui lòng chọn một máy chấm công trong danh sách.")
        return None

    def _run_bg(self, task_fn: Callable[[], str]) -> None:
        if self._worker and self._worker.isRunning():
            QMessageBox.information(self, "Đang xử lý", "Vui lòng đợi thao tác kết nối hiện tại hoàn tất.")
            return
        self.setCursor(Qt.WaitCursor)
        self._worker = _DeviceTaskWorker(task_fn)
        self._worker.succeeded.connect(self._on_task_done)
        self._worker.failed.connect(self._on_task_error)
        self._worker.start()

    def _on_task_done(self, msg: str) -> None:
        self.unsetCursor()
        self.refresh()
        self.data_changed.emit()
        QMessageBox.information(self, "Thành công", msg)

    def _on_task_error(self, err: str) -> None:
        self.unsetCursor()
        self.refresh()
        QMessageBox.warning(self, "Lỗi kết nối thiết bị", err)

    def _add_device(self) -> None:
        dlg = DeviceDialog(parent=self)
        if dlg.exec():
            self.db.save_device(dlg.get_data())
            self.refresh()
            self.data_changed.emit()

    def _edit_device(self) -> None:
        dev = self._selected_device()
        if not dev:
            return
        dlg = DeviceDialog(device=dev, parent=self)
        if dlg.exec():
            data = {**dev, **dlg.get_data()}
            self.db.save_device(data, device_id=dev["id"])
            self.refresh()
            self.data_changed.emit()

    def _delete_device(self) -> None:
        dev = self._selected_device()
        if not dev:
            return
        if QMessageBox.question(self, "Xác nhận xóa", f"Bạn có chắc muốn xóa máy '{dev['name']}'?") == QMessageBox.Yes:
            self.db.delete_device(dev["id"])
            self.refresh()
            self.data_changed.emit()

    def _test_connection(self) -> None:
        dev = self._selected_device()
        if not dev:
            return

        def job() -> str:
            info = self.connector.test_connection(dev)
            return (
                f"Kết nối thành công tới: {info.device_name}\n"
                f"• Serial Number: {info.serial_number}\n"
                f"• Firmware: {info.firmware_version}\n"
                f"• Nhân viên trên máy: {info.user_count}\n"
                f"• Lượt chấm trên máy: {info.log_count}\n"
                f"• Thời gian máy: {info.device_time}"
            )

        self._run_bg(job)

    def _download_attendance(self) -> None:
        dev = self._selected_device()
        if not dev:
            return

        def job() -> str:
            res = self.connector.download_attendance(dev)
            return (
                f"Đã tải dữ liệu chấm công từ '{dev['name']}':\n"
                f"• Tổng bản ghi đọc được: {res['total']}\n"
                f"• Lưu mới vào CSDL: {res['inserted']}\n"
                f"• Bỏ qua (đã tồn tại): {res['duplicates']}"
            )

        self._run_bg(job)

    def _download_users(self) -> None:
        dev = self._selected_device()
        if not dev:
            return

        def job() -> str:
            res = self.connector.download_users(dev)
            return (
                f"Đã đồng bộ danh sách nhân viên từ '{dev['name']}':\n"
                f"• Tổng người dùng trên máy: {res['total']}\n"
                f"• Thêm mới vào phần mềm: {res['created']}\n"
                f"• Cập nhật thông tin: {res['updated']}"
            )

        self._run_bg(job)

    def _upload_users(self) -> None:
        dev = self._selected_device()
        if not dev:
            return
        emps = self.db.list_employees(active_only=True)
        if not emps:
            QMessageBox.information(self, "Trống", "Chưa có nhân viên nào để đẩy lên máy.")
            return

        def job() -> str:
            count = self.connector.upload_employees(dev, emps, adms_server=self.adms_server)
            return f"Đã đẩy thành công {count} nhân viên lên máy '{dev['name']}' (bảo toàn ID chấm công & vân tay)."

        self._run_bg(job)

    def _sync_time(self) -> None:
        dev = self._selected_device()
        if not dev:
            return

        def job() -> str:
            ts = self.connector.sync_device_time(dev)
            return f"Đã đồng bộ giờ máy chấm công '{dev['name']}' thành: {ts}"

        self._run_bg(job)

    def _clear_logs(self) -> None:
        dev = self._selected_device()
        if not dev:
            return
        ans = QMessageBox.warning(
            self,
            "Cảnh báo xóa dữ liệu trên máy",
            f"Bạn có chắc chắn muốn XÓA TOÀN BỘ bộ nhớ chấm công trên thiết bị '{dev['name']}'?\n"
            "(Dữ liệu đã tải về máy tính vẫn được giữ nguyên).",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if ans != QMessageBox.Yes:
            return

        def job() -> str:
            self.connector.clear_attendance_logs(dev)
            return f"Đã xóa bộ nhớ chấm công trên máy '{dev['name']}'."

        self._run_bg(job)

    # ------------------------------------------------------------------
    # ADMS Controls
    # ------------------------------------------------------------------
    def append_adms_log(self, line: str) -> None:
        self.adms_log_view.appendPlainText(line)

    def _sync_adms_button_state(self) -> None:
        running = self.adms_server.is_running
        self.adms_port_spin.setEnabled(not running)
        if running:
            self.btn_adms_toggle.setText("Dừng ADMS Server")
            self.btn_adms_toggle.setProperty("class", "DangerButton")
        else:
            self.btn_adms_toggle.setText("Khởi động ADMS Server")
            self.btn_adms_toggle.setProperty("class", "SuccessButton")
        self.btn_adms_toggle.style().unpolish(self.btn_adms_toggle)
        self.btn_adms_toggle.style().polish(self.btn_adms_toggle)
        local_ip = _get_local_ip()
        self.lbl_adms_hint.setText(
            f"Cấu hình trên máy chấm công Ronald Jack (Cloud Server / ADMS): Server IP = {local_ip} | Port = {self.adms_port_spin.value()} | Endpoint: /iclock/cdata"
        )

    def toggle_adms_server(self) -> None:
        if self.adms_server.is_running:
            self.adms_server.stop()
            self._sync_adms_button_state()
            self.adms_status_changed.emit(False, self.adms_port_spin.value())
        else:
            port = self.adms_port_spin.value()
            try:
                self.adms_server.start(port=port)
                self._sync_adms_button_state()
                self.adms_status_changed.emit(True, port)
            except Exception as exc:
                QMessageBox.critical(self, "Không thể bật ADMS Server", f"Lỗi mở cổng {port}: {exc}")

    def _send_test_adms(self) -> None:
        if not self.adms_server.is_running:
            self.toggle_adms_server()
            if not self.adms_server.is_running:
                return
        emps = self.db.list_employees(active_only=True)
        eid = emps[0]["enroll_id"] if emps else "1001"
        try:
            resp = send_test_adms_push(self.adms_server.port, "RJ800WIFI2026003", eid)
            self.refresh()
            self.data_changed.emit()
            QMessageBox.information(
                self,
                "ADMS Push thành công",
                f"Đã gửi gói chấm công giả lập (ID {eid}) tới ADMS Server.\nPhản hồi từ server: {resp}",
            )
        except Exception as exc:
            QMessageBox.warning(self, "Lỗi test ADMS", str(exc))

    # ------------------------------------------------------------------
    # USB Import
    # ------------------------------------------------------------------
    def _browse_usb_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Chọn file chấm công từ USB (attlog.dat / CSV)",
            str(DATA_DIR),
            "Attendance Files (*.dat *.txt *.csv);;All Files (*)",
        )
        if path:
            self.usb_path_edit.setText(path)

    def _import_usb_file(self) -> None:
        path = self.usb_path_edit.text().strip()
        if not path:
            self._browse_usb_file()
            path = self.usb_path_edit.text().strip()
        if not path:
            return
        try:
            res = import_usb_attendance_file(self.db, path)
            msg = (
                f"Nhập thành công: đọc {res['parsed']} dòng | "
                f"Lưu mới: {res['inserted']} | Trùng bỏ qua: {res['duplicates']} | "
                f"Tạo mới NV: {res['created_employees']}"
            )
            self.lbl_usb_result.setText(msg)
            self.data_changed.emit()
            QMessageBox.information(self, "Nhập USB thành công", msg)
        except Exception as exc:
            QMessageBox.critical(self, "Lỗi đọc file USB", str(exc))

    def _create_sample_usb(self) -> None:
        emps = self.db.list_employees(active_only=True)
        eids = [e["enroll_id"] for e in emps[:5]] if emps else ["1001", "1002", "1003"]
        sample_path = Path(DATA_DIR) / "1_attlog_sample.dat"
        generate_sample_attlog_file(sample_path, eids)
        self.usb_path_edit.setText(str(sample_path))
        self.lbl_usb_result.setText(f"Đã tạo file mẫu: {sample_path.name}. Bấm 'Nhập vào CSDL' để thử ngay!")
