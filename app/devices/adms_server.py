"""Máy chủ ADMS / iClock Push Server nhúng (chuẩn Ronald Jack Online / ZKTeco Push SDK).

Hỗ trợ các endpoint tiêu chuẩn của máy chấm công Ronald Jack / ZKTeco:
- GET  /iclock/cdata?SN=<serial>&options=all  -> Bắt tay cấu hình thiết bị
- POST /iclock/cdata?SN=<serial>&table=ATTLOG -> Nhận dữ liệu chấm công thời gian thực
- POST /iclock/cdata?SN=<serial>&table=OPERLOG -> Nhận cập nhật thông tin nhân viên
- GET  /iclock/getrequest?SN=<serial>         -> Kiểm tra hàng đợi lệnh
- POST /iclock/devicecmd?SN=<serial>          -> Xác nhận thực thi lệnh
"""

from __future__ import annotations

import json
import threading
import urllib.request
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable
from urllib.parse import parse_qs, urlparse

from app.database.db import Database


class ADMSPushServer:
    """HTTP Server chạy nền nhận gói tin chấm công tự động từ máy chấm công ADMS."""

    def __init__(
        self,
        db: Database,
        host: str = "0.0.0.0",
        port: int = 8081,
        on_event: Callable[[str], None] | None = None,
        on_new_punches: Callable[[int, str], None] | None = None,
    ) -> None:
        self.db = db
        self.host = host
        self.port = port
        self.on_event = on_event
        self.on_new_punches = on_new_punches
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self._running = False
        self._command_queues: dict[str, list[str]] = {}
        self._queue_lock = threading.Lock()

    @property
    def is_running(self) -> bool:
        return self._running

    def _emit(self, message: str) -> None:
        if self.on_event:
            ts = datetime.now().strftime("%H:%M:%S")
            self.on_event(f"[{ts}] {message}")

    def queue_command(self, serial_number: str, command: str) -> None:
        """Đưa lệnh vào hàng đợi cho máy chấm công ADMS (VD: C:1:CHECK hoặc C:2:CLEAR LOG)."""
        with self._queue_lock:
            self._command_queues.setdefault(serial_number, []).append(command)

    def pop_commands(self, serial_number: str) -> list[str]:
        with self._queue_lock:
            cmds = self._command_queues.pop(serial_number, [])
            return cmds

    def start(self, port: int | None = None) -> None:
        if self._running:
            return
        if port is not None:
            self.port = port

        server_ref = self

        class _Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, format: str, *args) -> None:  # noqa: A002
                # Chặn stderr mặc định của BaseHTTPRequestHandler để giữ console sạch
                return

            def _send_text(self, body: str, status: int = 200, content_type: str = "text/plain") -> None:
                raw = body.encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", f"{content_type}; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self) -> None:
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                sn = (params.get("SN") or params.get("sn") or [""])[0].strip()
                client_ip = self.client_address[0]

                if parsed.path == "/health":
                    self._send_text(
                        json.dumps({"status": "ok", "service": "RJTime Pro ADMS", "port": server_ref.port}),
                        content_type="application/json",
                    )
                    return

                if parsed.path.rstrip("/") == "/iclock/cdata":
                    if sn:
                        server_ref.db.register_adms_device(sn, client_ip)
                        server_ref._emit(f"ADMS Handshake từ thiết bị SN={sn} ({client_ip})")
                    response = (
                        f"GET OPTION FROM: {sn}\r\n"
                        "ATTLOGStamp=0\r\n"
                        "OPERLOGStamp=0\r\n"
                        "ATTPHOTOStamp=0\r\n"
                        "ErrorDelay=30\r\n"
                        "Delay=10\r\n"
                        "TransTimes=00:00;14:05\r\n"
                        "TransInterval=1\r\n"
                        "TransFlag=1111111111\r\n"
                        "TimeZone=7\r\n"
                        "Realtime=1\r\n"
                        "Encrypt=0\r\n"
                    )
                    self._send_text(response)
                    return

                if parsed.path.rstrip("/") == "/iclock/getrequest":
                    if sn:
                        server_ref.db.register_adms_device(sn, client_ip)
                        cmds = server_ref.pop_commands(sn)
                        if cmds:
                            server_ref._emit(f"Gửi {len(cmds)} lệnh xuống SN={sn}")
                            self._send_text("\r\n".join(cmds) + "\r\n")
                            return
                    self._send_text("OK")
                    return

                self._send_text("RJTime Pro ADMS Push Server Ready")

            def do_POST(self) -> None:
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                sn = (params.get("SN") or params.get("sn") or ["UNKNOWN"])[0].strip()
                table = (params.get("table") or [""])[0].strip().upper()
                client_ip = self.client_address[0]

                length = int(self.headers.get("Content-Length", "0") or "0")
                raw_bytes = self.rfile.read(length) if length > 0 else b""
                text = raw_bytes.decode("utf-8", errors="replace")

                if parsed.path.rstrip("/") == "/iclock/cdata":
                    device_id = server_ref.db.register_adms_device(sn, client_ip)
                    if table == "ATTLOG":
                        inserted, total = server_ref._process_attlog_body(text, device_id, sn)
                        server_ref._emit(
                            f"Nhận ATTLOG từ SN={sn} ({client_ip}): {total} dòng, lưu mới {inserted} bản ghi."
                        )
                        if inserted > 0 and server_ref.on_new_punches:
                            server_ref.on_new_punches(inserted, sn)
                        self._send_text(f"OK: {total}")
                        return

                    if table == "OPERLOG":
                        users_count = server_ref._process_operlog_body(text)
                        server_ref._emit(
                            f"Nhận OPERLOG từ SN={sn}: đồng bộ {users_count} nhân viên."
                        )
                        self._send_text(f"OK: {users_count}")
                        return

                    server_ref._emit(f"Nhận gói {table or 'RAW'} từ SN={sn} ({len(raw_bytes)} bytes)")
                    self._send_text("OK")
                    return

                if parsed.path.rstrip("/") == "/iclock/devicecmd":
                    server_ref._emit(f"Thiết bị SN={sn} phản hồi lệnh: {text.strip()[:120]}")
                    self._send_text("OK")
                    return

                self._send_text("OK")

        self._httpd = ThreadingHTTPServer((self.host, self.port), _Handler)
        self._httpd.daemon_threads = True
        self._running = True
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        self._emit(f"ADMS Push Server đã khởi động tại http://{self.host}:{self.port}/iclock/cdata")

    def stop(self) -> None:
        if not self._running:
            return
        self._running = False
        if self._httpd:
            try:
                self._httpd.shutdown()
                self._httpd.server_close()
            except Exception:
                pass
            self._httpd = None
        self._emit("ADMS Push Server đã dừng.")

    def _process_attlog_body(self, text: str, device_id: int, sn: str) -> tuple[int, int]:
        logs = []
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            parts = line.split("\t")
            if len(parts) < 2:
                parts = line.split()
                if len(parts) >= 3:
                    # Trường hợp PIN YYYY-MM-DD HH:MM:SS ...
                    parts = [parts[0], f"{parts[1]} {parts[2]}", *parts[3:]]
                else:
                    continue
            enroll_id = parts[0].strip()
            punch_time = parts[1].strip()
            if not _is_valid_datetime(punch_time):
                continue
            punch_state = _safe_int(parts[2] if len(parts) > 2 else 0, 0)
            verify_mode = _safe_int(parts[3] if len(parts) > 3 else 1, 1)
            work_code = parts[4].strip() if len(parts) > 4 else "0"
            logs.append(
                {
                    "enroll_id": enroll_id,
                    "punch_time": punch_time,
                    "device_id": device_id,
                    "device_sn": sn,
                    "verify_mode": verify_mode,
                    "punch_state": punch_state,
                    "work_code": work_code,
                    "source": "ADMS",
                    "note": f"ADMS Push ({sn})",
                }
            )
        inserted, _ = self.db.insert_attendance_logs(logs)
        return inserted, len(logs)

    def _process_operlog_body(self, text: str) -> int:
        count = 0
        depts = self.db.list_departments()
        scheds = self.db.list_schedules()
        default_dept = depts[0]["id"] if depts else None
        default_sched = scheds[0]["id"] if scheds else None

        for line in text.splitlines():
            line = line.strip()
            if not line.upper().startswith("USER "):
                continue
            kv = {}
            for token in line[5:].split("\t"):
                if "=" in token:
                    k, v = token.split("=", 1)
                    kv[k.strip().upper()] = v.strip()
            pin = kv.get("PIN")
            if pin:
                self.db.upsert_employee_from_device(
                    pin, kv.get("NAME", ""), kv.get("CARD", ""), default_dept, default_sched
                )
                count += 1
        return count


def _safe_int(val, default: int = 0) -> int:
    try:
        return int(str(val).strip())
    except (ValueError, TypeError):
        return default


def _is_valid_datetime(text: str) -> bool:
    try:
        datetime.strptime(text, "%Y-%m-%d %H:%M:%S")
        return True
    except ValueError:
        return False


def send_test_adms_push(
    port: int,
    serial_number: str = "RJ800WIFI2026003",
    enroll_id: str = "1001",
    punch_time: str | None = None,
) -> str:
    """Gửi một gói tin POST /iclock/cdata?table=ATTLOG giả lập tới ADMS Server cục bộ."""
    ts = punch_time or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    url = f"http://127.0.0.1:{port}/iclock/cdata?SN={serial_number}&table=ATTLOG&Stamp=9999"
    body = f"{enroll_id}\t{ts}\t0\t15\t0\t0\n".encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", "text/plain")
    with urllib.request.urlopen(req, timeout=5) as resp:
        return resp.read().decode("utf-8", errors="replace").strip()
