@echo off
chcp 65001 >nul
title RJTime Pro - Dong goi file Windows .exe
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Dang tao moi truong ao va cai dat thu vien...
    python -m venv .venv
    .venv\Scripts\pip.exe install --upgrade pip
    .venv\Scripts\pip.exe install -r requirements.txt
)

echo Dang cai dat PyInstaller...
.venv\Scripts\pip.exe install pyinstaller

echo Dang dong goi RJTimePro.exe (khong hien cua so den)...
.venv\Scripts\pyinstaller.exe ^
    --noconfirm ^
    --clean ^
    --windowed ^
    --name "RJTimePro" ^
    --collect-all zk ^
    --hidden-import openpyxl ^
    main.py

echo.
echo ============================================================
echo DONG GOI THANH CONG!
echo File thuc thi nam tai: dist\RJTimePro\RJTimePro.exe
echo ============================================================
pause
