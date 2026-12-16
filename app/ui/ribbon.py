"""Thanh Ribbon 6 tab phong cách Office/DevExpress Blue chuẩn Ronald Jack Pro."""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from app.config import APP_NAME, APP_VERSION
from app.ui.icons import make_icon


class RibbonGroup(QFrame):
    """Một nhóm nút lệnh trong thanh Ribbon có tiêu đề nhóm ở đáy."""

    def __init__(self, title: str, parent=None) -> None:
        super().__init__(parent)
        self.setProperty("class", "RibbonGroup")
        root = QVBoxLayout(self)
        root.setContentsMargins(4, 2, 6, 2)
        root.setSpacing(2)

        self.btn_row = QHBoxLayout()
        self.btn_row.setContentsMargins(0, 0, 0, 0)
        self.btn_row.setSpacing(3)
        root.addLayout(self.btn_row, 1)

        lbl = QLabel(title)
        lbl.setProperty("class", "RibbonGroupTitle")
        lbl.setAlignment(Qt.AlignCenter)
        root.addWidget(lbl)

    def add_button(self, text: str, icon_name: str, callback: Callable[[], None], tooltip: str = "") -> QToolButton:
        btn = QToolButton()
        btn.setProperty("class", "RibbonButton")
        btn.setText(text)
        btn.setIcon(make_icon(icon_name, 28))
        btn.setIconSize(QSize(28, 28))
        btn.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setMinimumSize(82, 68)
        btn.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        if tooltip:
            btn.setToolTip(tooltip)
        btn.clicked.connect(callback)
        self.btn_row.addWidget(btn)
        return btn


class RonaldJackRibbon(QWidget):
    """Thanh Ribbon 6 tab theo đúng bố cục phần mềm chấm công Ronald Jack Pro."""

    action_triggered = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("RibbonContainer")
        self.setFixedHeight(166)
        self._build_ui()

    def _emit(self, action_id: str) -> Callable[[], None]:
        return lambda: self.action_triggered.emit(action_id)

    def _make_tab(self, groups: list[tuple[str, list[tuple[str, str, str, str]]]]) -> QWidget:
        tab = QWidget()
        row = QHBoxLayout(tab)
        row.setContentsMargins(4, 2, 4, 2)
        row.setSpacing(2)
        for group_title, buttons in groups:
            grp = RibbonGroup(group_title)
            for label, icon_name, action_id, tip in buttons:
                grp.add_button(label, icon_name, self._emit(action_id), tip)
            row.addWidget(grp)
        row.addStretch(1)
        return tab

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Thanh tiêu đề thương hiệu trên cùng + Lối tắt nhanh (Quick Access)
        header = QFrame()
        header.setObjectName("RibbonHeader")
        h_row = QHBoxLayout(header)
        h_row.setContentsMargins(10, 3, 10, 3)
        h_row.setSpacing(8)

        lbl_brand = QLabel(f"{APP_NAME} v{APP_VERSION}")
        lbl_brand.setObjectName("RibbonBrand")
        lbl_sub = QLabel("— Phần Mềm Chấm Công Chuyên Nghiệp (Tương thích Ronald Jack / ZKTeco)")
        lbl_sub.setObjectName("RibbonBrandSub")
        h_row.addWidget(lbl_brand)
        h_row.addWidget(lbl_sub)
        h_row.addStretch()

        quick_items = [
            ("Trang chủ", "home", "open_home"),
            ("Tải dữ liệu chấm công", "download_att", "quick_download_att"),
            ("Xem công && Xuất Excel", "excel", "open_reports"),
        ]
        for q_text, q_icon, q_action in quick_items:
            qb = QToolButton()
            qb.setText(q_text)
            qb.setIcon(make_icon(q_icon, 18))
            qb.setIconSize(QSize(16, 16))
            qb.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
            qb.setCursor(Qt.PointingHandCursor)
            qb.setStyleSheet(
                "QToolButton { color: #FFFFFF; background: rgba(255,255,255,0.12); border: 1px solid rgba(255,255,255,0.22); "
                "border-radius: 3px; padding: 2px 8px; font-size: 11.5px; font-weight: 600; }"
                "QToolButton:hover { background: rgba(255,255,255,0.26); }"
            )
            qb.clicked.connect(self._emit(q_action))
            h_row.addWidget(qb)

        layout.addWidget(header)

        # 6 Tab Ribbon chuẩn Ronald Jack Pro
        self.tabs = QTabWidget()
        self.tabs.setObjectName("RibbonTabs")

        # TAB 1: MÁY CHẤM CÔNG
        self.tabs.addTab(
            self._make_tab(
                [
                    (
                        "Kết nối & Thiết bị (LAN 4370)",
                        [
                            ("Khai báo\nmáy chấm công", "device", "open_devices", "Quản lý danh sách và IP máy chấm công"),
                            ("Tải dữ liệu\nchấm công", "download_att", "quick_download_att", "Tải giờ vào/ra từ máy chấm công về máy tính"),
                            ("Tải nhân viên\nvề máy tính", "download_users", "quick_download_users", "Đồng bộ danh sách nhân viên từ máy chấm công"),
                            ("Tải nhân viên\nlên máy", "upload_users", "quick_upload_users", "Đẩy danh sách nhân viên từ phần mềm lên máy"),
                        ],
                    ),
                    (
                        "Online Server (ADMS) & USB",
                        [
                            ("Máy chủ\nADMS Online", "adms", "toggle_adms", "Bật/Tắt máy chủ ADMS nhận dữ liệu tự động /iclock/cdata"),
                            ("Tải dữ liệu\ntừ USB", "usb", "quick_usb", "Nhập file attlog.dat xuất từ USB máy chấm công"),
                            ("Đồng bộ giờ\nmáy chấm công", "clock", "quick_sync_time", "Đồng bộ giờ máy tính xuống máy chấm công"),
                        ],
                    ),
                ]
            ),
            "Máy chấm công",
        )

        # TAB 2: NHÂN VIÊN
        self.tabs.addTab(
            self._make_tab(
                [
                    (
                        "Tổ chức Công ty",
                        [
                            ("Thông tin\ncông ty", "company", "open_company", "Khai báo tên công ty, địa chỉ in trên báo cáo"),
                            ("Khai báo\nphòng ban", "department", "open_employees", "Quản lý sơ đồ cây phòng ban"),
                        ],
                    ),
                    (
                        "Hồ sơ Nhân viên",
                        [
                            ("Quản lý\nnhân viên", "employees", "open_employees", "Danh sách nhân viên và mã chấm công (ID máy)"),
                            ("Thêm nhân\nviên mới", "employee_add", "add_employee", "Khai báo hồ sơ nhân viên mới"),
                        ],
                    ),
                ]
            ),
            "Nhân viên",
        )

        # TAB 3: CÀI ĐẶT CHẤM CÔNG
        self.tabs.addTab(
            self._make_tab(
                [
                    (
                        "Ca làm việc & Lịch trình",
                        [
                            ("Khai báo\nca làm việc", "clock", "open_shifts", "Thiết lập ca hành chính, ca gãy 4 lần, ca qua đêm"),
                            ("Khai báo\nlịch trình", "schedule", "open_schedules", "Thiết lập lịch làm việc theo thứ trong tuần"),
                            ("Sắp xếp lịch\ncho nhân viên", "assign_schedule", "open_assign_schedule", "Gán lịch trình làm việc cho từng nhân viên"),
                        ],
                    ),
                    (
                        "Ngày lễ, Nghỉ phép & Bổ sung",
                        [
                            ("Khai báo\ncác ngày lễ", "holiday", "open_holidays", "Danh mục ngày lễ hưởng nguyên công trong năm"),
                            ("Khai báo\nnghỉ phép", "leave", "open_leaves", "Khai báo phép năm (P), công tác (CT), nghỉ ốm..."),
                            ("Chấm công\nbổ sung", "manual_punch", "add_manual_punch", "Bổ sung giờ vào/ra cho nhân viên quên chấm công"),
                        ],
                    ),
                ]
            ),
            "Cài đặt chấm công",
        )

        # TAB 4: BÁO BIỂU
        self.tabs.addTab(
            self._make_tab(
                [
                    (
                        "Tính công & Xem bảng công",
                        [
                            ("Xem công và\nxuất báo biểu", "report", "open_reports", "Tính công theo phòng ban/nhân viên và xem chi tiết"),
                            ("Bảng công\nma trận (1-31)", "matrix", "open_reports_matrix", "Xem bảng chấm công ký hiệu X, X/2, P, L, V theo ngày"),
                            ("Chi tiết\ngiờ chấm gốc", "raw_logs", "open_raw_logs", "Tra cứu dữ liệu giờ vào/ra gốc từ máy chấm công"),
                        ],
                    ),
                    (
                        "Xuất báo cáo",
                        [
                            ("Xuất ra\nExcel (.xlsx)", "excel", "quick_export_excel", "Xuất file Excel 4 sheet chuẩn mẫu Ronald Jack Pro"),
                        ],
                    ),
                ]
            ),
            "Báo biểu",
        )

        # TAB 5: HỆ THỐNG
        self.tabs.addTab(
            self._make_tab(
                [
                    (
                        "Cơ sở dữ liệu SQLite",
                        [
                            ("Sao lưu\ndữ liệu (.db)", "backup", "backup_db", "Sao lưu an toàn cơ sở dữ liệu chấm công"),
                            ("Khôi phục\ndữ liệu", "restore", "restore_db", "Khôi phục dữ liệu từ file sao lưu .db"),
                            ("Nạp dữ liệu\nmẫu (Demo)", "seed", "seed_demo", "Khởi tạo dữ liệu mẫu để kiểm thử"),
                            ("Làm mới\ntoàn bộ", "refresh", "refresh_all", "Cập nhật lại dữ liệu trên màn hình"),
                        ],
                    ),
                ]
            ),
            "Hệ thống",
        )

        # TAB 6: TRỢ GIÚP
        self.tabs.addTab(
            self._make_tab(
                [
                    (
                        "Hỗ trợ & Tài liệu",
                        [
                            ("Hướng dẫn\nkết nối máy", "help", "show_guide", "Hướng dẫn cấu hình LAN 4370, ADMS và USB"),
                            ("Thông tin\nphần mềm", "home", "show_about", "Thông tin phiên bản RJTime Pro"),
                        ],
                    ),
                ]
            ),
            "Trợ giúp",
        )

        layout.addWidget(self.tabs, 1)
