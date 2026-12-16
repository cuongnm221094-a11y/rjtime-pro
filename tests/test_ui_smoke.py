"""Kiểm thử giao diện PySide6 ở chế độ headless (QT_QPA_PLATFORM=offscreen)."""

from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from app.database.db import Database
from app.database.seed import seed_demo_data
from app.ui.main_window import MainWindow
from app.ui.styles import APP_STYLESHEET


def test_mainwindow_all_pages_render(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(APP_STYLESHEET)

    db = Database(tmp_path / "ui_test.db")
    seed_demo_data(db)

    win = MainWindow(db=db, auto_start_adms=False)
    win.show()
    app.processEvents()

    # Duyệt qua tất cả 6 trang đảm bảo không lỗi runtime
    for idx in range(len(win.pages)):
        win._switch_page(idx)
        app.processEvents()

    # Kiểm tra dữ liệu đã hiển thị trên bảng Báo cáo & Nhân sự
    assert win.employees_page.emp_table.rowCount() == 10
    assert win.reports_page.sum_table.rowCount() == 10
    assert win.reports_page.mat_table.rowCount() == 10
    assert win.reports_page.det_table.rowCount() > 0

    win.close()
