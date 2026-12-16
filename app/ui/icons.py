"""Bộ biểu tượng vector sắc nét (32x32) phong cách Office/Ronald Jack Pro vẽ bằng QPainter.

Không phụ thuộc file ảnh ngoài nên đóng gói PyInstaller .exe luôn hiển thị hoàn hảo.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap


def _canvas(size: int = 32) -> tuple[QPixmap, QPainter]:
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.TextAntialiasing, True)
    return pm, p


def _draw_arrow(p: QPainter, x: float, y: float, direction: str, color: str) -> None:
    p.save()
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(color))
    path = QPainterPath()
    if direction == "down":
        path.moveTo(x - 3, y - 6)
        path.lineTo(x + 3, y - 6)
        path.lineTo(x + 3, y + 1)
        path.lineTo(x + 7, y + 1)
        path.lineTo(x, y + 8)
        path.lineTo(x - 7, y + 1)
        path.lineTo(x - 3, y + 1)
    else:  # up
        path.moveTo(x, y - 8)
        path.lineTo(x + 7, y - 1)
        path.lineTo(x + 3, y - 1)
        path.lineTo(x + 3, y + 6)
        path.lineTo(x - 3, y + 6)
        path.lineTo(x - 3, y - 1)
        path.lineTo(x - 7, y - 1)
    path.closeSubpath()
    p.drawPath(path)
    p.restore()


def make_icon(name: str, size: int = 32) -> QIcon:
    """Tạo QIcon vector màu theo tên chức năng chuẩn Ronald Jack Pro."""
    pm, p = _canvas(size)
    s = float(size)

    if name in ("device", "device_add", "connect"):
        # Máy chấm công vân tay Ronald Jack
        p.setPen(QPen(QColor("#1E3A8A"), 1.5))
        p.setBrush(QColor("#2563EB"))
        p.drawRoundedRect(QRectF(4, 3, s - 8, s - 6), 4, 4)
        # Màn hình LCD
        p.setBrush(QColor("#DBEAFE"))
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(QRectF(7, 6, s - 14, 9), 2, 2)
        # Đầu đọc vân tay xanh lá sáng
        p.setBrush(QColor("#10B981"))
        p.drawRoundedRect(QRectF(7, 17, 7, 9), 2, 2)
        # Bàn phím số
        p.setBrush(QColor("#E2E8F0"))
        for row in range(3):
            for col in range(3):
                p.drawRect(QRectF(17 + col * 3, 18 + row * 3, 2, 2))
        if name == "connect":
            p.setBrush(QColor("#22C55E"))
            p.setPen(QPen(QColor("#FFFFFF"), 1.2))
            p.drawEllipse(QRectF(s - 12, s - 12, 10, 10))

    elif name == "download_att":
        # Tải dữ liệu chấm công (máy + mũi tên xanh lá đi xuống)
        p.setPen(QPen(QColor("#1E40AF"), 1.4))
        p.setBrush(QColor("#3B82F6"))
        p.drawRoundedRect(QRectF(4, 3, 18, 22), 3, 3)
        p.setBrush(QColor("#EFF6FF"))
        p.setPen(Qt.NoPen)
        p.drawRect(QRectF(7, 6, 12, 7))
        _draw_arrow(p, 22, 21, "down", "#059669")

    elif name == "download_users":
        # Tải NV từ máy về PC
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#2563EB"))
        p.drawEllipse(QRectF(7, 4, 10, 10))
        p.drawRoundedRect(QRectF(4, 15, 16, 11), 5, 5)
        _draw_arrow(p, 23, 21, "down", "#059669")

    elif name == "upload_users":
        # Đẩy NV lên máy chấm công
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#2563EB"))
        p.drawEllipse(QRectF(7, 4, 10, 10))
        p.drawRoundedRect(QRectF(4, 15, 16, 11), 5, 5)
        _draw_arrow(p, 23, 20, "up", "#EA580C")

    elif name == "adms":
        # Máy chủ Online / Đám mây ADMS
        p.setPen(QPen(QColor("#0369A1"), 1.5))
        p.setBrush(QColor("#38BDF8"))
        p.drawEllipse(QRectF(5, 10, 12, 12))
        p.drawEllipse(QRectF(11, 6, 14, 14))
        p.drawEllipse(QRectF(16, 11, 11, 11))
        p.drawRoundedRect(QRectF(7, 15, 18, 8), 3, 3)
        # Thanh server dưới
        p.setBrush(QColor("#0F172A"))
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(QRectF(6, 24, 20, 5), 2, 2)
        p.setBrush(QColor("#22C55E"))
        p.drawEllipse(QRectF(21, 25.5, 2.5, 2.5))

    elif name == "usb":
        # USB attlog.dat
        p.setPen(QPen(QColor("#475569"), 1.4))
        p.setBrush(QColor("#CBD5E1"))
        p.drawRect(QRectF(11, 3, 10, 7))
        p.setBrush(QColor("#0284C7"))
        p.drawRoundedRect(QRectF(8, 10, 16, 18), 3, 3)
        p.setBrush(QColor("#FFFFFF"))
        p.setPen(Qt.NoPen)
        p.drawRect(QRectF(13, 5, 2, 3))
        p.drawRect(QRectF(17, 5, 2, 3))
        p.drawEllipse(QRectF(14, 17, 4, 4))

    elif name == "clock":
        # Đồng bộ giờ / Ca làm việc
        p.setPen(QPen(QColor("#1D4ED8"), 2.0))
        p.setBrush(QColor("#FFFFFF"))
        p.drawEllipse(QRectF(4, 4, s - 8, s - 8))
        p.setPen(QPen(QColor("#1E293B"), 2.0))
        p.drawLine(QPointF(16, 16), QPointF(16, 9))
        p.setPen(QPen(QColor("#DC2626"), 1.8))
        p.drawLine(QPointF(16, 16), QPointF(22, 16))
        p.setBrush(QColor("#1D4ED8"))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QRectF(14.5, 14.5, 3, 3))

    elif name == "company":
        # Tòa nhà công ty
        p.setPen(QPen(QColor("#1E3A8A"), 1.3))
        p.setBrush(QColor("#3B82F6"))
        p.drawRect(QRectF(5, 5, 13, 23))
        p.setBrush(QColor("#60A5FA"))
        p.drawRect(QRectF(18, 11, 9, 17))
        p.setBrush(QColor("#FEF08A"))
        p.setPen(Qt.NoPen)
        for r in range(4):
            p.drawRect(QRectF(8, 8 + r * 4.5, 3, 2.5))
            p.drawRect(QRectF(13, 8 + r * 4.5, 3, 2.5))
        for r in range(3):
            p.drawRect(QRectF(21, 14 + r * 4.5, 3, 2.5))

    elif name == "department":
        # Sơ đồ cây phòng ban
        p.setPen(QPen(QColor("#64748B"), 1.6))
        p.drawLine(QPointF(16, 11), QPointF(16, 17))
        p.drawLine(QPointF(8, 17), QPointF(24, 17))
        p.drawLine(QPointF(8, 17), QPointF(8, 22))
        p.drawLine(QPointF(24, 17), QPointF(24, 22))
        p.setPen(QPen(QColor("#0F766E"), 1.2))
        p.setBrush(QColor("#14B8A6"))
        p.drawRoundedRect(QRectF(10, 4, 12, 7), 2, 2)
        p.setBrush(QColor("#3B82F6"))
        p.setPen(QPen(QColor("#1D4ED8"), 1.2))
        p.drawRoundedRect(QRectF(3, 21, 10, 7), 2, 2)
        p.drawRoundedRect(QRectF(19, 21, 10, 7), 2, 2)

    elif name in ("employees", "employee_add"):
        # Quản lý nhân viên
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#60A5FA"))
        p.drawEllipse(QRectF(16, 6, 8, 8))
        p.drawRoundedRect(QRectF(14, 15, 13, 10), 4, 4)
        p.setBrush(QColor("#1D4ED8"))
        p.drawEllipse(QRectF(7, 5, 10, 10))
        p.drawRoundedRect(QRectF(4, 16, 16, 11), 5, 5)
        if name == "employee_add":
            p.setBrush(QColor("#16A34A"))
            p.drawEllipse(QRectF(19, 18, 11, 11))
            p.setPen(QPen(QColor("#FFFFFF"), 2.0))
            p.drawLine(QPointF(24.5, 20.5), QPointF(24.5, 26.5))
            p.drawLine(QPointF(21.5, 23.5), QPointF(27.5, 23.5))

    elif name in ("schedule", "assign_schedule", "holiday", "leave"):
        # Lịch trình / Ngày lễ / Nghỉ phép
        p.setPen(QPen(QColor("#475569"), 1.3))
        p.setBrush(QColor("#FFFFFF"))
        p.drawRoundedRect(QRectF(4, 6, 24, 22), 3, 3)
        header_col = {
            "schedule": "#2563EB",
            "assign_schedule": "#0891B2",
            "holiday": "#DC2626",
            "leave": "#D97706",
        }[name]
        p.setBrush(QColor(header_col))
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(QRectF(4, 6, 24, 7), 3, 3)
        p.drawRect(QRectF(4, 10, 24, 3))
        p.setBrush(QColor("#CBD5E1"))
        for r in range(2):
            for c in range(4):
                p.drawRect(QRectF(7 + c * 5, 16 + r * 5, 3, 3))
        if name == "holiday":
            p.setBrush(QColor("#EF4444"))
            p.drawEllipse(QRectF(17, 17, 7, 7))
        elif name == "assign_schedule":
            p.setBrush(QColor("#059669"))
            p.drawEllipse(QRectF(18, 17, 9, 9))
            p.setPen(QPen(QColor("#FFFFFF"), 1.8))
            p.drawLine(QPointF(20.5, 21.5), QPointF(22.2, 23.5))
            p.drawLine(QPointF(22.2, 23.5), QPointF(25.2, 19.5))

    elif name == "manual_punch":
        # Chấm công bổ sung (giấy + bút)
        p.setPen(QPen(QColor("#475569"), 1.3))
        p.setBrush(QColor("#FFFFFF"))
        p.drawRoundedRect(QRectF(5, 4, 18, 24), 2, 2)
        p.setPen(QPen(QColor("#94A3B8"), 1.4))
        for y in (10, 15, 20):
            p.drawLine(QPointF(8, y), QPointF(19, y))
        p.setPen(QPen(QColor("#D97706"), 3.0))
        p.drawLine(QPointF(18, 24), QPointF(27, 12))

    elif name in ("report", "matrix", "raw_logs"):
        # Báo biểu / Bảng công
        p.setPen(QPen(QColor("#1E3A8A"), 1.3))
        p.setBrush(QColor("#FFFFFF"))
        p.drawRoundedRect(QRectF(4, 4, 24, 24), 3, 3)
        p.setBrush(QColor("#1D4ED8" if name == "report" else ("#0D9488" if name == "matrix" else "#6366F1")))
        p.setPen(Qt.NoPen)
        p.drawRect(QRectF(5, 5, 22, 6))
        p.setPen(QPen(QColor("#CBD5E1"), 1.0))
        for y in (15, 20, 25):
            p.drawLine(QPointF(5, y), QPointF(27, y))
        for x in (12, 19):
            p.drawLine(QPointF(x, 11), QPointF(x, 27))
        if name == "matrix":
            p.setBrush(QColor("#22C55E"))
            p.setPen(Qt.NoPen)
            p.drawRect(QRectF(13, 16, 5, 3))
            p.setBrush(QColor("#EF4444"))
            p.drawRect(QRectF(20, 21, 5, 3))

    elif name == "excel":
        # Biểu tượng Microsoft Excel xanh lá đặc trưng
        p.setPen(QPen(QColor("#14532D"), 1.4))
        p.setBrush(QColor("#16A34A"))
        p.drawRoundedRect(QRectF(4, 4, 24, 24), 4, 4)
        p.setPen(QColor("#FFFFFF"))
        font = QFont("Segoe UI", 14, QFont.Bold)
        p.setFont(font)
        p.drawText(QRectF(4, 4, 24, 24), Qt.AlignCenter, "X")

    elif name in ("backup", "restore", "seed"):
        # Cơ sở dữ liệu SQLite (Hình trụ database)
        col = "#2563EB" if name == "backup" else ("#D97706" if name == "restore" else "#7C3AED")
        p.setPen(QPen(QColor("#1E293B"), 1.2))
        p.setBrush(QColor(col))
        p.drawRoundedRect(QRectF(6, 8, 20, 18), 4, 4)
        p.setBrush(QColor("#93C5FD" if name == "backup" else ("#FDE68A" if name == "restore" else "#DDD6FE")))
        p.drawEllipse(QRectF(6, 4, 20, 8))

    elif name == "home":
        # Trang chủ
        p.setPen(QPen(QColor("#1E3A8A"), 1.4))
        p.setBrush(QColor("#2563EB"))
        roof = QPainterPath()
        roof.moveTo(16, 4)
        roof.lineTo(28, 15)
        roof.lineTo(4, 15)
        roof.closeSubpath()
        p.drawPath(roof)
        p.setBrush(QColor("#93C5FD"))
        p.drawRect(QRectF(8, 15, 16, 13))
        p.setBrush(QColor("#1E3A8A"))
        p.drawRect(QRectF(14, 20, 4, 8))

    elif name == "refresh":
        p.setPen(QPen(QColor("#0284C7"), 2.4))
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(6, 6, 20, 20), 30 * 16, 290 * 16)
        _draw_arrow(p, 24, 11, "down", "#0284C7")

    else:  # help / info
        p.setPen(QPen(QColor("#1D4ED8"), 1.5))
        p.setBrush(QColor("#3B82F6"))
        p.drawEllipse(QRectF(4, 4, s - 8, s - 8))
        p.setPen(QColor("#FFFFFF"))
        p.setFont(QFont("Segoe UI", 14, QFont.Bold))
        p.drawText(QRectF(4, 4, s - 8, s - 8), Qt.AlignCenter, "?")

    p.end()
    return QIcon(pm)
