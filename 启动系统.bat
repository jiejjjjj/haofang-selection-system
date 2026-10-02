@echo off
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python not found. Please install Python 3.10+ from python.org
    echo         and check "Add python.exe to PATH" during installation.
    pause
    exit /b 1
)
echo Starting HaoFang system, browser will open at http://127.0.0.1:8760 ...
echo Close this window or press Ctrl+C to stop the server.
python main.py
pause
