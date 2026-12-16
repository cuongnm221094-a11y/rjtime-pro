"""Trình đọc và nhập dữ liệu chấm công từ USB (attlog.dat / *_attlog.dat / CSV / TXT)."""

from __future__ import annotations

import csv
import io
from datetime import datetime
from pathlib import Path
from typing import Any

from app.database.db import Database

DATE_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y/%m/%d %H:%M:%S",
    "%d/%m/%Y %H:%M:%S",
    "%d-%m-%Y %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%d/%m/%Y %H:%M",
)


def _normalize_timestamp(raw: str) -> str | None:
    text = raw.strip()
    for fmt in DATE_FORMATS:
        try:
            dt = datetime.strptime(text, fmt)
            return dt.strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
    return None


def _safe_int(val: Any, default: int = 0) -> int:
    try:
        return int(str(val).strip())
    except (ValueError, TypeError):
        return default


def parse_attlog_content(content: str, filename: str = "usb") -> tuple[list[dict[str, Any]], int]:
    """Phân tích nội dung file attlog.dat hoặc CSV/TXT. Trả về (danh_sach_log, so_dong_bo_qua)."""
    logs: list[dict[str, Any]] = []
    skipped = 0

    lines = [ln for ln in content.splitlines() if ln.strip()]
    if not lines:
        return logs, 0

    # Phát hiện dấu phân cách phổ biến
    first_line = lines[0]
    if "\t" in first_line:
        delimiter = "\t"
    elif ";" in first_line:
        delimiter = ";"
    elif "," in first_line:
        delimiter = ","
    else:
        delimiter = None

    for line in lines:
        if delimiter:
            parts = [p.strip() for p in next(csv.reader(io.StringIO(line), delimiter=delimiter))]
        else:
            raw_parts = line.split()
            if len(raw_parts) >= 3:
                parts = [raw_parts[0], f"{raw_parts[1]} {raw_parts[2]}", *raw_parts[3:]]
            else:
                parts = raw_parts

        if len(parts) < 2:
            skipped += 1
            continue

        # Bỏ qua dòng tiêu đề CSV nếu có
        if parts[0].lower() in ("enroll_id", "pin", "user_id", "userid", "ma_nv", "mã chấm công"):
            continue

        enroll_id = parts[0].strip()
        ts = _normalize_timestamp(parts[1])
        # Trường hợp ngày và giờ nằm ở 2 cột riêng (VD: PIN, 2026-12-16, 08:00:00)
        offset = 0
        if ts is None and len(parts) >= 3:
            ts = _normalize_timestamp(f"{parts[1]} {parts[2]}")
            offset = 1

        if not enroll_id or ts is None:
            skipped += 1
            continue

        # Chuẩn ZKTeco/Ronald Jack attlog.dat:
        # PIN \t YYYY-MM-DD HH:MM:SS \t DeviceID \t PunchState \t VerifyMode \t WorkCode
        if len(parts) >= 5 + offset:
            punch_state = _safe_int(parts[3 + offset], 0)
            verify_mode = _safe_int(parts[4 + offset], 1)
            work_code = parts[5 + offset] if len(parts) > 5 + offset else "0"
        elif len(parts) >= 4 + offset:
            punch_state = _safe_int(parts[2 + offset], 0)
            verify_mode = _safe_int(parts[3 + offset], 1)
            work_code = "0"
        else:
            punch_state = 0
            verify_mode = 1
            work_code = "0"

        logs.append(
            {
                "enroll_id": enroll_id,
                "punch_time": ts,
                "device_id": None,
                "device_sn": "USB",
                "verify_mode": verify_mode,
                "punch_state": punch_state,
                "work_code": work_code,
                "source": "USB",
                "note": f"Nhập từ USB ({filename})",
            }
        )

    return logs, skipped


def import_usb_attendance_file(
    db: Database,
    file_path: str | Path,
    auto_create_employees: bool = True,
) -> dict[str, int]:
    """Đọc file attlog.dat / CSV từ USB và lưu vào CSDL SQLite."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Không tìm thấy file: {path}")

    raw_bytes = path.read_bytes()
    content = None
    for enc in ("utf-8-sig", "utf-16", "latin-1"):
        try:
            content = raw_bytes.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if content is None:
        content = raw_bytes.decode("utf-8", errors="replace")

    logs, skipped = parse_attlog_content(content, filename=path.name)

    created_emps = 0
    if auto_create_employees and logs:
        depts = db.list_departments()
        scheds = db.list_schedules()
        default_dept = depts[0]["id"] if depts else None
        default_sched = scheds[0]["id"] if scheds else None
        seen_ids = set()
        for item in logs:
            eid = item["enroll_id"]
            if eid in seen_ids:
                continue
            seen_ids.add(eid)
            if not db.get_employee_by_enroll_id(eid):
                _, is_new = db.upsert_employee_from_device(
                    eid, f"Nhân viên {eid}", "", default_dept, default_sched
                )
                if is_new:
                    created_emps += 1

    inserted, duplicates = db.insert_attendance_logs(logs)
    return {
        "parsed": len(logs),
        "inserted": inserted,
        "duplicates": duplicates,
        "skipped": skipped,
        "created_employees": created_emps,
    }


def generate_sample_attlog_file(dest_path: str | Path, enroll_ids: list[str] | None = None) -> Path:
    """Tạo file 1_attlog.dat chuẩn định dạng USB Ronald Jack / ZKTeco để người dùng test."""
    target = Path(dest_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    ids = enroll_ids or ["1001", "1002", "1003"]
    today = datetime.now().strftime("%Y-%m-%d")
    lines = []
    for eid in ids:
        # Đúng chuẩn Ronald Jack USB attlog.dat (có khoảng trắng canh phải mã chấm công)
        lines.append(f"  {eid}\t{today} 07:54:12\t1\t0\t1\t0")
        lines.append(f"  {eid}\t{today} 17:12:45\t1\t1\t1\t0")
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target
