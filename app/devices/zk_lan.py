"""Kết nối máy chấm công Ronald Jack / ZKTeco qua mạng LAN (TCP/UDP cổng 4370) và chế độ Giả lập."""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from app.config import vietnamese_to_ascii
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
        """Tải danh sách nhân viên từ máy chấm công về lưu trên máy tính (khóa cố định ID chấm công)."""
        mode = str(device.get("connection_mode") or "LAN").upper()
        depts = self.db.list_departments()
        scheds = self.db.list_schedules()
        default_dept_id = depts[0]["id"] if depts else None
        default_sched_id = scheds[0]["id"] if scheds else None

        if mode == "ADMS":
            raise ValueError(
                "Máy chấm công ở chế độ ADMS sẽ tự đẩy danh sách nhân viên (OPERLOG) khi bật ADMS Server. "
                "Để tải chủ động ngay lập tức, vui lòng chọn máy kết nối LAN (cổng 4370) hoặc máy Giả lập."
            )

        if mode == "SIMULATOR":
            demo_users = [
                (11, "1011", "Nguyen Thi Kim Ngan", "00102991"),
                (12, "1012", "Trinh Van Quyet", "00102992"),
            ]
            created = 0
            updated = 0
            for duid, pin, name, card in demo_users:
                _, is_new = self.db.upsert_employee_from_device(
                    pin, name, card, default_dept_id, default_sched_id, device_uid=duid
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
                    device_uid=int(getattr(u, "uid", 0) or 0) or None,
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

    def upload_employees(
        self,
        device: dict[str, Any],
        employees: list[dict[str, Any]],
        adms_server=None,
    ) -> int:
        """Đẩy ngược danh sách nhân viên (Họ tên/Tên chấm công, Mã thẻ theo ID chấm công cố định) lên máy chấm công.

        Bảo toàn tuyệt đối UID nội bộ, mật khẩu, quyền và dữ liệu vân tay/khuôn mặt đã đăng ký trên máy!
        """
        if not employees:
            return 0
        mode = str(device.get("connection_mode") or "LAN").upper()
        emp_ids = [int(e["id"]) for e in employees if e.get("id") is not None]

        if mode == "SIMULATOR":
            self.db.mark_employees_synced(emp_ids)
            self.db.update_device_runtime_status(
                device["id"],
                status="Online (Giả lập)",
                user_count=len(self.db.list_employees(active_only=True)),
                update_sync_time=True,
            )
            return len(employees)

        if mode == "ADMS":
            sn = str(device.get("serial_number") or "").strip()
            if not sn:
                raise ValueError("Thiết bị ADMS chưa có số Serial (SN).")
            if adms_server is None or not adms_server.is_running:
                raise RuntimeError(
                    "ADMS Push Server chưa chạy. Vui lòng khởi động ADMS Server trước khi đẩy lệnh cập nhật nhân viên."
                )
            for idx, emp in enumerate(employees, start=1):
                enroll_str = str(emp["enroll_id"]).strip()
                ascii_name = vietnamese_to_ascii(emp.get("attendance_name") or emp.get("full_name") or enroll_str)
                card_str = str(emp.get("card_no") or "").strip()
                cmd = f"C:{int(datetime.now().timestamp()) + idx}:DATA UPDATE USERINFO PIN={enroll_str}\tName={ascii_name}\tCard={card_str}"
                adms_server.queue_command(sn, cmd)
            self.db.mark_employees_synced(emp_ids)
            return len(employees)

        conn = self._connect_zk(device)
        try:
            conn.disable_device()
            existing_users = conn.get_users() or []
            existing_by_pin = {str(u.user_id).strip(): u for u in existing_users}
            next_uid = max((int(getattr(u, "uid", 0) or 0) for u in existing_users), default=0) + 1

            uploaded = 0
            uid_map: dict[str, int] = {}
            for emp in employees:
                enroll_str = str(emp["enroll_id"]).strip()
                existing_u = existing_by_pin.get(enroll_str)

                if existing_u is not None:
                    # Giữ nguyên UID, quyền quản trị, mật khẩu, nhóm để không làm mất vân tay/khuôn mặt
                    uid = int(existing_u.uid)
                    privilege = int(getattr(existing_u, "privilege", 0) or 0)
                    password = str(getattr(existing_u, "password", "") or "")
                    group_id = str(getattr(existing_u, "group_id", "") or "")
                else:
                    saved_uid = emp.get("device_uid")
                    if saved_uid and int(saved_uid) > 0:
                        uid = int(saved_uid)
                    else:
                        uid = next_uid
                        next_uid += 1
                    privilege = 0
                    password = ""
                    group_id = ""

                card_str = str(emp.get("card_no") or "").strip()
                card_int = int(card_str) if card_str.isdigit() else 0
                # Chuyển tên chấm công sang ASCII không dấu <= 24 ký tự để màn hình Ronald Jack hiển thị chuẩn
                ascii_name = vietnamese_to_ascii(emp.get("attendance_name") or emp.get("full_name") or enroll_str)

                conn.set_user(
                    uid=uid,
                    name=ascii_name,
                    privilege=privilege,
                    password=password,
                    group_id=group_id,
                    user_id=enroll_str,
                    card=card_int,
                )
                uid_map[enroll_str] = uid
                uploaded += 1

            self.db.mark_employees_synced(emp_ids, uid_map=uid_map)
            self.db.update_device_runtime_status(
                device["id"],
                status="Đã kết nối (LAN)",
                user_count=max(len(existing_users), len(uid_map)),
                update_sync_time=True,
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
