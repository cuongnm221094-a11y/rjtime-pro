"""Khởi tạo dữ liệu mẫu chuẩn doanh nghiệp Việt Nam để người dùng trải nghiệm ngay."""

from __future__ import annotations

import random
from datetime import date, datetime, timedelta

from .db import Database


def seed_demo_data(db: Database, force: bool = False) -> bool:
    """Nạp dữ liệu mẫu nếu CSDL còn trống (hoặc khi force=True). Trả về True nếu đã nạp."""
    if not force and db.list_departments():
        return False

    # 1. Thông tin công ty
    db.update_company_info(
        name="CÔNG TY TNHH CÔNG NGHỆ & GIẢI PHÁP VIỆT NAM",
        address="Tầng 8, Tòa nhà VietTech, 215 Điện Biên Phủ, TP. Hồ Chí Minh",
        phone="028 3899 6868",
        tax_code="0316888999",
    )

    # 2. Phòng ban (dạng cây chuẩn Ronald Jack Pro)
    dept_bgd = db.save_department("BGD", "Ban Giám Đốc", None)
    dept_hcns = db.save_department("HCNS", "Phòng Hành Chính - Nhân Sự", dept_bgd)
    dept_kd = db.save_department("KD", "Phòng Kinh Doanh", dept_bgd)
    dept_kt = db.save_department("KT", "Phòng Kỹ Thuật - IT", dept_bgd)
    dept_sx = db.save_department("SX", "Xưởng Sản Xuất", dept_bgd)

    # 3. Ca làm việc chuẩn (Hành chính, Sáng Thứ 7, Ca gãy, Ca đêm qua ngày)
    shift_hc = db.save_shift(
        {
            "code": "HC",
            "name": "Ca Hành Chính (08:00 - 17:00)",
            "start_time": "08:00",
            "end_time": "17:00",
            "break_start": "12:00",
            "break_end": "13:00",
            "is_overnight": 0,
            "require_break_punches": 0,
            "check_in_start": "06:00",
            "check_in_end": "11:30",
            "check_out_start": "13:30",
            "check_out_end": "23:30",
            "late_grace_min": 5,
            "early_grace_min": 5,
            "ot_after_min": 30,
            "standard_work_units": 1.0,
            "standard_hours": 8.0,
        }
    )
    shift_t7 = db.save_shift(
        {
            "code": "T7S",
            "name": "Ca Sáng Thứ 7 (08:00 - 12:00)",
            "start_time": "08:00",
            "end_time": "12:00",
            "break_start": "",
            "break_end": "",
            "is_overnight": 0,
            "require_break_punches": 0,
            "check_in_start": "06:30",
            "check_in_end": "10:00",
            "check_out_start": "10:30",
            "check_out_end": "16:00",
            "late_grace_min": 5,
            "early_grace_min": 5,
            "ot_after_min": 30,
            "standard_work_units": 0.5,
            "standard_hours": 4.0,
        }
    )
    shift_cg = db.save_shift(
        {
            "code": "CG",
            "name": "Ca Gãy 4 Lần Chấm (08:00-12:00 / 13:30-17:30)",
            "start_time": "08:00",
            "end_time": "17:30",
            "break_start": "12:00",
            "break_end": "13:30",
            "is_overnight": 0,
            "require_break_punches": 1,
            "check_in_start": "06:30",
            "check_in_end": "11:00",
            "check_out_start": "14:00",
            "check_out_end": "22:00",
            "late_grace_min": 5,
            "early_grace_min": 5,
            "ot_after_min": 30,
            "standard_work_units": 1.0,
            "standard_hours": 8.0,
        }
    )
    shift_dem = db.save_shift(
        {
            "code": "CA3",
            "name": "Ca Đêm Qua Ngày (22:00 - 06:00)",
            "start_time": "22:00",
            "end_time": "06:00",
            "break_start": "",
            "break_end": "",
            "is_overnight": 1,
            "require_break_punches": 0,
            "check_in_start": "20:00",
            "check_in_end": "23:59",
            "check_out_start": "04:00",
            "check_out_end": "10:00",
            "late_grace_min": 5,
            "early_grace_min": 5,
            "ot_after_min": 30,
            "standard_work_units": 1.0,
            "standard_hours": 8.0,
        }
    )

    # 4. Lịch trình làm việc
    sched_hc = db.save_schedule(
        {
            "name": "Lịch Hành Chính (T2-T6, Sáng T7)",
            "description": "Khối văn phòng làm việc Thứ 2 - Thứ 6 và sáng Thứ 7",
            "auto_detect_shift": 0,
            "mon_shift_id": shift_hc,
            "tue_shift_id": shift_hc,
            "wed_shift_id": shift_hc,
            "thu_shift_id": shift_hc,
            "fri_shift_id": shift_hc,
            "sat_shift_id": shift_t7,
            "sun_shift_id": None,
        }
    )
    sched_sx = db.save_schedule(
        {
            "name": "Lịch Xưởng Sản Xuất (Tự động nhận ca)",
            "description": "Tự động khớp Ca Hành Chính / Ca Đêm theo giờ chấm vào",
            "auto_detect_shift": 1,
            "mon_shift_id": shift_hc,
            "tue_shift_id": shift_hc,
            "wed_shift_id": shift_hc,
            "thu_shift_id": shift_hc,
            "fri_shift_id": shift_hc,
            "sat_shift_id": shift_hc,
            "sun_shift_id": None,
        }
    )
    sched_cg = db.save_schedule(
        {
            "name": "Lịch Ca Gãy (4 lần chấm/ngày)",
            "description": "Áp dụng cho nhân viên chấm 4 lần (vào/ra sáng & vào/ra chiều)",
            "auto_detect_shift": 0,
            "mon_shift_id": shift_cg,
            "tue_shift_id": shift_cg,
            "wed_shift_id": shift_cg,
            "thu_shift_id": shift_cg,
            "fri_shift_id": shift_cg,
            "sat_shift_id": shift_t7,
            "sun_shift_id": None,
        }
    )

    # 5. Máy chấm công (LAN thật, ADMS Push, và Máy Giả Lập sẵn sàng test)
    dev_sim = db.save_device(
        {
            "name": "MCC Cổng Chính - Ronald Jack X628C (Giả lập)",
            "ip_address": "192.168.1.201",
            "port": 4370,
            "comm_key": 0,
            "serial_number": "RJX628C20260001",
            "connection_mode": "SIMULATOR",
            "location": "Sảnh tầng 1 - Văn phòng chính",
            "firmware_version": "Ver 6.60 (Simulator)",
            "user_count": 10,
            "log_count": 0,
            "last_sync": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "status": "Online (Giả lập)",
        }
    )
    db.save_device(
        {
            "name": "MCC Khuôn Mặt - Ronald Jack RJ1300 (LAN)",
            "ip_address": "192.168.1.202",
            "port": 4370,
            "comm_key": 0,
            "serial_number": "RJ1300AI20260002",
            "connection_mode": "LAN",
            "location": "Cửa Xưởng Sản Xuất",
            "status": "Chưa kết nối",
        }
    )
    db.save_device(
        {
            "name": "MCC Chi Nhánh Hà Nội - RJ800 Wifi (ADMS)",
            "ip_address": "10.10.2.15",
            "port": 4370,
            "comm_key": 0,
            "serial_number": "RJ800WIFI2026003",
            "connection_mode": "ADMS",
            "location": "Chi nhánh Hà Nội (Đẩy tự động ADMS)",
            "status": "Chờ tín hiệu ADMS",
        }
    )

    # 6. Danh sách nhân viên mẫu
    employees_seed = [
        ("1001", "NV001", "Nguyễn Văn Minh", dept_bgd, "Giám Đốc", "00102938", sched_hc),
        ("1002", "NV002", "Trần Thị Thu Hương", dept_hcns, "Trưởng phòng HCNS", "00102939", sched_hc),
        ("1003", "NV003", "Lê Hoàng Nam", dept_kt, "Trưởng phòng IT", "00102940", sched_hc),
        ("1004", "NV004", "Phạm Minh Tuấn", dept_kt, "Kỹ sư Phần mềm", "00102941", sched_hc),
        ("1005", "NV005", "Võ Thị Mai Anh", dept_kd, "Chuyên viên Kinh doanh", "00102942", sched_cg),
        ("1006", "NV006", "Đặng Quốc Bảo", dept_kd, "Nhân viên Kinh doanh", "00102943", sched_hc),
        ("1007", "NV007", "Bùi Thanh Thảo", dept_hcns, "Kế toán Tổng hợp", "00102944", sched_hc),
        ("1008", "NV008", "Hoàng Đức Thắng", dept_sx, "Tổ trưởng Sản xuất", "00102945", sched_sx),
        ("1009", "NV009", "Ngô Thị Ngọc Lan", dept_sx, "Công nhân Vận hành", "00102946", sched_sx),
        ("1010", "NV010", "Đỗ Văn Hùng", dept_sx, "Bảo vệ Ca đêm", "00102947", sched_sx),
    ]
    emp_ids: dict[str, int] = {}
    for enroll_id, emp_code, full_name, dept_id, pos, card_no, sched_id in employees_seed:
        eid = db.save_employee(
            {
                "enroll_id": enroll_id,
                "emp_code": emp_code,
                "full_name": full_name,
                "department_id": dept_id,
                "position": pos,
                "card_no": card_no,
                "schedule_id": sched_id,
                "hire_date": "2024-01-15",
                "active": 1,
                "needs_device_sync": 0,
            }
        )
        emp_ids[enroll_id] = eid

    # 7. Ngày lễ Việt Nam trong năm hiện tại
    year = date.today().year
    holidays = [
        (f"{year}-01-01", "Tết Dương lịch", 1),
        (f"{year}-04-30", "Ngày Giải phóng miền Nam 30/4", 1),
        (f"{year}-05-01", "Ngày Quốc tế Lao động 1/5", 1),
        (f"{year}-09-02", "Ngày Quốc khánh 2/9", 1),
    ]
    for h_date, h_name, paid in holidays:
        try:
            db.save_holiday(h_date, h_name, paid)
        except Exception:
            pass

    # 8. Khai báo nghỉ phép / công tác mẫu trong tháng hiện tại
    today = date.today()
    month_start = today.replace(day=1)
    sample_leave_day = min(today, month_start + timedelta(days=4))
    sample_ct_day = min(today, month_start + timedelta(days=7))
    db.save_leave_record(
        {
            "employee_id": emp_ids["1006"],
            "start_date": sample_leave_day.strftime("%Y-%m-%d"),
            "end_date": sample_leave_day.strftime("%Y-%m-%d"),
            "leave_type": "P",
            "work_units": 1.0,
            "reason": "Nghỉ phép năm giải quyết việc gia đình",
        }
    )
    db.save_leave_record(
        {
            "employee_id": emp_ids["1003"],
            "start_date": sample_ct_day.strftime("%Y-%m-%d"),
            "end_date": sample_ct_day.strftime("%Y-%m-%d"),
            "leave_type": "CT",
            "work_units": 1.0,
            "reason": "Công tác triển khai hệ thống cho khách hàng",
        }
    )

    # 9. Sinh dữ liệu chấm công mẫu từ đầu tháng đến hôm nay (bao gồm đúng giờ, đi trễ, về sớm, tăng ca, ca gãy, ca đêm)
    rng = random.Random(2026)
    logs = []
    cur_day = month_start
    while cur_day <= today:
        wd = cur_day.weekday()
        d_str = cur_day.strftime("%Y-%m-%d")

        for enroll_id, _, _, _, _, _, sched_id in employees_seed:
            # Nghỉ Chủ Nhật (trừ một số lần tăng ca cuối tuần cho NV 1008)
            if wd == 6:
                if enroll_id == "1008" and cur_day.day <= 10:
                    logs.append(_make_log(enroll_id, f"{d_str} 08:02:11", dev_sim, 1, 0))
                    logs.append(_make_log(enroll_id, f"{d_str} 12:05:30", dev_sim, 1, 1))
                continue

            # NV 1006 nghỉ phép ngày sample_leave_day
            if enroll_id == "1006" and cur_day == sample_leave_day:
                continue

            # NV 1003 công tác ngày sample_ct_day
            if enroll_id == "1003" and cur_day == sample_ct_day:
                continue

            # NV 1009 vắng 1 ngày ngẫu nhiên để minh họa cảnh báo vắng
            if enroll_id == "1009" and cur_day.day == min(today.day, 3):
                continue

            # NV 1010 làm ca đêm (22:00 -> 06:00 hôm sau)
            if enroll_id == "1010":
                if wd < 5:
                    in_min = rng.choice([55, 58, 0, 2, 12])  # đôi lúc trễ 12 phút
                    in_hour = 21 if in_min >= 50 else 22
                    logs.append(
                        _make_log(enroll_id, f"{d_str} {in_hour:02d}:{in_min:02d}:15", dev_sim, 15, 0)
                    )
                    next_day = (cur_day + timedelta(days=1)).strftime("%Y-%m-%d")
                    out_min = rng.choice([1, 5, 10, 45])
                    logs.append(
                        _make_log(enroll_id, f"{next_day} 06:{out_min:02d}:40", dev_sim, 15, 1)
                    )
                continue

            # Thứ 7 sáng (08:00 - 12:00) cho khối hành chính & ca gãy
            if wd == 5 and sched_id in (sched_hc, sched_cg):
                in_m = rng.choice([52, 56, 59, 3, 14])
                in_h = 7 if in_m >= 50 else 8
                logs.append(_make_log(enroll_id, f"{d_str} {in_h:02d}:{in_m:02d}:10", dev_sim, 1, 0))
                if cur_day < today or datetime.now().hour >= 12:
                    out_m = rng.choice([0, 4, 8, 15])
                    logs.append(_make_log(enroll_id, f"{d_str} 12:{out_m:02d}:22", dev_sim, 1, 1))
                continue

            # Ca gãy 4 lần chấm (NV 1005)
            if sched_id == sched_cg:
                logs.append(_make_log(enroll_id, f"{d_str} 07:56:12", dev_sim, 1, 0))
                logs.append(_make_log(enroll_id, f"{d_str} 12:03:05", dev_sim, 1, 2))
                logs.append(_make_log(enroll_id, f"{d_str} 13:27:44", dev_sim, 1, 3))
                logs.append(_make_log(enroll_id, f"{d_str} 17:34:19", dev_sim, 1, 1))
                continue

            # Ca hành chính chuẩn (08:00 - 17:00)
            late_roll = rng.random()
            if late_roll < 0.18:
                # Đi trễ 10-25 phút
                in_h, in_m = 8, rng.randint(10, 25)
            else:
                in_m = rng.randint(45, 59)
                in_h = 7
            logs.append(_make_log(enroll_id, f"{d_str} {in_h:02d}:{in_m:02d}:{rng.randint(0,59):02d}", dev_sim, 1, 0))

            # NV 1004 quên chấm ra 1 hôm để minh họa cảnh báo "Thiếu giờ ra"
            if enroll_id == "1004" and cur_day.day == min(today.day, 5):
                continue

            # Giờ ra: bình thường / về sớm / tăng ca
            ot_roll = rng.random()
            if ot_roll < 0.20:
                # Tăng ca 1-2 tiếng (18:10 - 19:20)
                out_h = rng.choice([18, 19])
                out_m = rng.randint(5, 35)
            elif ot_roll < 0.30:
                # Về sớm 10-20 phút
                out_h, out_m = 16, rng.randint(40, 50)
            else:
                out_h, out_m = 17, rng.randint(1, 18)

            logs.append(_make_log(enroll_id, f"{d_str} {out_h:02d}:{out_m:02d}:{rng.randint(0,59):02d}", dev_sim, 1, 1))

        cur_day += timedelta(days=1)

    inserted, _ = db.insert_attendance_logs(logs)
    db.update_device_runtime_status(dev_sim, "Online (Giả lập)", log_count=inserted, update_sync_time=True)
    return True


def _make_log(enroll_id: str, punch_time: str, device_id: int, verify_mode: int, punch_state: int) -> dict:
    return {
        "enroll_id": enroll_id,
        "punch_time": punch_time,
        "device_id": device_id,
        "device_sn": "RJX628C20260001",
        "verify_mode": verify_mode,
        "punch_state": punch_state,
        "work_code": "0",
        "source": "SIMULATOR",
        "note": "Dữ liệu mẫu khởi tạo",
    }
