"""Cửa sổ chính (MainWindow) phong cách Ronald Jack Pro: Ribbon 6 Tab + Tabbed MDI Workspace."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QStatusBar,
    QTabBar,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.config import APP_NAME, APP_SUBTITLE, APP_VERSION, BACKUP_DIR, DEFAULT_ADMS_PORT
from app.database.db import Database
from app.database.seed import seed_demo_data
from app.devices.adms_server import ADMSPushServer
from app.ui.dialogs import CompanyDialog
from app.ui.icons import make_icon
from app.ui.pages import (
    AttendancePage,
    DashboardPage,
    DevicesPage,
    EmployeesPage,
    ReportsPage,
    ShiftsPage,
)
from app.ui.ribbon import RonaldJackRibbon


class _AdmsSignalBridge(QObject):
    """Cầu nối tín hiệu an toàn đa luồng từ luồng HTTP ADMS sang giao diện Qt."""

    log_received = Signal(str)
    punches_received = Signal(int, str)


class MainWindow(QMainWindow):
    def __init__(self, db: Database, auto_start_adms: bool = False) -> None:
        super().__init__()
        self.db = db
        self.setWindowTitle(f"{APP_NAME} v{APP_VERSION} — {APP_SUBTITLE}")
        self.resize(1340, 840)
        self.setMinimumSize(1060, 680)

        self._adms_bridge = _AdmsSignalBridge()
        self.adms_server = ADMSPushServer(
            db=self.db,
            host="0.0.0.0",
            port=DEFAULT_ADMS_PORT,
            on_event=self._adms_bridge.log_received.emit,
            on_new_punches=self._adms_bridge.punches_received.emit,
        )

        self._build_layout()
        self._build_statusbar()
        self._connect_signals()

        self._switch_page(0)
        self.refresh_all()

        if auto_start_adms:
            self.devices_page.toggle_adms_server()

    def _build_layout(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # 1. Thanh Ribbon chuẩn Ronald Jack Pro ở trên cùng
        self.ribbon = RonaldJackRibbon()
        root.addWidget(self.ribbon)

        # 2. Vùng làm việc đa Tab (Tabbed MDI Workspace kiểu Ronald Jack Pro)
        ws_wrap = QWidget()
        ws_layout = QVBoxLayout(ws_wrap)
        ws_layout.setContentsMargins(6, 4, 6, 4)
        ws_layout.setSpacing(0)

        self.workspace_tabs = QTabWidget()
        self.workspace_tabs.setObjectName("WorkspaceTabs")
        self.workspace_tabs.setTabsClosable(True)
        self.workspace_tabs.setMovable(True)
        self.workspace_tabs.tabCloseRequested.connect(self._close_workspace_tab)
        self.workspace_tabs.currentChanged.connect(self._on_workspace_tab_changed)

        # Khởi tạo 6 trang chức năng (mở theo yêu cầu giống MDI của Ronald Jack Pro)
        self.dashboard_page = DashboardPage(self.db)
        self.devices_page = DevicesPage(self.db, self.adms_server)
        self.employees_page = EmployeesPage(self.db, self.adms_server)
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
        self._page_meta = [
            ("Trang chủ", "home"),
            ("Khai báo & Kết nối Máy chấm công", "device"),
            ("Quản lý Nhân viên & Phòng ban", "employees"),
            ("Cài đặt Ca & Lịch trình làm việc", "schedule"),
            ("Dữ liệu Chấm công, Nghỉ phép & Ngày lễ", "leave"),
            ("Xem công và Xuất báo biểu", "report"),
        ]

        # Mở sẵn Tab Trang chủ (không cho đóng tab Trang chủ)
        self._open_page_tab(0)
        ws_layout.addWidget(self.workspace_tabs)
        root.addWidget(ws_wrap, 1)

    def _build_statusbar(self) -> None:
        sb = QStatusBar()
        self.setStatusBar(sb)

        self.lbl_user = QLabel("  Người dùng: Quản trị viên (Admin)  ")
        self.lbl_user.setStyleSheet("font-weight: 700; color: #1E4278;")

        self.lbl_db_status = QLabel("")
        self.lbl_adms_status = QLabel("○ ADMS Server: Đang tắt")
        self.lbl_adms_status.setStyleSheet("font-weight: 600; color: #475569; padding: 0 10px;")

        self.lbl_clock = QLabel(datetime.now().strftime("%d/%m/%Y %H:%M:%S"))
        self.lbl_clock.setStyleSheet("font-weight: 600; color: #1E4278; padding: 0 8px;")

        sb.addWidget(self.lbl_user)
        sb.addWidget(self.lbl_db_status, 1)
        sb.addPermanentWidget(self.lbl_adms_status)
        sb.addPermanentWidget(self.lbl_clock)

        self._clock_timer = QTimer(self)
        self._clock_timer.timeout.connect(
            lambda: self.lbl_clock.setText(datetime.now().strftime("%d/%m/%Y %H:%M:%S"))
        )
        self._clock_timer.start(1000)

    def _connect_signals(self) -> None:
        self.ribbon.action_triggered.connect(self._handle_ribbon_action)
        self.dashboard_page.navigate_requested.connect(self._switch_page)
        self.devices_page.data_changed.connect(self.refresh_all)
        self.devices_page.adms_status_changed.connect(self._update_adms_indicator)
        self.employees_page.data_changed.connect(self.refresh_all)
        self.shifts_page.data_changed.connect(self.refresh_all)
        self.attendance_page.data_changed.connect(self.refresh_all)

        self._adms_bridge.log_received.connect(self.devices_page.append_adms_log)
        self._adms_bridge.punches_received.connect(self._on_adms_new_punches)

    # ------------------------------------------------------------------
    # Tabbed Workspace Management
    # ------------------------------------------------------------------
    def _open_page_tab(self, page_index: int) -> QWidget:
        widget = self.pages[page_index]
        existing_idx = self.workspace_tabs.indexOf(widget)
        if existing_idx < 0:
            title, icon_name = self._page_meta[page_index]
            existing_idx = self.workspace_tabs.addTab(widget, make_icon(icon_name, 16), title.replace("&", "&&"))
            if page_index == 0:
                # Ẩn nút đóng (X) ở tab Trang chủ
                self.workspace_tabs.tabBar().setTabButton(existing_idx, QTabBar.RightSide, None)
                self.workspace_tabs.tabBar().setTabButton(existing_idx, QTabBar.LeftSide, None)
        self.workspace_tabs.setCurrentIndex(existing_idx)
        widget.refresh()
        return widget

    def _switch_page(self, index: int) -> None:
        if 0 <= index < len(self.pages):
            self._open_page_tab(index)

    def _close_workspace_tab(self, tab_index: int) -> None:
        widget = self.workspace_tabs.widget(tab_index)
        if widget is self.dashboard_page:
            return
        self.workspace_tabs.removeTab(tab_index)

    def _on_workspace_tab_changed(self, tab_index: int) -> None:
        widget = self.workspace_tabs.widget(tab_index)
        if widget is not None and hasattr(widget, "refresh"):
            widget.refresh()

    # ------------------------------------------------------------------
    # Ribbon Action Dispatcher
    # ------------------------------------------------------------------
    def _handle_ribbon_action(self, action_id: str) -> None:
        if action_id == "open_home":
            self._switch_page(0)
        elif action_id == "open_devices":
            self._switch_page(1)
        elif action_id == "quick_download_att":
            self._switch_page(1)
            self.devices_page._download_attendance()
        elif action_id == "quick_download_users":
            self._switch_page(2)
            self.employees_page._download_users_from_device()
        elif action_id == "quick_upload_users":
            self._switch_page(2)
            self.employees_page._upload_checked_employees()
        elif action_id == "quick_sync_time":
            self._switch_page(1)
            self.devices_page._sync_time()
        elif action_id == "toggle_adms":
            self._switch_page(1)
            self.devices_page.toggle_adms_server()
        elif action_id == "quick_usb":
            self._switch_page(1)
            self.devices_page._browse_usb_file()
        elif action_id == "open_company":
            self._open_company_dialog()
        elif action_id == "open_employees":
            self._switch_page(2)
        elif action_id == "add_employee":
            self._switch_page(2)
            self.employees_page._add_employee()
        elif action_id == "open_shifts":
            self._switch_page(3)
            self.shifts_page.tabs.setCurrentIndex(0)
        elif action_id == "open_schedules":
            self._switch_page(3)
            self.shifts_page.tabs.setCurrentIndex(1)
        elif action_id == "open_assign_schedule":
            self._switch_page(3)
            self.shifts_page.tabs.setCurrentIndex(2)
        elif action_id == "open_raw_logs":
            self._switch_page(4)
            self.attendance_page.tabs.setCurrentIndex(0)
        elif action_id == "open_leaves":
            self._switch_page(4)
            self.attendance_page.tabs.setCurrentIndex(1)
        elif action_id == "open_holidays":
            self._switch_page(4)
            self.attendance_page.tabs.setCurrentIndex(2)
        elif action_id == "add_manual_punch":
            self._switch_page(4)
            self.attendance_page.tabs.setCurrentIndex(0)
            self.attendance_page._add_manual_punch()
        elif action_id == "open_reports":
            self._switch_page(5)
            self.reports_page.tabs.setCurrentIndex(0)
        elif action_id == "open_reports_matrix":
            self._switch_page(5)
            self.reports_page.tabs.setCurrentIndex(1)
        elif action_id == "quick_export_excel":
            self._switch_page(5)
            self.reports_page.export_excel()
        elif action_id == "backup_db":
            self._backup_database()
        elif action_id == "restore_db":
            self._restore_database()
        elif action_id == "seed_demo":
            self._seed_demo()
        elif action_id == "refresh_all":
            self.refresh_all()
        elif action_id == "show_guide":
            self._show_connection_guide()
        elif action_id == "show_about":
            self._show_about()

    def refresh_all(self) -> None:
        current = self.workspace_tabs.currentWidget()
        if current is not None and hasattr(current, "refresh"):
            current.refresh()
        stats = self.db.get_dashboard_stats()
        self.lbl_db_status.setText(
            f"  CSDL: SQLite ({self.db.db_path.name})  |  Nhân viên: {stats['total_employees']}  |  "
            f"Máy chấm công: {stats['total_devices']}  |  Tổng lượt chấm: {stats['total_logs']:,}"
        )

    def _update_adms_indicator(self, running: bool, port: int) -> None:
        if running:
            self.lbl_adms_status.setText(f"● ADMS Server: Đang chạy (Port {port})")
            self.lbl_adms_status.setStyleSheet("font-weight: 700; color: #047857; padding: 0 10px;")
        else:
            self.lbl_adms_status.setText("○ ADMS Server: Đang tắt")
            self.lbl_adms_status.setStyleSheet("font-weight: 600; color: #475569; padding: 0 10px;")

    def _on_adms_new_punches(self, count: int, sn: str) -> None:
        self.statusBar().showMessage(f"ADMS Online: Vừa nhận {count} lượt chấm mới từ máy {sn}", 6000)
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

    def _show_connection_guide(self) -> None:
        QMessageBox.information(
            self,
            "Hướng dẫn kết nối máy chấm công Ronald Jack / ZKTeco",
            "1. Kết nối Mạng LAN (Cổng 4370):\n"
            "   - Trên máy chấm công: Menu -> Thiết lập liên kết -> Ethernet (xem địa chỉ IP).\n"
            "   - Vào Tab 'Máy chấm công' -> Khai báo máy chấm công (chế độ LAN, Port 4370) -> Tải dữ liệu chấm công.\n\n"
            "2. Kết nối Tự động qua ADMS Online Server:\n"
            "   - Bấm 'Máy chủ ADMS Online' trên thanh Ribbon (mặc định Port 8081).\n"
            "   - Trên máy chấm công: Menu -> Thiết lập liên kết -> Cài đặt máy chủ đám mây (ADMS) -> nhập IP máy tính & Port 8081.\n\n"
            "3. Tải dữ liệu từ USB:\n"
            "   - Xuất file *_attlog.dat từ menu Quản lý USB trên máy chấm công.\n"
            "   - Bấm 'Tải dữ liệu từ USB' trên thanh Ribbon để nạp vào phần mềm.",
        )

    def _show_about(self) -> None:
        QMessageBox.about(
            self,
            f"Giới thiệu {APP_NAME}",
            f"<h3>{APP_NAME} v{APP_VERSION}</h3>"
            f"<p>{APP_SUBTITLE}</p>"
            "<p>Giao diện Ribbon Office Blue chuẩn nghiệp vụ Ronald Jack Pro, "
            "hỗ trợ kết nối LAN 4370, ADMS Online Server, USB attlog.dat và xuất báo biểu Excel 4 sheet.</p>"
            "<p>Không cần cài SQL Server hay đăng ký DLL 32-bit.</p>",
        )

    def closeEvent(self, event) -> None:  # noqa: N802
        self._clock_timer.stop()
        self.adms_server.stop()
        super().closeEvent(event)
