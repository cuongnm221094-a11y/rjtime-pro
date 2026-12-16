"""Các trang chức năng của giao diện Desktop RJTime Pro."""

from .attendance_page import AttendancePage
from .dashboard_page import DashboardPage
from .devices_page import DevicesPage
from .employees_page import EmployeesPage
from .reports_page import ReportsPage
from .shifts_page import ShiftsPage

__all__ = [
    "AttendancePage",
    "DashboardPage",
    "DevicesPage",
    "EmployeesPage",
    "ReportsPage",
    "ShiftsPage",
]
