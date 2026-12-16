"""Cửa sổ chính (MainWindow) của phần mềm chấm công Desktop RJTime Pro."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from app.config import APP_NAME, APP_SUBTITLE, APP_VERSION, BACKUP_DIR, DEFAULT_ADMS_PORT
from app.database.db import Database
from app.database.seed import seed_demo_data
from app.devices.adms_server import ADMSPushServer
from app.ui.dialogs import CompanyDialog
from app.ui.pages import (
    AttendancePage,
    DashboardPage,
    DevicesPage,
    EmployeesPage,
    ReportsPage,
    ShiftsPage,
)


class _AdmsSignalBridge(QObject):
    """Cầu nối tín hiệu an toàn đa luồng từ luồng HTTP ADMS sang giao diện Qt."""

    log_received = Signal(str)
    punches_received = Signal(int, str)


class MainWindow(QMainWindow):
    def __init__(self, db: Database, auto_start_adms: bool = False) -> None:
        super().__init__()
        self.db = db
        self.setWindowTitle(f"{APP_NAME} v{APP_VERSION} — {APP_SUBTITLE}")
        self.resize(1320, 820)
        self.setMinimumSize(1040, 680)

        self._adms_bridge = _AdmsSignalBridge()
        self.adms_server = ADMSPushServer(
            db=self.db,
            host="0.0.0.0",
            port=DEFAULT_ADMS_PORT,
            on_event=self._adms_bridge.log_received.emit,
            on_new_punches=self._adms_bridge.punches_received.emit,
        )

        self._nav_buttons: list[QPushButton] = []
        self._build_menu()
        self._build_layout()
        self._build_statusbar()
        self._connect_signals()

        self._switch_page(0)
        self.refresh_all()

        if auto_start_adms:
            self.devices_page.toggle_adms_server()

    def _build_menu(self) -> None:
        mb = self.menuBar()

        # Hệ thống
        m_sys = mb.addMenu("&Hệ thống")
        act_company = QAction("Thông tin Công ty...", self)
        act_company.triggered.connect(self._open_company_dialog)
        m_sys.addAction(act_company)

        m_sys.addSeparator()
        act_backup = QAction("Sao lưu Cơ sở dữ liệu (.db)...", self)
        act_backup.triggered.connect(self._backup_database)
        m_sys.addAction(act_backup)

        act_restore = QAction("Khôi phục Cơ sở dữ liệu...", self)
        act_restore.triggered.connect(self._restore_database)
        m_sys.addAction(act_restore)

        m_sys.addSeparator()
        act_seed = QAction("Nạp dữ liệu mẫu (Demo)", self)
        act_seed.triggered.connect(self._seed_demo)
        m_sys.addAction(act_seed)

        m_sys.addSeparator()
        act_exit = QAction("Thoát", self)
        act_exit.triggered.connect(self.close)
        m_sys.addAction(act_exit)

        # Thiết bị
        m_dev = mb.addMenu("&Máy chấm công")
        act_adms = QAction("Bật / Tắt ADMS Push Server", self)
        act_adms.triggered.connect(lambda: self.devices_page.toggle_adms_server())
        m_dev.addAction(act_adms)

        act_usb = QAction("Nhập file chấm công từ USB (attlog.dat)...", self)
        act_usb.triggered.connect(self._quick_usb_import)
        m_dev.addAction(act_usb)

        # Trợ giúp
        m_help = mb.addMenu("&Trợ giúp")
        act_guide = QAction("Hướng dẫn kết nối Ronald Jack / ZKTeco", self)
        act_guide.triggered.connect(self._show_connection_guide)
        m_help.addAction(act_guide)

        act_about = QAction(f"Giới thiệu {APP_NAME}", self)
        act_about.triggered.connect(self._show_about)
        m_help.addAction(act_about)

    def _build_layout(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        main_row = QHBoxLayout(central)
        main_row.setContentsMargins(0, 0, 0, 0)
        main_row.setSpacing(0)

        # Left Sidebar
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sb_layout = QVBoxLayout(sidebar)
        sb_layout.setContentsMargins(14, 18, 14, 16)
        sb_layout.setSpacing(6)

        lbl_brand = QLabel(APP_NAME)
        lbl_brand.setObjectName("SidebarBrandTitle")
        lbl_sub = QLabel("Chấm công Ronald Jack / ZKTeco")
        lbl_sub.setObjectName("SidebarBrandSub")
        sb_layout.addWidget(lbl_brand)
        sb_layout.addWidget(lbl_sub)

        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet("color: #1E3A5F; margin: 10px 0;")
        sb_layout.addWidget(sep)

        nav_items = [
            "Tổng quan",
            "Máy chấm công",
            "Nhân sự && Phòng ban",
            "Ca && Lịch trình",
            "Dữ liệu && Nghỉ phép",
            "Tính công && Báo cáo",
        ]
        for idx, text in enumerate(nav_items):
            btn = QPushButton(text)
            btn.setProperty("class", "NavButton")
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _checked=False, i=idx: self._switch_page(i))
            sb_layout.addWidget(btn)
            self._nav_buttons.append(btn)

        sb_layout.addStretch()

        lbl_ver = QLabel(f"Phiên bản {APP_VERSION}\nLAN 4370 • ADMS • USB")
        lbl_ver.setStyleSheet("color: #64748B; font-size: 11px; padding: 6px 4px;")
        sb_layout.addWidget(lbl_ver)

        main_row.addWidget(sidebar)

        # Stacked Pages
        self.stack = QStackedWidget()
        self.dashboard_page = DashboardPage(self.db)
        self.devices_page = DevicesPage(self.db, self.adms_server)
        self.employees_page = EmployeesPage(self.db)
        self.shifts_page = ShiftsPage(self.db)
        self.attendance_page = AttendancePage(self.db)
        self.reports_page = ReportsPage(self.db)

        self.pages = [
            self.dashboard_page,
            self.devices_page,
            self.employees_page,
            self.shifts_page,
            self.attendance_page,
            self.reports_page,
        ]
        for page in self.pages:
            self.stack.addWidget(page)

        main_row.addWidget(self.stack, 1)

    def _build_statusbar(self) -> None:
        sb = QStatusBar()
        self.setStatusBar(sb)
        self.lbl_adms_status = QLabel("ADMS Server: Đang tắt")
        self.lbl_adms_status.setStyleSheet("font-weight: 600; color: #64748B; padding-right: 12px;")
        self.lbl_db_status = QLabel("")
        sb.addPermanentWidget(self.lbl_adms_status)
        sb.addWidget(self.lbl_db_status)

    def _connect_signals(self) -> None:
        self.dashboard_page.navigate_requested.connect(self._switch_page)
        self.devices_page.data_changed.connect(self.refresh_all)
        self.devices_page.adms_status_changed.connect(self._update_adms_indicator)
        self.employees_page.data_changed.connect(self.refresh_all)
        self.shifts_page.data_changed.connect(self.refresh_all)
        self.attendance_page.data_changed.connect(self.refresh_all)

        self._adms_bridge.log_received.connect(self.devices_page.append_adms_log)
        self._adms_bridge.punches_received.connect(self._on_adms_new_punches)

    def _switch_page(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        for idx, btn in enumerate(self._nav_buttons):
            btn.setProperty("active", idx == index)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        # Làm mới trang hiện tại
        self.pages[index].refresh()

    def refresh_all(self) -> None:
        idx = self.stack.currentIndex()
        if 0 <= idx < len(self.pages):
            self.pages[idx].refresh()
        stats = self.db.get_dashboard_stats()
        self.lbl_db_status.setText(
            f"CSDL: {self.db.db_path.name}  |  Nhân sự: {stats['total_employees']}  |  "
            f"Thiết bị: {stats['total_devices']}  |  Tổng log: {stats['total_logs']:,}"
        )

    def _update_adms_indicator(self, running: bool, port: int) -> None:
        if running:
            self.lbl_adms_status.setText(f"● ADMS Server: Đang chạy (Cổng {port})")
            self.lbl_adms_status.setStyleSheet("font-weight: 700; color: #059669; padding-right: 12px;")
        else:
            self.lbl_adms_status.setText("○ ADMS Server: Đang tắt")
            self.lbl_adms_status.setStyleSheet("font-weight: 600; color: #64748B; padding-right: 12px;")

    def _on_adms_new_punches(self, count: int, sn: str) -> None:
        self.statusBar().showMessage(f"ADMS: Vừa nhận {count} lượt chấm mới từ thiết bị {sn}", 6000)
        self.refresh_all()

    def _open_company_dialog(self) -> None:
        dlg = CompanyDialog(self.db.get_company_info(), parent=self)
        if dlg.exec():
            d = dlg.get_data()
            self.db.update_company_info(d["name"], d["address"], d["phone"], d["tax_code"])
            self.refresh_all()

    def _backup_database(self) -> None:
        default_file = Path(BACKUP_DIR) / f"rjtime_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
        dest, _ = QFileDialog.getSaveFileName(
            self, "Sao lưu Cơ sở dữ liệu SQLite", str(default_file), "SQLite Database (*.db)"
        )
        if not dest:
            return
        try:
            self.db.backup_to(dest)
            QMessageBox.information(self, "Sao lưu thành công", f"Đã lưu bản sao lưu tại:\n{dest}")
        except Exception as exc:
            QMessageBox.critical(self, "Lỗi sao lưu", str(exc))

    def _restore_database(self) -> None:
        src, _ = QFileDialog.getOpenFileName(
            self, "Chọn file sao lưu để khôi phục", str(BACKUP_DIR), "SQLite Database (*.db)"
        )
        if not src:
            return
        if QMessageBox.warning(
            self,
            "Xác nhận khôi phục",
            "Khôi phục CSDL sẽ ghi đè toàn bộ dữ liệu hiện tại. Bạn có muốn tiếp tục?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        ) == QMessageBox.Yes:
            try:
                self.db.restore_from(src)
                self.refresh_all()
                QMessageBox.information(self, "Khôi phục thành công", "Đã khôi phục cơ sở dữ liệu thành công.")
            except Exception as exc:
                QMessageBox.critical(self, "Lỗi khôi phục", str(exc))

    def _seed_demo(self) -> None:
        if self.db.list_departments():
            QMessageBox.information(
                self,
                "Đã có dữ liệu",
                "CSDL hiện đã có phòng ban và dữ liệu. Để tạo mới hoàn toàn, hãy xóa file data/rjtime_pro.db và mở lại ứng dụng.",
            )
            return
        seed_demo_data(self.db)
        self.refresh_all()
        QMessageBox.information(self, "Thành công", "Đã nạp dữ liệu mẫu doanh nghiệp thành công.")

    def _quick_usb_import(self) -> None:
        self._switch_page(1)
        self.devices_page._browse_usb_file()

    def _show_connection_guide(self) -> None:
        QMessageBox.information(
            self,
            "Hướng dẫn kết nối máy chấm công Ronald Jack / ZKTeco",
            "1. Kết nối Mạng LAN (Cổng 4370):\n"
            "   - Cắm dây mạng cho máy chấm công cùng lớp mạng với máy tính.\n"
            "   - Xem IP trên máy chấm công: Menu -> Thiết lập liên kết -> Ethernet.\n"
            "   - Vào mục 'Máy chấm công' -> Thêm máy (chế độ LAN, cổng 4370) -> Kiểm tra kết nối -> Tải dữ liệu.\n\n"
            "2. Kết nối Tự động qua ADMS (Cloud Push):\n"
            "   - Bật 'ADMS Push Server' trong mục Máy chấm công (mặc định cổng 8081).\n"
            "   - Trên máy chấm công: Menu -> Thiết lập liên kết -> Cài đặt máy chủ đám mây (ADMS) -> nhập IP máy tính và cổng 8081.\n"
            "   - Mở cổng 8081 trong Windows Firewall nếu máy tính chặn.\n\n"
            "3. Nhập từ USB (không cần mạng):\n"
            "   - Cắm USB vào máy chấm công -> Menu -> Quản lý USB -> Tải dữ liệu chấm công (tạo file *_attlog.dat).\n"
            "   - Chọn file trong mục 'Nhập dữ liệu từ USB' để nạp vào phần mềm.",
        )

    def _show_about(self) -> None:
        QMessageBox.about(
            self,
            f"Giới thiệu {APP_NAME}",
            f"<h3>{APP_NAME} v{APP_VERSION}</h3>"
            f"<p>{APP_SUBTITLE}</p>"
            "<p>Giải pháp quản lý chấm công Desktop thay thế tương đương Ronald Jack Pro, "
            "xây dựng bằng Python + PySide6 (Qt6) + SQLite + pyzk + ADMS Push Server + openpyxl.</p>"
            "<p>Không cần cài SQL Server hay đăng ký DLL 32-bit phức tạp.</p>",
        )

    def closeEvent(self, event) -> None:  # noqa: N802
        self.adms_server.stop()
        super().closeEvent(event)
