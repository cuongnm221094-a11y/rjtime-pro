"""Kết nối máy chấm công Ronald Jack / ZKTeco qua mạng LAN (TCP/UDP cổng 4370) và chế độ Giả lập."""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from app.database.db import Database

try:
    from zk import ZK
except ImportError:  # pragma: no cover
    ZK = None


@dataclass
class DeviceInfo:
    serial_number: str
    firmware_version: str
    platform: str
    device_name: str
    user_count: int
    log_count: int
    device_time: str


class DeviceConnector:
    """Điều khiển kết nối mạng LAN (pyzk) và chế độ Giả lập cho máy chấm công Ronald Jack."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def _connect_zk(self, device: dict[str, Any], timeout: int = 8):
        if ZK is None:
            raise RuntimeError("Chưa cài đặt thư viện pyzk (pip install pyzk).")

        ip = str(device.get("ip_address") or "").strip()
        port = int(device.get("port") or 4370)
        comm_key = int(device.get("comm_key") or 0)
        if not ip:
            raise ValueError("Chưa cấu hình địa chỉ IP cho máy chấm công.")

        last_err: Exception | None = None
        # Thử TCP trước (máy đời mới), sau đó fallback sang UDP (máy đời cũ như X628C/RJ2000)
        for force_udp in (False, True):
            try:
                zk = ZK(ip, port=port, timeout=timeout, password=comm_key, force_udp=force_udp, ommit_ping=True)
                conn = zk.connect()
                return conn
            except Exception as exc:
                last_err = exc
        raise ConnectionError(f"Không thể kết nối máy chấm công {ip}:{port}. Chi tiết: {last_err}")

    def test_connection(self, device: dict[str, Any]) -> DeviceInfo:
        mode = str(device.get("connection_mode") or "LAN").upper()
        if mode == "SIMULATOR":
            emps = self.db.list_employees(active_only=True)
            logs = self.db.list_attendance_logs(limit=5000)
            info = DeviceInfo(
                serial_number=device.get("serial_number") or "RJX628C20260001",
                firmware_version="Ver 6.60 (Ronald Jack Simulator)",
                platform="ZEM800_TFT",
                device_name=device.get("name") or "Ronald Jack Simulator",
                user_count=len(emps),
                log_count=len(logs),
                device_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            )
            self.db.update_device_runtime_status(
                device["id"],
                status="Online (Giả lập)",
                firmware_version=info.firmware_version,
                serial_number=info.serial_number,
                user_count=info.user_count,
                log_count=info.log_count,
                update_sync_time=True,
            )
            return info

        if mode == "ADMS":
            raise ValueError(
                "Thiết bị này đang ở chế độ ADMS (máy chủ động đẩy dữ liệu về phần mềm qua HTTP). "
                "Vui lòng bật ADMS Push Server để nhận tín hiệu từ máy."
            )

        conn = self._connect_zk(device)
        try:
            conn.disable_device()
            sn = str(conn.get_serialnumber() or device.get("serial_number") or "")
            fw = str(conn.get_firmware_version() or "")
            platform = str(conn.get_platform() or "")
            dev_name = str(conn.get_device_name() or device.get("name") or "")
            dev_time = conn.get_time()
            conn.read_sizes()
            user_count = int(getattr(conn, "users", 0) or 0)
            log_count = int(getattr(conn, "records", 0) or 0)
            info = DeviceInfo(
                serial_number=sn,
                firmware_version=fw,
                platform=platform,
                device_name=dev_name,
                user_count=user_count,
                log_count=log_count,
                device_time=dev_time.strftime("%Y-%m-%d %H:%M:%S") if dev_time else "",
            )
            self.db.update_device_runtime_status(
                device["id"],
                status="Đã kết nối (LAN)",
                firmware_version=fw,
                serial_number=sn,
                user_count=user_count,
                log_count=log_count,
                update_sync_time=True,
            )
            return info
        finally:
            try:
                conn.enable_device()
                conn.disconnect()
            except Exception:
                pass

    def download_attendance(self, device: dict[str, Any]) -> dict[str, int]:
        """Tải dữ liệu chấm công từ máy chấm công về CSDL."""
        mode = str(device.get("connection_mode") or "LAN").upper()
        if mode == "SIMULATOR":
            return self._simulate_download_attendance(device)

        if mode == "ADMS":
            raise ValueError("Thiết bị ADMS tự động đẩy log về server, không cần tải chủ động qua cổng 4370.")

        conn = self._connect_zk(device)
        try:
            conn.disable_device()
            records = conn.get_attendance() or []
            sn = str(conn.get_serialnumber() or device.get("serial_number") or "")
            payload = [
                {
                    "enroll_id": str(rec.user_id).strip(),
                    "punch_time": rec.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                    "device_id": device["id"],
                    "device_sn": sn,
                    "verify_mode": int(getattr(rec, "status", 1) or 1),
                    "punch_state": int(getattr(rec, "punch", 0) or 0),
                    "work_code": "0",
                    "source": "LAN",
                    "note": f"Tải từ máy {device['name']}",
                }
                for rec in records
            ]
            inserted, duplicates = self.db.insert_attendance_logs(payload)
            self.db.update_device_runtime_status(
                device["id"],
                status="Đã kết nối (LAN)",
                serial_number=sn,
                log_count=len(records),
                update_sync_time=True,
            )
            return {"total": len(records), "inserted": inserted, "duplicates": duplicates}
        finally:
            try:
                conn.enable_device()
                conn.disconnect()
            except Exception:
                pass

    def _simulate_download_attendance(self, device: dict[str, Any]) -> dict[str, int]:
        """Giả lập tải lượt chấm công mới trong ngày hôm nay cho các nhân viên đang hoạt động."""
        employees = self.db.list_employees(active_only=True)
        if not employees:
            return {"total": 0, "inserted": 0, "duplicates": 0}

        now = datetime.now()
        today = now.strftime("%Y-%m-%d")
        rng = random.Random()
        sample_emps = rng.sample(employees, k=min(4, len(employees)))
        payload = []
        for idx, emp in enumerate(sample_emps):
            punch_dt = now - timedelta(minutes=rng.randint(1, 25), seconds=idx * 7)
            payload.append(
                {
                    "enroll_id": emp["enroll_id"],
                    "punch_time": punch_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    "device_id": device["id"],
                    "device_sn": device.get("serial_number") or "RJX628C20260001",
                    "verify_mode": rng.choice([1, 2, 15]),
                    "punch_state": 0 if punch_dt.hour < 12 else 1,
                    "work_code": "0",
                    "source": "SIMULATOR",
                    "note": f"Tải giả lập ngày {today}",
                }
            )
        inserted, duplicates = self.db.insert_attendance_logs(payload)
        self.db.update_device_runtime_status(
            device["id"],
            status="Online (Giả lập)",
            log_count=len(self.db.list_attendance_logs(limit=10000)),
            update_sync_time=True,
        )
        return {"total": len(payload), "inserted": inserted, "duplicates": duplicates}

    def download_users(self, device: dict[str, Any]) -> dict[str, int]:
        """Tải danh sách nhân viên từ máy chấm công về phần mềm."""
        mode = str(device.get("connection_mode") or "LAN").upper()
        depts = self.db.list_departments()
        scheds = self.db.list_schedules()
        default_dept_id = depts[0]["id"] if depts else None
        default_sched_id = scheds[0]["id"] if scheds else None

        if mode == "SIMULATOR":
            demo_users = [
                ("1011", "Nguyễn Thị Kim Ngân", "00102991"),
                ("1012", "Trịnh Văn Quyết", "00102992"),
            ]
            created = 0
            updated = 0
            for uid, name, card in demo_users:
                _, is_new = self.db.upsert_employee_from_device(
                    uid, name, card, default_dept_id, default_sched_id
                )
                if is_new:
                    created += 1
                else:
                    updated += 1
            self.db.update_device_runtime_status(
                device["id"],
                status="Online (Giả lập)",
                user_count=len(self.db.list_employees(active_only=True)),
                update_sync_time=True,
            )
            return {"total": len(demo_users), "created": created, "updated": updated}

        conn = self._connect_zk(device)
        try:
            conn.disable_device()
            users = conn.get_users() or []
            created = 0
            updated = 0
            for u in users:
                _, is_new = self.db.upsert_employee_from_device(
                    str(u.user_id),
                    str(u.name or ""),
                    str(u.card or ""),
                    default_dept_id,
                    default_sched_id,
                )
                if is_new:
                    created += 1
                else:
                    updated += 1
            self.db.update_device_runtime_status(
                device["id"],
                status="Đã kết nối (LAN)",
                user_count=len(users),
                update_sync_time=True,
            )
            return {"total": len(users), "created": created, "updated": updated}
        finally:
            try:
                conn.enable_device()
                conn.disconnect()
            except Exception:
                pass

    def upload_employees(self, device: dict[str, Any], employees: list[dict[str, Any]]) -> int:
        """Đẩy danh sách nhân viên từ phần mềm lên máy chấm công."""
        if not employees:
            return 0
        mode = str(device.get("connection_mode") or "LAN").upper()
        if mode == "SIMULATOR":
            self.db.update_device_runtime_status(
                device["id"],
                status="Online (Giả lập)",
                user_count=len(self.db.list_employees(active_only=True)),
                update_sync_time=True,
            )
            return len(employees)

        conn = self._connect_zk(device)
        try:
            conn.disable_device()
            uploaded = 0
            for idx, emp in enumerate(employees, start=1):
                enroll_str = str(emp["enroll_id"]).strip()
                uid = int(enroll_str) if enroll_str.isdigit() else idx
                card_int = int(emp["card_no"]) if str(emp.get("card_no") or "").isdigit() else 0
                # Máy chấm công thường giới hạn tên ASCII / độ dài ~24 ký tự
                name = str(emp["full_name"] or enroll_str)[:24]
                conn.set_user(
                    uid=uid,
                    name=name,
                    privilege=0,
                    password="",
                    group_id="",
                    user_id=enroll_str,
                    card=card_int,
                )
                uploaded += 1
            self.db.update_device_runtime_status(
                device["id"], status="Đã kết nối (LAN)", update_sync_time=True
            )
            return uploaded
        finally:
            try:
                conn.enable_device()
                conn.disconnect()
            except Exception:
                pass

    def sync_device_time(self, device: dict[str, Any]) -> str:
        """Đồng bộ thời gian máy tính xuống máy chấm công."""
        now = datetime.now()
        mode = str(device.get("connection_mode") or "LAN").upper()
        if mode == "SIMULATOR":
            self.db.update_device_runtime_status(
                device["id"], status="Online (Giả lập)", update_sync_time=True
            )
            return now.strftime("%Y-%m-%d %H:%M:%S")

        conn = self._connect_zk(device)
        try:
            conn.set_time(now)
            self.db.update_device_runtime_status(
                device["id"], status="Đã kết nối (LAN)", update_sync_time=True
            )
            return now.strftime("%Y-%m-%d %H:%M:%S")
        finally:
            try:
                conn.disconnect()
            except Exception:
                pass

    def clear_attendance_logs(self, device: dict[str, Any]) -> None:
        """Xóa dữ liệu chấm công trong bộ nhớ máy chấm công."""
        mode = str(device.get("connection_mode") or "LAN").upper()
        if mode == "SIMULATOR":
            self.db.update_device_runtime_status(
                device["id"], status="Online (Giả lập)", log_count=0, update_sync_time=True
            )
            return

        conn = self._connect_zk(device)
        try:
            conn.disable_device()
            conn.clear_attendance()
            self.db.update_device_runtime_status(
                device["id"], status="Đã kết nối (LAN)", log_count=0, update_sync_time=True
            )
        finally:
            try:
                conn.enable_device()
                conn.disconnect()
            except Exception:
                pass
