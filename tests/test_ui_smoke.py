"""Kiểm thử giao diện PySide6 phong cách Ronald Jack Pro ở chế độ headless."""

from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from app.database.db import Database
from app.database.seed import seed_demo_data
from app.ui.main_window import MainWindow
from app.ui.styles import APP_STYLESHEET


def test_mainwindow_ribbon_and_mdi_pages(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(APP_STYLESHEET)

    db = Database(tmp_path / "ui_test.db")
    seed_demo_data(db)

    win = MainWindow(db=db, auto_start_adms=False)
    win.show()
    app.processEvents()

    # Kiểm tra Ribbon có đủ 6 tab chuẩn Ronald Jack Pro
    assert win.ribbon.tabs.count() == 6

    # Duyệt qua tất cả 6 trang (mở thành các tab MDI song song)
    for idx in range(len(win.pages)):
        win._switch_page(idx)
        app.processEvents()

    assert win.workspace_tabs.count() == 6
    assert win.employees_page.emp_table.rowCount() == 10
    assert win.employees_page.ed_enroll.isReadOnly() is True
    assert win.employees_page.device_combo.count() == 3
    assert win.reports_page.emp_checklist.count() == 10
    assert win.reports_page.sum_table.rowCount() == 10
    assert win.reports_page.mat_table.rowCount() == 10
    assert win.reports_page.det_table.rowCount() > 0

    # Đóng 1 tab chức năng (không cho đóng tab Trang chủ)
    win._close_workspace_tab(0)
    assert win.workspace_tabs.count() == 6
    win._close_workspace_tab(1)
    assert win.workspace_tabs.count() == 5

    win.close()
