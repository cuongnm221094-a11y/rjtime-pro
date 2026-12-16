@echo off
chcp 65001 >nul
title RJTime Pro - Khoi chay phan mem cham cong
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [1/2] Dang tao moi truong Python ao...
    python -m venv .venv
    if errorlevel 1 (
        echo LOI: Khong tim thay Python 3.10+ tren Windows. Vui long cai dat Python tai https://www.python.org/
        pause
        exit /b 1
    )
    echo [2/2] Dang cai dat thu vien PySide6, pyzk, openpyxl...
    .venv\Scripts\pip.exe install --upgrade pip
    .venv\Scripts\pip.exe install -r requirements.txt
)

echo Dang khoi dong RJTime Pro...
start "" ".venv\Scripts\pythonw.exe" main.py
