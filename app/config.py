"""Cấu hình chung cho phần mềm chấm công RJTime Pro."""

from __future__ import annotations

import os
import sys
import unicodedata
from pathlib import Path

APP_NAME = "RJTime Pro"
APP_SUBTITLE = "Phần Mềm Quản Lý Chấm Công (Chuẩn Ronald Jack Pro)"
APP_VERSION = "2.1.0"


def vietnamese_to_ascii(text: str, max_len: int = 24) -> str:
    """Chuyển tên tiếng Việt có dấu sang không dấu ASCII (chuẩn hiển thị trên màn hình máy Ronald Jack)."""
    if not text:
        return ""
    replaced = text.replace("đ", "d").replace("Đ", "D")
    normalized = unicodedata.normalize("NFKD", replaced)
    ascii_str = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    cleaned = " ".join(ascii_str.encode("ascii", "ignore").decode("ascii").split())
    return cleaned[:max_len]

# Xác định thư mục gốc ứng dụng (hỗ trợ cả chạy script và đóng gói PyInstaller .exe)
if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = Path(os.environ.get("RJTIME_DATA_DIR", str(BASE_DIR / "data")))
DEFAULT_DB_PATH = DATA_DIR / "rjtime_pro.db"
EXPORT_DIR = DATA_DIR / "exports"
BACKUP_DIR = DATA_DIR / "backups"

DEFAULT_ZK_PORT = 4370
DEFAULT_ADMS_PORT = 8081
DUPLICATE_PUNCH_MINUTES = 3  # Bỏ qua lần chấm trùng trong vòng 3 phút

LEAVE_TYPES = {
    "P": ("Nghỉ phép năm", 1.0),
    "P/2": ("Nghỉ phép nửa ngày", 0.5),
    "CT": ("Đi công tác", 1.0),
    "KL": ("Nghỉ không lương", 0.0),
    "OM": ("Nghỉ ốm", 0.0),
    "TS": ("Nghỉ thai sản", 0.0),
}

VERIFY_MODES = {
    0: "Mật khẩu",
    1: "Vân tay",
    2: "Thẻ từ",
    3: "Mật khẩu",
    4: "Thẻ từ",
    15: "Khuôn mặt",
    25: "Lòng bàn tay",
}

PUNCH_STATES = {
    0: "Vào (Check-In)",
    1: "Ra (Check-Out)",
    2: "Nghỉ ra (Break-Out)",
    3: "Nghỉ vào (Break-In)",
    4: "Vào TC (OT-In)",
    5: "Ra TC (OT-Out)",
}

WEEKDAY_NAMES_VI = {
    0: "Thứ 2",
    1: "Thứ 3",
    2: "Thứ 4",
    3: "Thứ 5",
    4: "Thứ 6",
    5: "Thứ 7",
    6: "Chủ nhật",
}


def ensure_directories() -> None:
    """Đảm bảo các thư mục dữ liệu tồn tại."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
