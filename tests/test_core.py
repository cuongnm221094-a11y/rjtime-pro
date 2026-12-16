"""Kiểm thử toàn diện cho CSDL, kết nối thiết bị (LAN Simulator, ADMS, USB), bộ máy tính công và xuất Excel."""

from __future__ import annotations

import socket
import urllib.request
from pathlib import Path

from openpyxl import load_workbook

from app.database.db import Database
from app.database.seed import seed_demo_data
from app.devices.adms_server import ADMSPushServer, send_test_adms_push
from app.devices.usb_importer import generate_sample_attlog_file, import_usb_attendance_file
from app.devices.zk_lan import DeviceConnector
from app.engine.calculator import AttendanceCalculator, build_matrix_report, build_monthly_summary
from app.engine.excel_exporter import export_attendance_excel


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def test_database_seed_and_backup(tmp_path: Path) -> None:
    db_file = tmp_path / "test.db"
    db = Database(db_file)
    assert seed_demo_data(db) is True
    assert seed_demo_data(db) is False  # Idempotent

    stats = db.get_dashboard_stats()
    assert stats["total_employees"] == 10
    assert stats["total_departments"] == 5
    assert stats["total_devices"] == 3
    assert stats["total_logs"] > 0

    backup_file = tmp_path / "backup.db"
    db.backup_to(backup_file)
    assert backup_file.exists() and backup_file.stat().st_size > 0


def test_simulator_lan_connector(tmp_path: Path) -> None:
    import pytest

    db = Database(tmp_path / "sim.db")
    seed_demo_data(db)
    connector = DeviceConnector(db)
    sim_dev = next(d for d in db.list_devices() if d["connection_mode"] == "SIMULATOR")

    info = connector.test_connection(sim_dev)
    assert "Simulator" in info.firmware_version
    assert info.user_count == 10

    res_att = connector.download_attendance(sim_dev)
    assert res_att["total"] > 0

    # 1. Tải nhân viên từ máy chấm công về lưu trên máy tính
    res_usr = connector.download_users(sim_dev)
    assert res_usr["created"] == 2
    assert len(db.list_employees()) == 12

    emp = db.get_employee_by_enroll_id("1011")
    assert emp is not None
    assert emp["needs_device_sync"] == 0

    # 2. Cố tình thay đổi ID chấm công -> PHẢI bị chặn!
    with pytest.raises(ValueError):
        db.save_employee({"enroll_id": "9999", "emp_code": "KD011", "full_name": "Nguyễn Thị Kim Ngân"}, employee_id=emp["id"])

    # 3. Chỉnh sửa Mã nhân viên và Họ và tên (giữ nguyên ID chấm công 1011)
    db.save_employee(
        {
            "emp_code": "KD-011",
            "full_name": "Đặng Thị Kim Ngân",
            "card_no": "00102991",
        },
        employee_id=emp["id"],
    )
    edited = db.get_employee(emp["id"])
    assert edited["enroll_id"] == "1011"
    assert edited["emp_code"] == "KD-011"
    assert edited["full_name"] == "Đặng Thị Kim Ngân"
    assert edited["attendance_name"] == "Dang Thi Kim Ngan"
    assert edited["needs_device_sync"] == 1

    # 4. Đẩy ngược nhân viên vừa sửa lên máy chấm công -> cờ đồng bộ về 0
    uploaded = connector.upload_employees(sim_dev, [edited])
    assert uploaded == 1
    after_push = db.get_employee(emp["id"])
    assert after_push["needs_device_sync"] == 0

    synced_ts = connector.sync_device_time(sim_dev)
    assert len(synced_ts) == 19


def test_usb_attlog_importer(tmp_path: Path) -> None:
    db = Database(tmp_path / "usb.db")
    seed_demo_data(db)

    att_file = tmp_path / "1_attlog.dat"
    generate_sample_attlog_file(att_file, ["1001", "2099"])
    res1 = import_usb_attendance_file(db, att_file, auto_create_employees=True)
    assert res1["parsed"] == 4
    assert res1["inserted"] == 4
    assert res1["created_employees"] == 1  # 2099 tự tạo mới
    assert db.get_employee_by_enroll_id("2099") is not None

    # Nhập lại lần 2 phải lọc trùng 100%
    res2 = import_usb_attendance_file(db, att_file)
    assert res2["inserted"] == 0
    assert res2["duplicates"] == 4


def test_adms_push_server_end_to_end(tmp_path: Path) -> None:
    db = Database(tmp_path / "adms.db")
    seed_demo_data(db)
    port = _free_port()
    events: list[str] = []
    server = ADMSPushServer(db, host="127.0.0.1", port=port, on_event=events.append)
    server.start()
    try:
        # 1. Handshake GET /iclock/cdata
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/iclock/cdata?SN=TESTSN999&options=all", timeout=5) as resp:
            txt = resp.read().decode("utf-8")
            assert "GET OPTION FROM: TESTSN999" in txt
            assert "TimeZone=7" in txt
        assert db.get_device_by_sn("TESTSN999") is not None

        # 2. Push ATTLOG POST
        ack = send_test_adms_push(port, "TESTSN999", "1001", "2026-12-10 07:55:00")
        assert ack.startswith("OK:")
        logs = db.list_attendance_logs(start_date="2026-12-10", end_date="2026-12-10", enroll_id="1001", source="ADMS")
        assert len(logs) == 1

        # 3. Command queue via GET /iclock/getrequest
        server.queue_command("TESTSN999", "C:101:CHECK")
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/iclock/getrequest?SN=TESTSN999", timeout=5) as resp:
            assert "C:101:CHECK" in resp.read().decode("utf-8")
    finally:
        server.stop()


def test_attendance_calculator_all_scenarios(tmp_path: Path) -> None:
    db = Database(tmp_path / "calc.db")
    dept_id = db.save_department("KT", "Kỹ Thuật")

    # Ca hành chính 08:00-17:00 nghỉ trưa 12:00-13:00
    sh_hc = db.save_shift({
        "code": "HC", "name": "Hành chính", "start_time": "08:00", "end_time": "17:00",
        "break_start": "12:00", "break_end": "13:00", "is_overnight": 0, "require_break_punches": 0,
        "check_in_start": "06:00", "check_in_end": "11:30", "check_out_start": "13:00", "check_out_end": "23:00",
        "late_grace_min": 5, "early_grace_min": 5, "ot_after_min": 30,
        "standard_work_units": 1.0, "standard_hours": 8.0,
    })
    # Ca đêm qua ngày 22:00-06:00
    sh_dem = db.save_shift({
        "code": "CA3", "name": "Ca đêm", "start_time": "22:00", "end_time": "06:00",
        "break_start": "", "break_end": "", "is_overnight": 1, "require_break_punches": 0,
        "check_in_start": "20:00", "check_in_end": "23:59", "check_out_start": "04:00", "check_out_end": "10:00",
        "late_grace_min": 5, "early_grace_min": 5, "ot_after_min": 30,
        "standard_work_units": 1.0, "standard_hours": 8.0,
    })

    sched_hc = db.save_schedule({
        "name": "Lịch HC", "description": "", "auto_detect_shift": 0,
        "mon_shift_id": sh_hc, "tue_shift_id": sh_hc, "wed_shift_id": sh_hc,
        "thu_shift_id": sh_hc, "fri_shift_id": sh_hc, "sat_shift_id": None, "sun_shift_id": None,
    })
    sched_dem = db.save_schedule({
        "name": "Lịch Đêm", "description": "", "auto_detect_shift": 0,
        "mon_shift_id": sh_dem, "tue_shift_id": sh_dem, "wed_shift_id": sh_dem,
        "thu_shift_id": sh_dem, "fri_shift_id": sh_dem, "sat_shift_id": None, "sun_shift_id": None,
    })

    emp1 = db.save_employee({
        "enroll_id": "101", "emp_code": "NV101", "full_name": "Nguyễn A",
        "department_id": dept_id, "position": "Dev", "card_no": "", "schedule_id": sched_hc,
        "hire_date": "2025-01-01", "active": 1,
    })
    emp2 = db.save_employee({
        "enroll_id": "102", "emp_code": "NV102", "full_name": "Trần B (Ca đêm)",
        "department_id": dept_id, "position": "Ops", "card_no": "", "schedule_id": sched_dem,
        "hire_date": "2025-01-01", "active": 1,
    })

    # Ngày lễ 2026-12-11 (Thứ 6)
    db.save_holiday("2026-12-11", "Ngày Lễ Đặc Biệt", 1)
    # Nghỉ phép 2026-12-10 (Thứ 5) cho emp1
    db.save_leave_record({
        "employee_id": emp1, "start_date": "2026-12-10", "end_date": "2026-12-10",
        "leave_type": "P", "work_units": 1.0, "reason": "Phép năm",
    })

    # Tuần 2026-12-07 (Thứ 2) -> 2026-12-13 (Chủ Nhật)
    db.insert_attendance_logs([
        # T2 07/12: Đúng giờ + chống bấm đúp 07:56 -> 07:57 + tăng ca 1.5h (18:30)
        {"enroll_id": "101", "punch_time": "2026-12-07 07:56:00", "source": "LAN"},
        {"enroll_id": "101", "punch_time": "2026-12-07 07:57:10", "source": "LAN"},
        {"enroll_id": "101", "punch_time": "2026-12-07 18:30:00", "source": "LAN"},
        # T3 08/12: Đi trễ 15p (08:15) và về sớm 20p (16:40)
        {"enroll_id": "101", "punch_time": "2026-12-08 08:15:00", "source": "LAN"},
        {"enroll_id": "101", "punch_time": "2026-12-08 16:40:00", "source": "LAN"},
        # T4 09/12: Quên chấm ra (chỉ 1 lượt 08:01) -> THIEU
        {"enroll_id": "101", "punch_time": "2026-12-09 08:01:00", "source": "LAN"},
        # T7 12/12 (ngày nghỉ cuối tuần): Đi tăng ca 4h -> TC2
        {"enroll_id": "101", "punch_time": "2026-12-12 08:00:00", "source": "LAN"},
        {"enroll_id": "101", "punch_time": "2026-12-12 12:00:00", "source": "LAN"},
        # Ca đêm emp2: T2 07/12 vào 22:00 -> ra sáng T3 08/12 lúc 06:10 (không được tính nhầm vào T3!)
        {"enroll_id": "102", "punch_time": "2026-12-07 22:00:00", "source": "LAN"},
        {"enroll_id": "102", "punch_time": "2026-12-08 06:10:00", "source": "LAN"},
    ])

    calc = AttendanceCalculator(db)
    results = calc.calculate_range("2026-12-07", "2026-12-13", save_to_db=True)
    by_key = {(r["employee_id"], r["work_date"]): r for r in results}

    # T2 emp1: X, 0 trễ, 1.5h TC1
    r_mon = by_key[(emp1, "2026-12-07")]
    assert r_mon["symbol"] == "X"
    assert r_mon["late_minutes"] == 0
    assert r_mon["ot_weekday_hours"] == 1.5
    assert r_mon["work_units"] == 1.0

    # T3 emp1: trễ 15p, sớm 20p
    r_tue = by_key[(emp1, "2026-12-08")]
    assert r_tue["late_minutes"] == 15
    assert r_tue["early_minutes"] == 20

    # T4 emp1: THIEU
    assert by_key[(emp1, "2026-12-09")]["symbol"] == "THIEU"
    # T5 emp1: Phép P
    assert by_key[(emp1, "2026-12-10")]["symbol"] == "P"
    assert by_key[(emp1, "2026-12-10")]["work_units"] == 1.0
    # T6 emp1: Lễ L
    assert by_key[(emp1, "2026-12-11")]["symbol"] == "L"
    assert by_key[(emp1, "2026-12-11")]["work_units"] == 1.0
    # T7 emp1: Tăng ca cuối tuần TC2 = 4.0h
    assert by_key[(emp1, "2026-12-12")]["symbol"] == "TC2"
    assert by_key[(emp1, "2026-12-12")]["ot_weekend_hours"] == 4.0
    # CN emp1: CN
    assert by_key[(emp1, "2026-12-13")]["symbol"] == "CN"

    # Ca đêm emp2: T2 đủ công 8.17h, T3 vắng V (giờ ra 06:10 sáng T3 đã được ghép cho T2!)
    r_night = by_key[(emp2, "2026-12-07")]
    assert r_night["symbol"] == "X"
    assert r_night["in_time_1"] == "22:00"
    assert r_night["out_time_1"] == "06:10"
    assert by_key[(emp2, "2026-12-08")]["symbol"] == "V"

    # Kiểm tra tổng hợp & ma trận & xuất Excel 4 sheet
    summary = build_monthly_summary(results)
    assert len(summary) == 2
    dates, matrix = build_matrix_report(results, "2026-12-07", "2026-12-13")
    assert len(dates) == 7 and len(matrix) == 2

    xlsx_path = tmp_path / "report.xlsx"
    export_attendance_excel(
        dest_path=xlsx_path,
        company=db.get_company_info(),
        results=results,
        raw_logs=db.list_attendance_logs(start_date="2026-12-07", end_date="2026-12-13"),
        start_date="2026-12-07",
        end_date="2026-12-13",
    )
    assert xlsx_path.exists()
    wb = load_workbook(xlsx_path)
    assert wb.sheetnames == ["TongHopCong", "BangCongMaTran", "ChiTietCong", "DuLieuTho"]
    assert wb["TongHopCong"].max_row >= 9
    assert wb["ChiTietCong"].max_row >= 20
