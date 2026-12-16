"""Xuất báo cáo chấm công Excel (.xlsx) 4 sheet chuẩn mẫu Ronald Jack Pro."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app.engine.calculator import build_matrix_report, build_monthly_summary, weekday_vi

# Bảng màu chuẩn báo cáo văn phòng Việt Nam
NAVY_FILL = PatternFill("solid", fgColor="1E3A5F")
SUBHEADER_FILL = PatternFill("solid", fgColor="D9E6F2")
ZEBRA_FILL = PatternFill("solid", fgColor="F7FAFC")
TOTAL_FILL = PatternFill("solid", fgColor="EBF4FF")

RED_FILL = PatternFill("solid", fgColor="FEE2E2")
AMBER_FILL = PatternFill("solid", fgColor="FEF3C7")
GREEN_FILL = PatternFill("solid", fgColor="DCFCE7")
BLUE_FILL = PatternFill("solid", fgColor="DBEAFE")
WEEKEND_FILL = PatternFill("solid", fgColor="F1F5F9")

THIN_SIDE = Side(style="thin", color="CBD5E1")
GRID_BORDER = Border(left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=THIN_SIDE)

FONT_TITLE = Font(name="Calibri", size=14, bold=True, color="1E3A5F")
FONT_COMPANY = Font(name="Calibri", size=11, bold=True, color="0F172A")
FONT_SUB = Font(name="Calibri", size=10, italic=True, color="475569")
FONT_HEADER = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
FONT_BODY = Font(name="Calibri", size=10, color="0F172A")
FONT_BOLD = Font(name="Calibri", size=10, bold=True, color="0F172A")
FONT_RED = Font(name="Calibri", size=10, bold=True, color="B91C1C")
FONT_AMBER = Font(name="Calibri", size=10, bold=True, color="B45309")
FONT_BLUE = Font(name="Calibri", size=10, bold=True, color="1D4ED8")


def _write_report_banner(
    ws,
    company: dict[str, Any],
    title: str,
    start_date: str,
    end_date: str,
    col_count: int,
) -> int:
    last_col = get_column_letter(max(col_count, 6))
    ws.merge_cells(f"A1:{last_col}1")
    ws["A1"] = (company.get("name") or "CÔNG TY TNHH CÔNG NGHỆ VIỆT NAM").upper()
    ws["A1"].font = FONT_COMPANY

    ws.merge_cells(f"A2:{last_col}2")
    ws["A2"] = f"Địa chỉ: {company.get('address', '')}  |  ĐT: {company.get('phone', '')}"
    ws["A2"].font = FONT_SUB

    ws.merge_cells(f"A4:{last_col}4")
    ws["A4"] = title.upper()
    ws["A4"].font = FONT_TITLE
    ws["A4"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[4].height = 24

    ws.merge_cells(f"A5:{last_col}5")
    ws["A5"] = f"Từ ngày: {start_date}  đến ngày: {end_date}   (Xuất lúc: {datetime.now().strftime('%d/%m/%Y %H:%M')})"
    ws["A5"].font = FONT_SUB
    ws["A5"].alignment = Alignment(horizontal="center", vertical="center")
    return 7


def _style_header_row(ws, row_idx: int, headers: list[str]) -> None:
    ws.row_dimensions[row_idx].height = 28
    for c_idx, text in enumerate(headers, start=1):
        cell = ws.cell(row=row_idx, column=c_idx, value=text)
        cell.font = FONT_HEADER
        cell.fill = NAVY_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = GRID_BORDER


def _auto_fit_columns(ws, min_width: int = 8, max_width: int = 32, fixed_widths: dict[int, float] | None = None) -> None:
    fixed = fixed_widths or {}
    for col_idx in range(1, ws.max_column + 1):
        letter = get_column_letter(col_idx)
        if col_idx in fixed:
            ws.column_dimensions[letter].width = fixed[col_idx]
            continue
        best = min_width
        for row_idx in range(7, ws.max_row + 1):
            val = ws.cell(row=row_idx, column=col_idx).value
            if val is not None:
                best = max(best, min(max_width, len(str(val)) + 3))
        ws.column_dimensions[letter].width = best


def export_attendance_excel(
    dest_path: str | Path,
    company: dict[str, Any],
    results: list[dict[str, Any]],
    raw_logs: list[dict[str, Any]],
    start_date: str,
    end_date: str,
) -> Path:
    """Xuất file Excel gồm 4 sheet chuẩn Ronald Jack Pro."""
    target = Path(dest_path)
    target.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()

    # ==================================================================
    # SHEET 1: TỔNG HỢP CÔNG THÁNG
    # ==================================================================
    ws_sum = wb.active
    ws_sum.title = "TongHopCong"
    summary_rows = build_monthly_summary(results)
    sum_headers = [
        "STT", "Mã NV", "Họ và tên", "Phòng ban", "Chức vụ",
        "Tổng công", "Giờ làm", "Trễ (phút)", "Lần trễ",
        "Sớm (phút)", "Lần sớm", "TC1 (150%)", "TC2 (200%)", "TC3 (300%)",
        "Phép (P)", "Công tác", "Ngày lễ", "Vắng (V)", "Thiếu chấm",
    ]
    h_row = _write_report_banner(ws_sum, company, "BẢNG TỔNG HỢP CHẤM CÔNG", start_date, end_date, len(sum_headers))
    _style_header_row(ws_sum, h_row, sum_headers)

    r_idx = h_row + 1
    for i, item in enumerate(summary_rows, start=1):
        vals = [
            i, item["emp_code"], item["full_name"], item["department_name"], item["position"],
            item["total_work_units"], item["total_worked_hours"], item["total_late_minutes"],
            item["late_count"], item["total_early_minutes"], item["early_count"],
            item["total_ot_weekday"], item["total_ot_weekend"], item["total_ot_holiday"],
            item["leave_days"], item["business_trip_days"], item["holiday_days"],
            item["absent_days"], item["missing_punch_days"],
        ]
        fill = ZEBRA_FILL if i % 2 == 0 else None
        for c_idx, val in enumerate(vals, start=1):
            cell = ws_sum.cell(row=r_idx, column=c_idx, value=val)
            cell.font = FONT_BODY
            cell.border = GRID_BORDER
            if fill:
                cell.fill = fill
            if c_idx in (3, 4, 5):
                cell.alignment = Alignment(horizontal="left", vertical="center")
            else:
                cell.alignment = Alignment(horizontal="center", vertical="center")
            if c_idx == 18 and int(val or 0) > 0:
                cell.fill = RED_FILL
                cell.font = FONT_RED
            if c_idx == 19 and int(val or 0) > 0:
                cell.fill = AMBER_FILL
                cell.font = FONT_AMBER
        r_idx += 1

    # Dòng tổng cộng
    if summary_rows:
        ws_sum.cell(row=r_idx, column=1, value="").border = GRID_BORDER
        ws_sum.merge_cells(f"A{r_idx}:E{r_idx}")
        ws_sum.cell(row=r_idx, column=1, value="TỔNG CỘNG").alignment = Alignment(horizontal="center")
        for c_idx in range(1, len(sum_headers) + 1):
            cell = ws_sum.cell(row=r_idx, column=c_idx)
            cell.font = FONT_BOLD
            cell.fill = TOTAL_FILL
            cell.border = GRID_BORDER
            if c_idx >= 6:
                col_ltr = get_column_letter(c_idx)
                cell.value = f"=SUM({col_ltr}{h_row + 1}:{col_ltr}{r_idx - 1})"
                cell.alignment = Alignment(horizontal="center", vertical="center")
        r_idx += 2

    # Khu vực chữ ký
    ws_sum.cell(row=r_idx, column=2, value="Người lập biểu").font = FONT_BOLD
    ws_sum.cell(row=r_idx, column=8, value="Phòng Hành Chính - Nhân Sự").font = FONT_BOLD
    ws_sum.cell(row=r_idx, column=15, value="Giám đốc phê duyệt").font = FONT_BOLD
    ws_sum.freeze_panes = f"D{h_row + 1}"
    _auto_fit_columns(ws_sum, fixed_widths={1: 6, 2: 11, 3: 24, 4: 24, 5: 18})

    # ==================================================================
    # SHEET 2: BẢNG CÔNG MA TRẬN THEO NGÀY (1..31)
    # ==================================================================
    ws_mat = wb.create_sheet("BangCongMaTran")
    dates, matrix_rows = build_matrix_report(results, start_date, end_date)
    mat_headers = ["STT", "Mã NV", "Họ và tên", "Phòng ban"]
    for d in dates:
        day_num = d.split("-")[2]
        wd_short = weekday_vi(d).replace("Thứ ", "T").replace("Chủ nhật", "CN")
        mat_headers.append(f"{day_num}\n{wd_short}")
    mat_headers.extend(["Tổng công", "Tổng TC (h)"])

    m_row = _write_report_banner(ws_mat, company, "BẢNG CHẤM CÔNG THEO NGÀY (MA TRẬN)", start_date, end_date, len(mat_headers))
    _style_header_row(ws_mat, m_row, mat_headers)
    ws_mat.row_dimensions[m_row].height = 30

    cur_r = m_row + 1
    for i, item in enumerate(matrix_rows, start=1):
        ws_mat.cell(row=cur_r, column=1, value=i)
        ws_mat.cell(row=cur_r, column=2, value=item["emp_code"])
        ws_mat.cell(row=cur_r, column=3, value=item["full_name"])
        ws_mat.cell(row=cur_r, column=4, value=item["department_name"])

        for c in range(1, 5):
            cell = ws_mat.cell(row=cur_r, column=c)
            cell.font = FONT_BODY
            cell.border = GRID_BORDER
            cell.alignment = Alignment(horizontal="left" if c >= 3 else "center", vertical="center")

        for d_idx, d in enumerate(dates, start=5):
            sym = item["days"].get(d, "")
            cell = ws_mat.cell(row=cur_r, column=d_idx, value=sym)
            cell.font = FONT_BODY
            cell.border = GRID_BORDER
            cell.alignment = Alignment(horizontal="center", vertical="center")
            if sym == "V":
                cell.fill = RED_FILL
                cell.font = FONT_RED
            elif sym == "THIEU":
                cell.fill = AMBER_FILL
                cell.font = FONT_AMBER
            elif sym in ("P", "P/2", "CT"):
                cell.fill = BLUE_FILL
                cell.font = FONT_BLUE
            elif sym.startswith("L") or sym == "TC2":
                cell.fill = GREEN_FILL
            elif sym in ("CN", "OFF"):
                cell.fill = WEEKEND_FILL

        tot_c = 5 + len(dates)
        c_u = ws_mat.cell(row=cur_r, column=tot_c, value=item["total_work_units"])
        c_o = ws_mat.cell(row=cur_r, column=tot_c + 1, value=item["total_ot_hours"])
        for cell in (c_u, c_o):
            cell.font = FONT_BOLD
            cell.fill = TOTAL_FILL
            cell.border = GRID_BORDER
            cell.alignment = Alignment(horizontal="center", vertical="center")
        cur_r += 1

    # Chú thích ký hiệu dưới bảng ma trận
    cur_r += 1
    ws_mat.cell(
        row=cur_r,
        column=1,
        value="Ký hiệu: X = Đủ công | X/2 = Nửa công | P = Phép năm | CT = Công tác | L = Nghỉ lễ | TC2 = Tăng ca cuối tuần | V = Vắng | THIEU = Thiếu lượt chấm | CN/OFF = Ngày nghỉ",
    ).font = FONT_SUB

    ws_mat.freeze_panes = f"E{m_row + 1}"
    fixed_mat = {1: 5, 2: 10, 3: 22, 4: 20}
    for d_idx in range(5, 5 + len(dates)):
        fixed_mat[d_idx] = 6.2
    fixed_mat[5 + len(dates)] = 11
    fixed_mat[6 + len(dates)] = 12
    _auto_fit_columns(ws_mat, fixed_widths=fixed_mat)

    # ==================================================================
    # SHEET 3: CHI TIẾT CHẤM CÔNG HÀNG NGÀY
    # ==================================================================
    ws_det = wb.create_sheet("ChiTietCong")
    det_headers = [
        "Ngày", "Thứ", "Mã NV", "Họ và tên", "Phòng ban", "Ca",
        "Vào 1", "Ra 1", "Vào 2", "Ra 2", "Trễ (p)", "Sớm (p)",
        "Giờ làm", "Ngày công", "TC1", "TC2", "TC3", "Ký hiệu", "Ghi chú",
    ]
    d_row = _write_report_banner(ws_det, company, "BẢNG CHI TIẾT CHẤM CÔNG", start_date, end_date, len(det_headers))
    _style_header_row(ws_det, d_row, det_headers)

    cur_r = d_row + 1
    for idx, r in enumerate(results, start=1):
        vals = [
            r["work_date"], weekday_vi(r["work_date"]), r.get("emp_code", ""), r.get("full_name", ""),
            r.get("department_name", ""), r.get("shift_code", ""),
            r.get("in_time_1", ""), r.get("out_time_1", ""), r.get("in_time_2", ""), r.get("out_time_2", ""),
            r.get("late_minutes", 0), r.get("early_minutes", 0),
            r.get("worked_hours", 0.0), r.get("work_units", 0.0),
            r.get("ot_weekday_hours", 0.0), r.get("ot_weekend_hours", 0.0), r.get("ot_holiday_hours", 0.0),
            r.get("symbol", ""), r.get("note", ""),
        ]
        sym = str(r.get("symbol") or "")
        for c_idx, val in enumerate(vals, start=1):
            cell = ws_det.cell(row=cur_r, column=c_idx, value=val)
            cell.font = FONT_BODY
            cell.border = GRID_BORDER
            cell.alignment = Alignment(
                horizontal="left" if c_idx in (4, 5, 19) else "center", vertical="center"
            )
            if sym == "V":
                cell.fill = RED_FILL
            elif sym == "THIEU":
                cell.fill = AMBER_FILL
            elif idx % 2 == 0:
                cell.fill = ZEBRA_FILL
        cur_r += 1

    ws_det.freeze_panes = f"E{d_row + 1}"
    _auto_fit_columns(ws_det, fixed_widths={1: 12, 2: 9, 3: 10, 4: 22, 5: 22, 19: 28})

    # ==================================================================
    # SHEET 4: DỮ LIỆU CHẤM CÔNG THÔ (RAW LOGS)
    # ==================================================================
    ws_raw = wb.create_sheet("DuLieuTho")
    raw_headers = ["STT", "Mã chấm công", "Mã NV", "Họ và tên", "Phòng ban", "Thời gian chấm", "Nguồn", "Thiết bị", "Ghi chú"]
    rw_row = _write_report_banner(ws_raw, company, "DỮ LIỆU GIỜ CHẤM CÔNG GỐC", start_date, end_date, len(raw_headers))
    _style_header_row(ws_raw, rw_row, raw_headers)

    cur_r = rw_row + 1
    for i, log in enumerate(raw_logs, start=1):
        vals = [
            i, log.get("enroll_id", ""), log.get("emp_code", ""), log.get("full_name", ""),
            log.get("department_name", ""), log.get("punch_time", ""), log.get("source", ""),
            log.get("device_name", ""), log.get("note", ""),
        ]
        for c_idx, val in enumerate(vals, start=1):
            cell = ws_raw.cell(row=cur_r, column=c_idx, value=val)
            cell.font = FONT_BODY
            cell.border = GRID_BORDER
            cell.alignment = Alignment(
                horizontal="left" if c_idx in (4, 5, 8, 9) else "center", vertical="center"
            )
        cur_r += 1

    ws_raw.freeze_panes = f"A{rw_row + 1}"
    _auto_fit_columns(ws_raw)

    wb.save(str(target))
    return target
