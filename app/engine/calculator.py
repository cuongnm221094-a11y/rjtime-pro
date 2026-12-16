"""Bộ máy tính công chuẩn nghiệp vụ Việt Nam (tương đương Ronald Jack Pro).

Hỗ trợ:
- Ca hành chính (2 lần chấm), ca gãy (4 lần chấm), ca đêm qua ngày (overnight)
- Lịch trình theo thứ trong tuần hoặc Tự động chọn ca gần nhất (auto-detect shift)
- Chống chấm trùng liên tiếp trong vòng N phút
- Đi trễ, về sớm (có thời gian ân hạn), tăng ca TC1 (ngày thường), TC2 (cuối tuần), TC3 (ngày lễ)
- Nghỉ phép, công tác, nghỉ lễ, vắng mặt, cảnh báo thiếu giờ vào/ra (THIEU)
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time, timedelta
from typing import Any

from app.config import DUPLICATE_PUNCH_MINUTES, WEEKDAY_NAMES_VI
from app.database.db import Database

WEEKDAY_SHIFT_COLUMNS = (
    "mon_shift_id",
    "tue_shift_id",
    "wed_shift_id",
    "thu_shift_id",
    "fri_shift_id",
    "sat_shift_id",
    "sun_shift_id",
)


def _parse_hhmm(value: str, fallback: str = "00:00") -> time:
    txt = (value or fallback).strip()
    try:
        parts = txt.split(":")
        return time(int(parts[0]), int(parts[1]))
    except Exception:
        fb = fallback.split(":")
        return time(int(fb[0]), int(fb[1]))


def _dt_on(d: date, hhmm: str, fallback: str = "00:00") -> datetime:
    return datetime.combine(d, _parse_hhmm(hhmm, fallback))


def _dedupe_punches(punches: list[datetime], min_gap_minutes: int = DUPLICATE_PUNCH_MINUTES) -> list[datetime]:
    """Lọc bỏ các lượt chấm đúp liên tiếp trong vòng min_gap_minutes phút."""
    if not punches:
        return []
    ordered = sorted(punches)
    cleaned = [ordered[0]]
    for dt in ordered[1:]:
        if (dt - cleaned[-1]).total_seconds() >= min_gap_minutes * 60:
            cleaned.append(dt)
    return cleaned


def _overlap_minutes(a_start: datetime, a_end: datetime, b_start: datetime, b_end: datetime) -> float:
    latest_start = max(a_start, b_start)
    earliest_end = min(a_end, b_end)
    delta = (earliest_end - latest_start).total_seconds()
    return max(0.0, delta / 60.0)


class AttendanceCalculator:
    """Bộ máy tính công cho danh sách nhân viên trong khoảng ngày."""

    def __init__(self, db: Database, duplicate_gap_min: int = DUPLICATE_PUNCH_MINUTES) -> None:
        self.db = db
        self.duplicate_gap_min = duplicate_gap_min

    def calculate_range(
        self,
        start_date: str,
        end_date: str,
        department_id: int | None = None,
        employee_id: int | None = None,
        save_to_db: bool = True,
    ) -> list[dict[str, Any]]:
        d_start = datetime.strptime(start_date, "%Y-%m-%d").date()
        d_end = datetime.strptime(end_date, "%Y-%m-%d").date()
        if d_end < d_start:
            raise ValueError("Ngày kết thúc phải lớn hơn hoặc bằng ngày bắt đầu.")

        employees = self.db.list_employees(department_id=department_id, active_only=True)
        if employee_id is not None:
            employees = [e for e in employees if e["id"] == employee_id]

        shifts = {s["id"]: s for s in self.db.list_shifts()}
        all_shifts_list = list(shifts.values())
        schedules = {s["id"]: s for s in self.db.list_schedules()}
        holidays = {h["holiday_date"]: h for h in self.db.list_holidays()}
        leave_rows = self.db.list_leave_records(start_date, end_date)

        # Map nghỉ phép theo (employee_id, work_date)
        leave_map: dict[tuple[int, str], dict[str, Any]] = {}
        for lr in leave_rows:
            ld_start = datetime.strptime(lr["start_date"], "%Y-%m-%d").date()
            ld_end = datetime.strptime(lr["end_date"], "%Y-%m-%d").date()
            cur = max(ld_start, d_start)
            stop = min(ld_end, d_end)
            while cur <= stop:
                leave_map[(lr["employee_id"], cur.strftime("%Y-%m-%d"))] = lr
                cur += timedelta(days=1)

        # Lấy dư 1 ngày sau end_date để ghép giờ ra cho ca đêm (overnight)
        ext_end = (d_end + timedelta(days=1)).strftime("%Y-%m-%d")
        raw_logs = self.db.list_attendance_logs(start_date=start_date, end_date=ext_end, limit=200000)

        punches_by_enroll: dict[str, list[datetime]] = defaultdict(list)
        for log in raw_logs:
            try:
                dt = datetime.strptime(log["punch_time"], "%Y-%m-%d %H:%M:%S")
                punches_by_enroll[str(log["enroll_id"]).strip()].append(dt)
            except ValueError:
                continue

        # Lọc chống chấm trùng cho từng nhân viên
        for eid in list(punches_by_enroll.keys()):
            punches_by_enroll[eid] = _dedupe_punches(punches_by_enroll[eid], self.duplicate_gap_min)

        results: list[dict[str, Any]] = []
        for emp in employees:
            enroll_id = str(emp["enroll_id"]).strip()
            emp_punches = punches_by_enroll.get(enroll_id, [])
            consumed: set[datetime] = set()
            schedule = schedules.get(emp.get("schedule_id"))

            cur_day = d_start
            while cur_day <= d_end:
                row = self._calculate_employee_day(
                    emp=emp,
                    work_day=cur_day,
                    schedule=schedule,
                    shifts=shifts,
                    all_shifts=all_shifts_list,
                    holiday=holidays.get(cur_day.strftime("%Y-%m-%d")),
                    leave=leave_map.get((emp["id"], cur_day.strftime("%Y-%m-%d"))),
                    emp_punches=emp_punches,
                    consumed=consumed,
                )
                results.append(row)
                cur_day += timedelta(days=1)

        if save_to_db and results:
            self.db.save_attendance_results(results)

        return results

    def _pick_shift_for_day(
        self,
        work_day: date,
        schedule: dict[str, Any] | None,
        shifts: dict[int, dict[str, Any]],
        all_shifts: list[dict[str, Any]],
        day_punches: list[datetime],
    ) -> dict[str, Any] | None:
        if not schedule:
            return None

        col = WEEKDAY_SHIFT_COLUMNS[work_day.weekday()]
        assigned_shift_id = schedule.get(col)
        assigned_shift = shifts.get(assigned_shift_id) if assigned_shift_id else None

        # Nếu ngày đó theo lịch là ngày nghỉ (VD Chủ Nhật) -> không gán ca thường
        if assigned_shift is None:
            return None

        # Chế độ tự động nhận ca (dựa trên giờ chấm đầu tiên trong ngày)
        if schedule.get("auto_detect_shift") and day_punches and all_shifts:
            first_punch = day_punches[0]
            best_shift = assigned_shift
            best_diff = 10**9
            for sh in all_shifts:
                sh_start = _dt_on(work_day, sh["start_time"])
                diff = abs((first_punch - sh_start).total_seconds())
                # Ưu tiên ca nằm trong khung check-in của nó
                ci_start = _dt_on(work_day, sh.get("check_in_start") or "05:00")
                ci_end = _dt_on(work_day, sh.get("check_in_end") or "23:59")
                if ci_start <= first_punch <= ci_end and diff < best_diff:
                    best_diff = diff
                    best_shift = sh
            return best_shift

        return assigned_shift

    def _collect_shift_punches(
        self,
        work_day: date,
        shift: dict[str, Any] | None,
        emp_punches: list[datetime],
        consumed: set[datetime],
    ) -> list[datetime]:
        if shift and shift.get("is_overnight"):
            win_start = _dt_on(work_day, shift.get("check_in_start") or "18:00")
            win_end = _dt_on(work_day + timedelta(days=1), shift.get("check_out_end") or "11:00")
            matched = [p for p in emp_punches if p not in consumed and win_start <= p <= win_end]
            for p in matched:
                consumed.add(p)
            return matched

        day_start = datetime.combine(work_day, time(0, 0, 0))
        day_end = datetime.combine(work_day, time(23, 59, 59))
        matched = [p for p in emp_punches if p not in consumed and day_start <= p <= day_end]
        for p in matched:
            consumed.add(p)
        return matched

    def _calculate_employee_day(
        self,
        emp: dict[str, Any],
        work_day: date,
        schedule: dict[str, Any] | None,
        shifts: dict[int, dict[str, Any]],
        all_shifts: list[dict[str, Any]],
        holiday: dict[str, Any] | None,
        leave: dict[str, Any] | None,
        emp_punches: list[datetime],
        consumed: set[datetime],
    ) -> dict[str, Any]:
        d_str = work_day.strftime("%Y-%m-%d")
        # Lấy nhanh các lượt chấm trong ngày (chưa dùng) để hỗ trợ auto-detect shift
        raw_day_punches = [
            p
            for p in emp_punches
            if p not in consumed and p.date() == work_day
        ]

        shift = self._pick_shift_for_day(work_day, schedule, shifts, all_shifts, raw_day_punches)
        punches = self._collect_shift_punches(work_day, shift, emp_punches, consumed)

        base: dict[str, Any] = {
            "employee_id": emp["id"],
            "emp_code": emp.get("emp_code", ""),
            "enroll_id": emp.get("enroll_id", ""),
            "full_name": emp.get("full_name", ""),
            "department_name": emp.get("department_name", ""),
            "position": emp.get("position", ""),
            "work_date": d_str,
            "shift_id": shift["id"] if shift else None,
            "shift_code": shift["code"] if shift else "",
            "in_time_1": "",
            "out_time_1": "",
            "in_time_2": "",
            "out_time_2": "",
            "late_minutes": 0,
            "early_minutes": 0,
            "worked_hours": 0.0,
            "work_units": 0.0,
            "ot_weekday_hours": 0.0,
            "ot_weekend_hours": 0.0,
            "ot_holiday_hours": 0.0,
            "symbol": "",
            "note": "",
        }

        # 1. Ngày Lễ
        if holiday:
            paid = bool(holiday.get("paid", 1))
            base["work_units"] = 1.0 if paid else 0.0
            base["symbol"] = "L"
            base["note"] = holiday["name"]
            if len(punches) >= 2:
                in_dt, out_dt = punches[0], punches[-1]
                base["in_time_1"] = in_dt.strftime("%H:%M")
                base["out_time_1"] = out_dt.strftime("%H:%M")
                hrs = round(max(0.0, (out_dt - in_dt).total_seconds() / 3600.0), 2)
                base["worked_hours"] = hrs
                base["ot_holiday_hours"] = hrs
                base["symbol"] = "L+TC"
                base["note"] = f"{holiday['name']} (Đi làm tăng ca lễ)"
            elif len(punches) == 1:
                base["in_time_1"] = punches[0].strftime("%H:%M")
                base["note"] = f"{holiday['name']} (Thiếu lượt chấm ra)"
            return base

        # 2. Nghỉ phép / Công tác cả ngày (hoặc không chấm công)
        if leave and (float(leave.get("work_units", 0.0)) >= 1.0 or not punches):
            base["symbol"] = leave["leave_type"]
            base["work_units"] = float(leave.get("work_units", 0.0))
            base["note"] = leave.get("reason") or leave["leave_type"]
            return base

        # 3. Ngày nghỉ cuối tuần (lịch trình không có ca)
        if shift is None:
            if len(punches) >= 2:
                in_dt, out_dt = punches[0], punches[-1]
                hrs = round(max(0.0, (out_dt - in_dt).total_seconds() / 3600.0), 2)
                base["in_time_1"] = in_dt.strftime("%H:%M")
                base["out_time_1"] = out_dt.strftime("%H:%M")
                base["worked_hours"] = hrs
                base["ot_weekend_hours"] = hrs
                base["symbol"] = "TC2"
                base["note"] = "Tăng ca ngày nghỉ cuối tuần"
            elif len(punches) == 1:
                base["in_time_1"] = punches[0].strftime("%H:%M")
                base["symbol"] = "THIEU"
                base["note"] = "Chấm công ngày nghỉ nhưng thiếu giờ ra"
            else:
                base["symbol"] = "CN" if work_day.weekday() == 6 else "OFF"
                base["note"] = "Ngày nghỉ theo lịch"
            return base

        # 4. Ngày làm việc theo ca nhưng không có lượt chấm -> Vắng (V)
        if not punches:
            base["symbol"] = "V"
            base["note"] = "Vắng mặt không phép"
            return base

        # 5. Chỉ có 1 lượt chấm duy nhất -> Thiếu giờ vào/ra
        if len(punches) == 1:
            p = punches[0]
            sh_mid = _dt_on(work_day, shift["start_time"]) + timedelta(
                hours=float(shift.get("standard_hours") or 8.0) / 2.0
            )
            if p <= sh_mid:
                base["in_time_1"] = p.strftime("%H:%M")
                base["note"] = "Thiếu giờ ra - cần kiểm tra/bổ sung"
            else:
                base["out_time_1"] = p.strftime("%H:%M")
                base["note"] = "Thiếu giờ vào - cần kiểm tra/bổ sung"
            base["symbol"] = "THIEU"
            return base

        # 6. Đủ lượt chấm vào & ra
        sh_start = _dt_on(work_day, shift["start_time"])
        sh_end = _dt_on(
            work_day + timedelta(days=1) if shift.get("is_overnight") else work_day,
            shift["end_time"],
        )
        if sh_end <= sh_start:
            sh_end += timedelta(days=1)

        if shift.get("require_break_punches") and len(punches) >= 4:
            in1, out1, in2, out2 = punches[0], punches[1], punches[2], punches[-1]
            base["in_time_1"] = in1.strftime("%H:%M")
            base["out_time_1"] = out1.strftime("%H:%M")
            base["in_time_2"] = in2.strftime("%H:%M")
            base["out_time_2"] = out2.strftime("%H:%M")
            worked_min = max(0.0, (out1 - in1).total_seconds() / 60.0) + max(
                0.0, (out2 - in2).total_seconds() / 60.0
            )
            first_in, last_out = in1, out2
        else:
            first_in, last_out = punches[0], punches[-1]
            base["in_time_1"] = first_in.strftime("%H:%M")
            base["out_time_1"] = last_out.strftime("%H:%M")
            worked_min = max(0.0, (last_out - first_in).total_seconds() / 60.0)
            # Trừ thời gian nghỉ trưa nếu có cấu hình break_start & break_end
            b_start_str = (shift.get("break_start") or "").strip()
            b_end_str = (shift.get("break_end") or "").strip()
            if b_start_str and b_end_str:
                b_start = _dt_on(work_day, b_start_str)
                b_end = _dt_on(work_day, b_end_str)
                if b_end <= b_start:
                    b_end += timedelta(days=1)
                worked_min = max(0.0, worked_min - _overlap_minutes(first_in, last_out, b_start, b_end))

        # Tính đi trễ / về sớm (có ân hạn)
        late_grace = int(shift.get("late_grace_min") or 0)
        early_grace = int(shift.get("early_grace_min") or 0)
        raw_late = max(0, int((first_in - sh_start).total_seconds() // 60))
        raw_early = max(0, int((sh_end - last_out).total_seconds() // 60))

        late_min = raw_late if raw_late > late_grace else 0
        early_min = raw_early if raw_early > early_grace else 0

        # Tính tăng ca ngày thường (TC1)
        ot_after = int(shift.get("ot_after_min") or 30)
        raw_ot_min = max(0, int((last_out - sh_end).total_seconds() // 60))
        ot_weekday_hrs = round(raw_ot_min / 60.0, 2) if raw_ot_min >= ot_after else 0.0

        std_hours = float(shift.get("standard_hours") or 8.0)
        std_units = float(shift.get("standard_work_units") or 1.0)
        worked_hrs = round(worked_min / 60.0, 2)

        # Quy đổi ngày công theo chuẩn Ronald Jack Pro:
        # Đạt >= 75% giờ chuẩn -> đủ công ca; >= 35% -> nửa công ca; thấp hơn -> tỷ lệ thực tế
        ratio = (worked_hrs / std_hours) if std_hours > 0 else 1.0
        if ratio >= 0.75:
            work_units = std_units
            symbol = "X" if std_units >= 1.0 else "X/2"
        elif ratio >= 0.35:
            work_units = round(std_units * 0.5, 2)
            symbol = "X/2"
        else:
            work_units = round(std_units * max(0.0, ratio), 2)
            symbol = "X/2" if work_units > 0 else "V"

        notes = []
        if late_min > 0:
            notes.append(f"Trễ {late_min}p")
        if early_min > 0:
            notes.append(f"Sớm {early_min}p")
        if ot_weekday_hrs > 0:
            notes.append(f"TC {ot_weekday_hrs}h")

        # Kết hợp nếu nhân viên có đơn nghỉ phép nửa ngày (VD P/2)
        if leave and 0 < float(leave.get("work_units", 0.0)) < 1.0:
            work_units = min(1.0, round(work_units + float(leave["work_units"]), 2))
            symbol = f"{symbol}+{leave['leave_type']}"
            notes.append(leave.get("reason") or leave["leave_type"])

        base.update(
            {
                "late_minutes": late_min,
                "early_minutes": early_min,
                "worked_hours": worked_hrs,
                "work_units": work_units,
                "ot_weekday_hours": ot_weekday_hrs,
                "symbol": symbol,
                "note": "; ".join(notes),
            }
        )
        return base


def build_monthly_summary(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Tổng hợp bảng công tháng theo từng nhân viên."""
    grouped: dict[int, dict[str, Any]] = {}
    for r in results:
        eid = r["employee_id"]
        if eid not in grouped:
            grouped[eid] = {
                "employee_id": eid,
                "emp_code": r.get("emp_code", ""),
                "enroll_id": r.get("enroll_id", ""),
                "full_name": r.get("full_name", ""),
                "department_name": r.get("department_name", ""),
                "position": r.get("position", ""),
                "total_work_units": 0.0,
                "total_worked_hours": 0.0,
                "total_late_minutes": 0,
                "late_count": 0,
                "total_early_minutes": 0,
                "early_count": 0,
                "total_ot_weekday": 0.0,
                "total_ot_weekend": 0.0,
                "total_ot_holiday": 0.0,
                "leave_days": 0.0,
                "business_trip_days": 0.0,
                "holiday_days": 0.0,
                "absent_days": 0,
                "missing_punch_days": 0,
            }
        row = grouped[eid]
        row["total_work_units"] = round(row["total_work_units"] + float(r.get("work_units") or 0.0), 2)
        row["total_worked_hours"] = round(row["total_worked_hours"] + float(r.get("worked_hours") or 0.0), 2)
        late = int(r.get("late_minutes") or 0)
        early = int(r.get("early_minutes") or 0)
        row["total_late_minutes"] += late
        if late > 0:
            row["late_count"] += 1
        row["total_early_minutes"] += early
        if early > 0:
            row["early_count"] += 1
        row["total_ot_weekday"] = round(row["total_ot_weekday"] + float(r.get("ot_weekday_hours") or 0.0), 2)
        row["total_ot_weekend"] = round(row["total_ot_weekend"] + float(r.get("ot_weekend_hours") or 0.0), 2)
        row["total_ot_holiday"] = round(row["total_ot_holiday"] + float(r.get("ot_holiday_hours") or 0.0), 2)

        sym = str(r.get("symbol") or "").upper()
        if sym == "P":
            row["leave_days"] += 1.0
        elif "P/2" in sym:
            row["leave_days"] += 0.5
        elif sym == "CT":
            row["business_trip_days"] += 1.0
        elif sym.startswith("L"):
            row["holiday_days"] += 1.0
        elif sym == "V":
            row["absent_days"] += 1
        elif sym == "THIEU":
            row["missing_punch_days"] += 1

    return sorted(
        grouped.values(),
        key=lambda x: (x["department_name"], x["emp_code"]),
    )


def build_matrix_report(
    results: list[dict[str, Any]], start_date: str, end_date: str
) -> tuple[list[str], list[dict[str, Any]]]:
    """Tạo bảng chấm công ma trận theo ngày (mỗi ngày 1 cột giống mẫu bảng công Việt Nam)."""
    d_start = datetime.strptime(start_date, "%Y-%m-%d").date()
    d_end = datetime.strptime(end_date, "%Y-%m-%d").date()

    dates: list[str] = []
    cur = d_start
    while cur <= d_end:
        dates.append(cur.strftime("%Y-%m-%d"))
        cur += timedelta(days=1)

    rows_by_emp: dict[int, dict[str, Any]] = {}
    for r in results:
        eid = r["employee_id"]
        if eid not in rows_by_emp:
            rows_by_emp[eid] = {
                "employee_id": eid,
                "emp_code": r.get("emp_code", ""),
                "full_name": r.get("full_name", ""),
                "department_name": r.get("department_name", ""),
                "days": {},
                "total_work_units": 0.0,
                "total_ot_hours": 0.0,
            }
        entry = rows_by_emp[eid]
        entry["days"][r["work_date"]] = r.get("symbol", "")
        entry["total_work_units"] = round(entry["total_work_units"] + float(r.get("work_units") or 0.0), 2)
        entry["total_ot_hours"] = round(
            entry["total_ot_hours"]
            + float(r.get("ot_weekday_hours") or 0.0)
            + float(r.get("ot_weekend_hours") or 0.0)
            + float(r.get("ot_holiday_hours") or 0.0),
            2,
        )

    matrix_rows = sorted(rows_by_emp.values(), key=lambda x: (x["department_name"], x["emp_code"]))
    return dates, matrix_rows


def weekday_vi(date_str: str) -> str:
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d")
        return WEEKDAY_NAMES_VI.get(dt.weekday(), "")
    except ValueError:
        return ""
