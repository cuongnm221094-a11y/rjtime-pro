"""Quản lý cơ sở dữ liệu SQLite cho RJTime Pro (an toàn đa luồng cho ADMS + UI)."""

from __future__ import annotations

import shutil
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

from app.config import DEFAULT_DB_PATH, ensure_directories, vietnamese_to_ascii

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS company_info (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    name TEXT NOT NULL DEFAULT 'CÔNG TY TNHH CÔNG NGHỆ VIỆT NAM',
    address TEXT DEFAULT '123 Nguyễn Huệ, Quận 1, TP. Hồ Chí Minh',
    phone TEXT DEFAULT '028 3822 1234',
    tax_code TEXT DEFAULT '0312345678',
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS departments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    parent_id INTEGER REFERENCES departments(id) ON DELETE SET NULL,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS shifts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    start_time TEXT NOT NULL,            -- HH:MM
    end_time TEXT NOT NULL,              -- HH:MM
    break_start TEXT DEFAULT '',         -- HH:MM (rỗng nếu không nghỉ giữa ca)
    break_end TEXT DEFAULT '',           -- HH:MM
    is_overnight INTEGER NOT NULL DEFAULT 0,
    require_break_punches INTEGER NOT NULL DEFAULT 0,  -- 1 cho ca gãy chấm 4 lần
    check_in_start TEXT NOT NULL DEFAULT '06:00',
    check_in_end TEXT NOT NULL DEFAULT '11:00',
    check_out_start TEXT NOT NULL DEFAULT '13:00',
    check_out_end TEXT NOT NULL DEFAULT '23:59',
    late_grace_min INTEGER NOT NULL DEFAULT 5,
    early_grace_min INTEGER NOT NULL DEFAULT 5,
    ot_after_min INTEGER NOT NULL DEFAULT 30,
    standard_work_units REAL NOT NULL DEFAULT 1.0,
    standard_hours REAL NOT NULL DEFAULT 8.0
);

CREATE TABLE IF NOT EXISTS schedules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    description TEXT DEFAULT '',
    auto_detect_shift INTEGER NOT NULL DEFAULT 0,
    mon_shift_id INTEGER REFERENCES shifts(id) ON DELETE SET NULL,
    tue_shift_id INTEGER REFERENCES shifts(id) ON DELETE SET NULL,
    wed_shift_id INTEGER REFERENCES shifts(id) ON DELETE SET NULL,
    thu_shift_id INTEGER REFERENCES shifts(id) ON DELETE SET NULL,
    fri_shift_id INTEGER REFERENCES shifts(id) ON DELETE SET NULL,
    sat_shift_id INTEGER REFERENCES shifts(id) ON DELETE SET NULL,
    sun_shift_id INTEGER REFERENCES shifts(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS employees (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    enroll_id TEXT NOT NULL UNIQUE,      -- Mã chấm công trên máy (ID cố định, không đổi)
    emp_code TEXT NOT NULL UNIQUE,       -- Mã nhân viên nội bộ (NV001)
    full_name TEXT NOT NULL,             -- Họ và tên đầy đủ (có dấu)
    attendance_name TEXT DEFAULT '',     -- Tên hiển thị trên máy chấm công (không dấu <= 24 ký tự)
    department_id INTEGER REFERENCES departments(id) ON DELETE SET NULL,
    position TEXT DEFAULT 'Nhân viên',
    card_no TEXT DEFAULT '',
    schedule_id INTEGER REFERENCES schedules(id) ON DELETE SET NULL,
    hire_date TEXT DEFAULT '',
    active INTEGER NOT NULL DEFAULT 1,
    device_uid INTEGER DEFAULT NULL,     -- UID nội bộ trên máy chấm công để bảo toàn vân tay
    needs_device_sync INTEGER NOT NULL DEFAULT 0, -- 1 nếu vừa sửa tên/thẻ cần đẩy lên máy
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS devices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    ip_address TEXT NOT NULL DEFAULT '192.168.1.201',
    port INTEGER NOT NULL DEFAULT 4370,
    comm_key INTEGER NOT NULL DEFAULT 0,
    serial_number TEXT DEFAULT '',
    connection_mode TEXT NOT NULL DEFAULT 'LAN',  -- LAN | ADMS | SIMULATOR
    location TEXT DEFAULT '',
    firmware_version TEXT DEFAULT '',
    user_count INTEGER NOT NULL DEFAULT 0,
    log_count INTEGER NOT NULL DEFAULT 0,
    last_sync TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'Chưa kết nối'
);

CREATE TABLE IF NOT EXISTS attendance_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    enroll_id TEXT NOT NULL,
    punch_time TEXT NOT NULL,            -- YYYY-MM-DD HH:MM:SS
    device_id INTEGER REFERENCES devices(id) ON DELETE SET NULL,
    device_sn TEXT DEFAULT '',
    verify_mode INTEGER NOT NULL DEFAULT 1,
    punch_state INTEGER NOT NULL DEFAULT 0,
    work_code TEXT DEFAULT '0',
    source TEXT NOT NULL DEFAULT 'LAN',  -- LAN | ADMS | USB | MANUAL | SIMULATOR
    note TEXT DEFAULT '',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(enroll_id, punch_time)
);

CREATE INDEX IF NOT EXISTS idx_att_logs_enroll_time
    ON attendance_logs(enroll_id, punch_time);
CREATE INDEX IF NOT EXISTS idx_att_logs_time
    ON attendance_logs(punch_time);

CREATE TABLE IF NOT EXISTS holidays (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    holiday_date TEXT NOT NULL UNIQUE,   -- YYYY-MM-DD
    name TEXT NOT NULL,
    paid INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS leave_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_id INTEGER NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
    start_date TEXT NOT NULL,            -- YYYY-MM-DD
    end_date TEXT NOT NULL,              -- YYYY-MM-DD
    leave_type TEXT NOT NULL DEFAULT 'P',
    work_units REAL NOT NULL DEFAULT 1.0,
    reason TEXT DEFAULT '',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS attendance_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_id INTEGER NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
    work_date TEXT NOT NULL,             -- YYYY-MM-DD
    shift_id INTEGER REFERENCES shifts(id) ON DELETE SET NULL,
    shift_code TEXT DEFAULT '',
    in_time_1 TEXT DEFAULT '',
    out_time_1 TEXT DEFAULT '',
    in_time_2 TEXT DEFAULT '',
    out_time_2 TEXT DEFAULT '',
    late_minutes INTEGER NOT NULL DEFAULT 0,
    early_minutes INTEGER NOT NULL DEFAULT 0,
    worked_hours REAL NOT NULL DEFAULT 0.0,
    work_units REAL NOT NULL DEFAULT 0.0,
    ot_weekday_hours REAL NOT NULL DEFAULT 0.0,
    ot_weekend_hours REAL NOT NULL DEFAULT 0.0,
    ot_holiday_hours REAL NOT NULL DEFAULT 0.0,
    symbol TEXT DEFAULT '',
    note TEXT DEFAULT '',
    calculated_at TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(employee_id, work_date)
);

CREATE INDEX IF NOT EXISTS idx_att_results_date
    ON attendance_results(work_date);
"""


class Database:
    """Lớp quản lý kết nối và thao tác dữ liệu SQLite."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        ensure_directories()
        self.db_path = Path(db_path) if db_path else DEFAULT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        return conn

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            conn = self._connect()
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

    def _init_db(self) -> None:
        with self.connection() as conn:
            conn.executescript(SCHEMA_SQL)
            conn.execute("INSERT OR IGNORE INTO company_info (id) VALUES (1)")
            # Tự động nâng cấp cột mới cho CSDL từ phiên bản cũ (v1.x / v2.0)
            existing_cols = {
                row["name"] for row in conn.execute("PRAGMA table_info(employees)").fetchall()
            }
            if "attendance_name" not in existing_cols:
                conn.execute("ALTER TABLE employees ADD COLUMN attendance_name TEXT DEFAULT ''")
            if "device_uid" not in existing_cols:
                conn.execute("ALTER TABLE employees ADD COLUMN device_uid INTEGER DEFAULT NULL")
            if "needs_device_sync" not in existing_cols:
                conn.execute("ALTER TABLE employees ADD COLUMN needs_device_sync INTEGER NOT NULL DEFAULT 0")
            # Điền sẵn attendance_name không dấu cho nhân viên cũ nếu đang rỗng
            rows = conn.execute(
                "SELECT id, full_name FROM employees WHERE COALESCE(attendance_name, '') = ''"
            ).fetchall()
            for r in rows:
                conn.execute(
                    "UPDATE employees SET attendance_name = ? WHERE id = ?",
                    (vietnamese_to_ascii(r["full_name"]), r["id"]),
                )

    # ------------------------------------------------------------------
    # Backup / Restore
    # ------------------------------------------------------------------
    def backup_to(self, dest_path: str | Path) -> Path:
        dest = Path(dest_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as src_conn:
            dst_conn = sqlite3.connect(str(dest))
            try:
                src_conn.backup(dst_conn)
            finally:
                dst_conn.close()
        return dest

    def restore_from(self, src_path: str | Path) -> None:
        src = Path(src_path)
        if not src.exists():
            raise FileNotFoundError(f"Không tìm thấy file sao lưu: {src}")
        with self._lock:
            shutil.copy2(src, self.db_path)
        self._init_db()

    # ------------------------------------------------------------------
    # Company Info
    # ------------------------------------------------------------------
    def get_company_info(self) -> dict[str, Any]:
        with self.connection() as conn:
            row = conn.execute("SELECT * FROM company_info WHERE id = 1").fetchone()
            return dict(row) if row else {}

    def update_company_info(self, name: str, address: str, phone: str, tax_code: str) -> None:
        with self.connection() as conn:
            conn.execute(
                """
                UPDATE company_info
                SET name = ?, address = ?, phone = ?, tax_code = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = 1
                """,
                (name.strip(), address.strip(), phone.strip(), tax_code.strip()),
            )

    # ------------------------------------------------------------------
    # Departments
    # ------------------------------------------------------------------
    def list_departments(self) -> list[dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute(
                """
                SELECT d.*, p.name AS parent_name,
                       (SELECT COUNT(*) FROM employees e WHERE e.department_id = d.id AND e.active = 1) AS employee_count
                FROM departments d
                LEFT JOIN departments p ON d.parent_id = p.id
                ORDER BY COALESCE(d.parent_id, 0), d.code
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def save_department(
        self,
        code: str,
        name: str,
        parent_id: int | None = None,
        dept_id: int | None = None,
    ) -> int:
        with self.connection() as conn:
            if dept_id:
                conn.execute(
                    "UPDATE departments SET code = ?, name = ?, parent_id = ? WHERE id = ?",
                    (code.strip(), name.strip(), parent_id, dept_id),
                )
                return dept_id
            cur = conn.execute(
                "INSERT INTO departments (code, name, parent_id) VALUES (?, ?, ?)",
                (code.strip(), name.strip(), parent_id),
            )
            return int(cur.lastrowid)

    def delete_department(self, dept_id: int) -> None:
        with self.connection() as conn:
            conn.execute("DELETE FROM departments WHERE id = ?", (dept_id,))

    # ------------------------------------------------------------------
    # Shifts
    # ------------------------------------------------------------------
    def list_shifts(self) -> list[dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute("SELECT * FROM shifts ORDER BY code").fetchall()
            return [dict(r) for r in rows]

    def get_shift(self, shift_id: int) -> dict[str, Any] | None:
        with self.connection() as conn:
            row = conn.execute("SELECT * FROM shifts WHERE id = ?", (shift_id,)).fetchone()
            return dict(row) if row else None

    def save_shift(self, data: dict[str, Any], shift_id: int | None = None) -> int:
        fields = [
            "code", "name", "start_time", "end_time", "break_start", "break_end",
            "is_overnight", "require_break_punches", "check_in_start", "check_in_end",
            "check_out_start", "check_out_end", "late_grace_min", "early_grace_min",
            "ot_after_min", "standard_work_units", "standard_hours",
        ]
        values = [data.get(f) for f in fields]
        with self.connection() as conn:
            if shift_id:
                set_clause = ", ".join(f"{f} = ?" for f in fields)
                conn.execute(f"UPDATE shifts SET {set_clause} WHERE id = ?", (*values, shift_id))
                return shift_id
            placeholders = ", ".join("?" for _ in fields)
            cols = ", ".join(fields)
            cur = conn.execute(f"INSERT INTO shifts ({cols}) VALUES ({placeholders})", values)
            return int(cur.lastrowid)

    def delete_shift(self, shift_id: int) -> None:
        with self.connection() as conn:
            conn.execute("DELETE FROM shifts WHERE id = ?", (shift_id,))

    # ------------------------------------------------------------------
    # Schedules
    # ------------------------------------------------------------------
    def list_schedules(self) -> list[dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute("SELECT * FROM schedules ORDER BY id").fetchall()
            return [dict(r) for r in rows]

    def get_schedule(self, schedule_id: int) -> dict[str, Any] | None:
        with self.connection() as conn:
            row = conn.execute("SELECT * FROM schedules WHERE id = ?", (schedule_id,)).fetchone()
            return dict(row) if row else None

    def save_schedule(self, data: dict[str, Any], schedule_id: int | None = None) -> int:
        fields = [
            "name", "description", "auto_detect_shift",
            "mon_shift_id", "tue_shift_id", "wed_shift_id",
            "thu_shift_id", "fri_shift_id", "sat_shift_id", "sun_shift_id",
        ]
        values = [data.get(f) for f in fields]
        with self.connection() as conn:
            if schedule_id:
                set_clause = ", ".join(f"{f} = ?" for f in fields)
                conn.execute(f"UPDATE schedules SET {set_clause} WHERE id = ?", (*values, schedule_id))
                return schedule_id
            placeholders = ", ".join("?" for _ in fields)
            cols = ", ".join(fields)
            cur = conn.execute(f"INSERT INTO schedules ({cols}) VALUES ({placeholders})", values)
            return int(cur.lastrowid)

    def delete_schedule(self, schedule_id: int) -> None:
        with self.connection() as conn:
            conn.execute("DELETE FROM schedules WHERE id = ?", (schedule_id,))

    def assign_schedule_to_employees(self, employee_ids: list[int], schedule_id: int | None) -> int:
        if not employee_ids:
            return 0
        with self.connection() as conn:
            placeholders = ", ".join("?" for _ in employee_ids)
            cur = conn.execute(
                f"UPDATE employees SET schedule_id = ? WHERE id IN ({placeholders})",
                (schedule_id, *employee_ids),
            )
            return cur.rowcount

    # ------------------------------------------------------------------
    # Employees
    # ------------------------------------------------------------------
    def list_employees(
        self,
        department_id: int | None = None,
        search: str = "",
        active_only: bool = False,
    ) -> list[dict[str, Any]]:
        clauses = ["1 = 1"]
        params: list[Any] = []
        if department_id is not None:
            clauses.append("e.department_id = ?")
            params.append(department_id)
        if active_only:
            clauses.append("e.active = 1")
        if search.strip():
            kw = f"%{search.strip()}%"
            clauses.append(
                "(e.enroll_id LIKE ? OR e.emp_code LIKE ? OR e.full_name LIKE ? OR e.attendance_name LIKE ? OR e.card_no LIKE ?)"
            )
            params.extend([kw, kw, kw, kw, kw])

        sql = f"""
            SELECT e.*,
                   COALESCE(d.name, 'Chưa phân phòng') AS department_name,
                   COALESCE(s.name, 'Chưa gán lịch') AS schedule_name
            FROM employees e
            LEFT JOIN departments d ON e.department_id = d.id
            LEFT JOIN schedules s ON e.schedule_id = s.id
            WHERE {' AND '.join(clauses)}
            ORDER BY CAST(e.enroll_id AS INTEGER), e.enroll_id
        """
        with self.connection() as conn:
            return [dict(r) for r in conn.execute(sql, params).fetchall()]

    def get_employee(self, employee_id: int) -> dict[str, Any] | None:
        with self.connection() as conn:
            row = conn.execute("SELECT * FROM employees WHERE id = ?", (employee_id,)).fetchone()
            return dict(row) if row else None

    def get_employee_by_enroll_id(self, enroll_id: str) -> dict[str, Any] | None:
        with self.connection() as conn:
            row = conn.execute(
                "SELECT * FROM employees WHERE enroll_id = ?", (str(enroll_id).strip(),)
            ).fetchone()
            return dict(row) if row else None

    def save_employee(self, data: dict[str, Any], employee_id: int | None = None) -> int:
        full_name = str(data.get("full_name") or "").strip()
        raw_att_name = str(data.get("attendance_name") or "").strip()
        att_name = vietnamese_to_ascii(raw_att_name or full_name)

        with self.connection() as conn:
            if employee_id:
                existing = conn.execute("SELECT * FROM employees WHERE id = ?", (employee_id,)).fetchone()
                if not existing:
                    raise ValueError(f"Không tìm thấy nhân viên ID={employee_id}")
                # KHÓA CỨNG ID CHẤM CÔNG: tuyệt đối không cho thay đổi enroll_id khi sửa nhân viên
                if "enroll_id" in data and str(data["enroll_id"]).strip() != str(existing["enroll_id"]).strip():
                    raise ValueError(
                        f"Không thể thay đổi ID chấm công ({existing['enroll_id']}). "
                        "Chỉ được phép sửa Mã nhân viên, Họ và tên, Tên chấm công và các thông tin khác."
                    )

                new_emp_code = str(data.get("emp_code", existing["emp_code"])).strip()
                new_card = str(data.get("card_no", existing["card_no"]) or "").strip()
                # Tự động cập nhật attendance_name nếu đổi full_name mà người dùng không tự gõ attendance_name khác
                if not raw_att_name or raw_att_name == existing["attendance_name"]:
                    if full_name != existing["full_name"] and raw_att_name == existing["attendance_name"]:
                        att_name = vietnamese_to_ascii(full_name)

                changed_for_device = (
                    full_name != existing["full_name"]
                    or att_name != (existing["attendance_name"] or "")
                    or new_card != (existing["card_no"] or "")
                )
                needs_sync = 1 if (changed_for_device or existing["needs_device_sync"]) else 0

                conn.execute(
                    """
                    UPDATE employees
                    SET emp_code = ?, full_name = ?, attendance_name = ?, department_id = ?,
                        position = ?, card_no = ?, schedule_id = ?, hire_date = ?, active = ?,
                        needs_device_sync = ?
                    WHERE id = ?
                    """,
                    (
                        new_emp_code,
                        full_name,
                        att_name,
                        data.get("department_id", existing["department_id"]),
                        str(data.get("position", existing["position"]) or "").strip(),
                        new_card,
                        data.get("schedule_id", existing["schedule_id"]),
                        str(data.get("hire_date", existing["hire_date"]) or "").strip(),
                        int(data.get("active", existing["active"])),
                        needs_sync,
                        employee_id,
                    ),
                )
                return employee_id

            enroll_str = str(data.get("enroll_id") or "").strip()
            if not enroll_str:
                raise ValueError("ID chấm công không được để trống.")
            needs_sync = int(data.get("needs_device_sync", 1))
            cur = conn.execute(
                """
                INSERT INTO employees (
                    enroll_id, emp_code, full_name, attendance_name, department_id,
                    position, card_no, schedule_id, hire_date, active, device_uid, needs_device_sync
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    enroll_str,
                    str(data.get("emp_code") or "").strip(),
                    full_name,
                    att_name,
                    data.get("department_id"),
                    str(data.get("position") or "Nhân viên").strip(),
                    str(data.get("card_no") or "").strip(),
                    data.get("schedule_id"),
                    str(data.get("hire_date") or "").strip(),
                    int(data.get("active", 1)),
                    data.get("device_uid"),
                    needs_sync,
                ),
            )
            return int(cur.lastrowid)

    def upsert_employee_from_device(
        self,
        enroll_id: str,
        full_name: str,
        card_no: str = "",
        default_department_id: int | None = None,
        default_schedule_id: int | None = None,
        device_uid: int | None = None,
    ) -> tuple[int, bool]:
        """Tải nhân viên từ máy chấm công về lưu trên máy tính (khóa cố định enroll_id)."""
        enroll_str = str(enroll_id).strip()
        dev_name = str(full_name or "").strip()
        dev_card = str(card_no or "").strip()
        existing = self.get_employee_by_enroll_id(enroll_str)

        if existing:
            # Bảo toàn Họ và tên có dấu nếu người dùng đã tùy chỉnh trên máy tính
            keep_local_name = bool(existing.get("needs_device_sync")) or (
                existing["full_name"]
                and not existing["full_name"].startswith("Nhân viên ")
                and vietnamese_to_ascii(existing["full_name"]) == vietnamese_to_ascii(dev_name)
            )
            new_full_name = existing["full_name"] if keep_local_name else (dev_name or existing["full_name"])
            new_att_name = (
                existing["attendance_name"]
                if existing.get("needs_device_sync")
                else (vietnamese_to_ascii(dev_name) or existing.get("attendance_name") or vietnamese_to_ascii(new_full_name))
            )
            new_card = existing["card_no"] if existing.get("needs_device_sync") else (dev_card or existing["card_no"])
            new_uid = device_uid if device_uid is not None else existing.get("device_uid")

            with self.connection() as conn:
                conn.execute(
                    """
                    UPDATE employees
                    SET full_name = ?, attendance_name = ?, card_no = ?, device_uid = ?
                    WHERE id = ?
                    """,
                    (new_full_name, new_att_name, new_card, new_uid, existing["id"]),
                )
            return int(existing["id"]), False

        emp_code = f"NV{enroll_str.zfill(4)}"
        with self.connection() as conn:
            suffix = 1
            candidate = emp_code
            while conn.execute("SELECT 1 FROM employees WHERE emp_code = ?", (candidate,)).fetchone():
                candidate = f"{emp_code}_{suffix}"
                suffix += 1

            display_name = dev_name or f"Nhân viên {enroll_str}"
            cur = conn.execute(
                """
                INSERT INTO employees (
                    enroll_id, emp_code, full_name, attendance_name, department_id,
                    position, card_no, schedule_id, hire_date, active, device_uid, needs_device_sync
                )
                VALUES (?, ?, ?, ?, ?, 'Nhân viên', ?, ?, ?, 1, ?, 0)
                """,
                (
                    enroll_str,
                    candidate,
                    display_name,
                    vietnamese_to_ascii(display_name),
                    default_department_id,
                    dev_card,
                    default_schedule_id,
                    datetime.now().strftime("%Y-%m-%d"),
                    device_uid,
                ),
            )
            return int(cur.lastrowid), True

    def mark_employees_synced(self, employee_ids: list[int], uid_map: dict[str, int] | None = None) -> None:
        """Đánh dấu danh sách nhân viên đã đẩy thành công lên máy chấm công."""
        if not employee_ids:
            return
        with self.connection() as conn:
            placeholders = ", ".join("?" for _ in employee_ids)
            conn.execute(
                f"UPDATE employees SET needs_device_sync = 0 WHERE id IN ({placeholders})",
                employee_ids,
            )
            if uid_map:
                for enroll_id, uid in uid_map.items():
                    conn.execute(
                        "UPDATE employees SET device_uid = ? WHERE enroll_id = ?",
                        (int(uid), str(enroll_id).strip()),
                    )

    def delete_employee(self, employee_id: int) -> None:
        with self.connection() as conn:
            conn.execute("DELETE FROM employees WHERE id = ?", (employee_id,))

    # ------------------------------------------------------------------
    # Devices
    # ------------------------------------------------------------------
    def list_devices(self) -> list[dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute("SELECT * FROM devices ORDER BY id").fetchall()
            return [dict(r) for r in rows]

    def get_device(self, device_id: int) -> dict[str, Any] | None:
        with self.connection() as conn:
            row = conn.execute("SELECT * FROM devices WHERE id = ?", (device_id,)).fetchone()
            return dict(row) if row else None

    def get_device_by_sn(self, serial_number: str) -> dict[str, Any] | None:
        if not serial_number:
            return None
        with self.connection() as conn:
            row = conn.execute(
                "SELECT * FROM devices WHERE serial_number = ?", (serial_number.strip(),)
            ).fetchone()
            return dict(row) if row else None

    def save_device(self, data: dict[str, Any], device_id: int | None = None) -> int:
        fields = [
            "name", "ip_address", "port", "comm_key", "serial_number",
            "connection_mode", "location", "firmware_version", "user_count",
            "log_count", "last_sync", "status",
        ]
        defaults = {
            "ip_address": "192.168.1.201",
            "port": 4370,
            "comm_key": 0,
            "serial_number": "",
            "connection_mode": "LAN",
            "location": "",
            "firmware_version": "",
            "user_count": 0,
            "log_count": 0,
            "last_sync": "",
            "status": "Chưa kết nối",
        }
        values = [data.get(f, defaults.get(f)) for f in fields]
        with self.connection() as conn:
            if device_id:
                set_clause = ", ".join(f"{f} = ?" for f in fields)
                conn.execute(f"UPDATE devices SET {set_clause} WHERE id = ?", (*values, device_id))
                return device_id
            placeholders = ", ".join("?" for _ in fields)
            cols = ", ".join(fields)
            cur = conn.execute(f"INSERT INTO devices ({cols}) VALUES ({placeholders})", values)
            return int(cur.lastrowid)

    def update_device_runtime_status(
        self,
        device_id: int,
        status: str,
        firmware_version: str | None = None,
        serial_number: str | None = None,
        user_count: int | None = None,
        log_count: int | None = None,
        update_sync_time: bool = False,
    ) -> None:
        updates = ["status = ?"]
        params: list[Any] = [status]
        if firmware_version is not None:
            updates.append("firmware_version = ?")
            params.append(firmware_version)
        if serial_number:
            updates.append("serial_number = ?")
            params.append(serial_number)
        if user_count is not None:
            updates.append("user_count = ?")
            params.append(user_count)
        if log_count is not None:
            updates.append("log_count = ?")
            params.append(log_count)
        if update_sync_time:
            updates.append("last_sync = ?")
            params.append(datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        params.append(device_id)
        with self.connection() as conn:
            conn.execute(f"UPDATE devices SET {', '.join(updates)} WHERE id = ?", params)

    def register_adms_device(self, serial_number: str, remote_ip: str) -> int:
        existing = self.get_device_by_sn(serial_number)
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if existing:
            with self.connection() as conn:
                conn.execute(
                    "UPDATE devices SET ip_address = ?, status = 'Online (ADMS)', last_sync = ? WHERE id = ?",
                    (remote_ip, now_str, existing["id"]),
                )
            return int(existing["id"])
        return self.save_device(
            {
                "name": f"Máy ADMS ({serial_number})",
                "ip_address": remote_ip,
                "port": 4370,
                "comm_key": 0,
                "serial_number": serial_number,
                "connection_mode": "ADMS",
                "location": "Tự động kết nối qua ADMS",
                "last_sync": now_str,
                "status": "Online (ADMS)",
            }
        )

    def delete_device(self, device_id: int) -> None:
        with self.connection() as conn:
            conn.execute("DELETE FROM devices WHERE id = ?", (device_id,))

    # ------------------------------------------------------------------
    # Attendance Logs (Raw Punches)
    # ------------------------------------------------------------------
    def insert_attendance_logs(self, logs: list[dict[str, Any]]) -> tuple[int, int]:
        """Chèn hàng loạt bản ghi chấm công thô. Trả về (số bản ghi mới, số bản ghi trùng)."""
        if not logs:
            return 0, 0
        inserted = 0
        duplicates = 0
        with self.connection() as conn:
            for item in logs:
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO attendance_logs
                        (enroll_id, punch_time, device_id, device_sn, verify_mode, punch_state, work_code, source, note)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(item["enroll_id"]).strip(),
                        str(item["punch_time"]).strip(),
                        item.get("device_id"),
                        str(item.get("device_sn") or ""),
                        int(item.get("verify_mode", 1)),
                        int(item.get("punch_state", 0)),
                        str(item.get("work_code") or "0"),
                        str(item.get("source") or "LAN"),
                        str(item.get("note") or ""),
                    ),
                )
                if cur.rowcount > 0:
                    inserted += 1
                else:
                    duplicates += 1
        return inserted, duplicates

    def list_attendance_logs(
        self,
        start_date: str | None = None,
        end_date: str | None = None,
        enroll_id: str | None = None,
        department_id: int | None = None,
        source: str | None = None,
        limit: int = 2000,
    ) -> list[dict[str, Any]]:
        clauses = ["1 = 1"]
        params: list[Any] = []
        if start_date:
            clauses.append("l.punch_time >= ?")
            params.append(f"{start_date} 00:00:00")
        if end_date:
            clauses.append("l.punch_time <= ?")
            params.append(f"{end_date} 23:59:59")
        if enroll_id:
            clauses.append("l.enroll_id = ?")
            params.append(str(enroll_id).strip())
        if department_id is not None:
            clauses.append("e.department_id = ?")
            params.append(department_id)
        if source:
            clauses.append("l.source = ?")
            params.append(source)

        sql = f"""
            SELECT l.*,
                   COALESCE(e.emp_code, '') AS emp_code,
                   COALESCE(e.full_name, 'Chưa khai báo (ID ' || l.enroll_id || ')') AS full_name,
                   COALESCE(d.name, '') AS department_name,
                   COALESCE(dev.name, l.device_sn, l.source) AS device_name
            FROM attendance_logs l
            LEFT JOIN employees e ON l.enroll_id = e.enroll_id
            LEFT JOIN departments d ON e.department_id = d.id
            LEFT JOIN devices dev ON l.device_id = dev.id
            WHERE {' AND '.join(clauses)}
            ORDER BY l.punch_time DESC
            LIMIT ?
        """
        params.append(limit)
        with self.connection() as conn:
            return [dict(r) for r in conn.execute(sql, params).fetchall()]

    def delete_attendance_log(self, log_id: int) -> None:
        with self.connection() as conn:
            conn.execute("DELETE FROM attendance_logs WHERE id = ?", (log_id,))

    # ------------------------------------------------------------------
    # Holidays & Leave Records
    # ------------------------------------------------------------------
    def list_holidays(self) -> list[dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute("SELECT * FROM holidays ORDER BY holiday_date").fetchall()
            return [dict(r) for r in rows]

    def save_holiday(self, holiday_date: str, name: str, paid: int = 1, holiday_id: int | None = None) -> int:
        with self.connection() as conn:
            if holiday_id:
                conn.execute(
                    "UPDATE holidays SET holiday_date = ?, name = ?, paid = ? WHERE id = ?",
                    (holiday_date, name.strip(), paid, holiday_id),
                )
                return holiday_id
            cur = conn.execute(
                "INSERT INTO holidays (holiday_date, name, paid) VALUES (?, ?, ?)",
                (holiday_date, name.strip(), paid),
            )
            return int(cur.lastrowid)

    def delete_holiday(self, holiday_id: int) -> None:
        with self.connection() as conn:
            conn.execute("DELETE FROM holidays WHERE id = ?", (holiday_id,))

    def list_leave_records(
        self, start_date: str | None = None, end_date: str | None = None
    ) -> list[dict[str, Any]]:
        clauses = ["1 = 1"]
        params: list[Any] = []
        if start_date:
            clauses.append("lr.end_date >= ?")
            params.append(start_date)
        if end_date:
            clauses.append("lr.start_date <= ?")
            params.append(end_date)
        sql = f"""
            SELECT lr.*, e.emp_code, e.enroll_id, e.full_name,
                   COALESCE(d.name, '') AS department_name
            FROM leave_records lr
            JOIN employees e ON lr.employee_id = e.id
            LEFT JOIN departments d ON e.department_id = d.id
            WHERE {' AND '.join(clauses)}
            ORDER BY lr.start_date DESC
        """
        with self.connection() as conn:
            return [dict(r) for r in conn.execute(sql, params).fetchall()]

    def save_leave_record(self, data: dict[str, Any], leave_id: int | None = None) -> int:
        fields = ["employee_id", "start_date", "end_date", "leave_type", "work_units", "reason"]
        values = [data.get(f) for f in fields]
        with self.connection() as conn:
            if leave_id:
                set_clause = ", ".join(f"{f} = ?" for f in fields)
                conn.execute(f"UPDATE leave_records SET {set_clause} WHERE id = ?", (*values, leave_id))
                return leave_id
            placeholders = ", ".join("?" for _ in fields)
            cols = ", ".join(fields)
            cur = conn.execute(f"INSERT INTO leave_records ({cols}) VALUES ({placeholders})", values)
            return int(cur.lastrowid)

    def delete_leave_record(self, leave_id: int) -> None:
        with self.connection() as conn:
            conn.execute("DELETE FROM leave_records WHERE id = ?", (leave_id,))

    # ------------------------------------------------------------------
    # Attendance Results
    # ------------------------------------------------------------------
    def save_attendance_results(self, results: list[dict[str, Any]]) -> int:
        if not results:
            return 0
        with self.connection() as conn:
            for r in results:
                conn.execute(
                    """
                    INSERT INTO attendance_results (
                        employee_id, work_date, shift_id, shift_code,
                        in_time_1, out_time_1, in_time_2, out_time_2,
                        late_minutes, early_minutes, worked_hours, work_units,
                        ot_weekday_hours, ot_weekend_hours, ot_holiday_hours,
                        symbol, note, calculated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                    ON CONFLICT(employee_id, work_date) DO UPDATE SET
                        shift_id = excluded.shift_id,
                        shift_code = excluded.shift_code,
                        in_time_1 = excluded.in_time_1,
                        out_time_1 = excluded.out_time_1,
                        in_time_2 = excluded.in_time_2,
                        out_time_2 = excluded.out_time_2,
                        late_minutes = excluded.late_minutes,
                        early_minutes = excluded.early_minutes,
                        worked_hours = excluded.worked_hours,
                        work_units = excluded.work_units,
                        ot_weekday_hours = excluded.ot_weekday_hours,
                        ot_weekend_hours = excluded.ot_weekend_hours,
                        ot_holiday_hours = excluded.ot_holiday_hours,
                        symbol = excluded.symbol,
                        note = excluded.note,
                        calculated_at = CURRENT_TIMESTAMP
                    """,
                    (
                        r["employee_id"],
                        r["work_date"],
                        r.get("shift_id"),
                        r.get("shift_code", ""),
                        r.get("in_time_1", ""),
                        r.get("out_time_1", ""),
                        r.get("in_time_2", ""),
                        r.get("out_time_2", ""),
                        int(r.get("late_minutes", 0)),
                        int(r.get("early_minutes", 0)),
                        float(r.get("worked_hours", 0.0)),
                        float(r.get("work_units", 0.0)),
                        float(r.get("ot_weekday_hours", 0.0)),
                        float(r.get("ot_weekend_hours", 0.0)),
                        float(r.get("ot_holiday_hours", 0.0)),
                        r.get("symbol", ""),
                        r.get("note", ""),
                    ),
                )
        return len(results)

    def list_attendance_results(
        self,
        start_date: str,
        end_date: str,
        department_id: int | None = None,
        employee_id: int | None = None,
    ) -> list[dict[str, Any]]:
        clauses = ["r.work_date >= ?", "r.work_date <= ?"]
        params: list[Any] = [start_date, end_date]
        if department_id is not None:
            clauses.append("e.department_id = ?")
            params.append(department_id)
        if employee_id is not None:
            clauses.append("r.employee_id = ?")
            params.append(employee_id)

        sql = f"""
            SELECT r.*, e.emp_code, e.enroll_id, e.full_name, e.position,
                   COALESCE(d.name, 'Chưa phân phòng') AS department_name
            FROM attendance_results r
            JOIN employees e ON r.employee_id = e.id
            LEFT JOIN departments d ON e.department_id = d.id
            WHERE {' AND '.join(clauses)}
            ORDER BY r.work_date, CAST(e.enroll_id AS INTEGER), e.enroll_id
        """
        with self.connection() as conn:
            return [dict(row) for row in conn.execute(sql, params).fetchall()]

    # ------------------------------------------------------------------
    # Dashboard KPIs
    # ------------------------------------------------------------------
    def get_dashboard_stats(self, today_str: str | None = None) -> dict[str, Any]:
        today = today_str or datetime.now().strftime("%Y-%m-%d")
        with self.connection() as conn:
            total_employees = conn.execute(
                "SELECT COUNT(*) FROM employees WHERE active = 1"
            ).fetchone()[0]
            total_departments = conn.execute("SELECT COUNT(*) FROM departments").fetchone()[0]
            total_devices = conn.execute("SELECT COUNT(*) FROM devices").fetchone()[0]
            online_devices = conn.execute(
                "SELECT COUNT(*) FROM devices WHERE status LIKE 'Online%' OR status LIKE 'Đã kết nối%'"
            ).fetchone()[0]
            today_punches = conn.execute(
                "SELECT COUNT(*) FROM attendance_logs WHERE punch_time LIKE ?", (f"{today}%",)
            ).fetchone()[0]
            today_checked_in = conn.execute(
                "SELECT COUNT(DISTINCT enroll_id) FROM attendance_logs WHERE punch_time LIKE ?",
                (f"{today}%",),
            ).fetchone()[0]
            total_logs = conn.execute("SELECT COUNT(*) FROM attendance_logs").fetchone()[0]
            total_shifts = conn.execute("SELECT COUNT(*) FROM shifts").fetchone()[0]

            return {
                "total_employees": total_employees,
                "total_departments": total_departments,
                "total_devices": total_devices,
                "online_devices": online_devices,
                "today_punches": today_punches,
                "today_checked_in": today_checked_in,
                "total_logs": total_logs,
                "total_shifts": total_shifts,
            }
