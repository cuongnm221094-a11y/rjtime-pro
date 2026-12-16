"""Điểm khởi chạy chính của phần mềm chấm công Desktop RJTime Pro."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from app.config import APP_NAME, APP_VERSION
from app.database.db import Database
from app.database.seed import seed_demo_data
from app.ui.main_window import MainWindow
from app.ui.styles import APP_STYLESHEET


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setStyleSheet(APP_STYLESHEET)

    db = Database()
    # Tự động nạp dữ liệu mẫu ở lần chạy đầu tiên để người dùng trải nghiệm ngay
    seed_demo_data(db)

    window = MainWindow(db=db, auto_start_adms=False)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
