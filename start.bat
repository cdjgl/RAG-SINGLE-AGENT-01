@echo off
chcp 65001 >nul
cd /d "%~dp0"

set "PY=%CD%\.venv\Scripts\python.exe"
if not exist "%PY%" (
    echo Virtual environment not found. Running bootstrap...
    powershell -NoProfile -ExecutionPolicy Bypass -File "%CD%\scripts\bootstrap.ps1"
    if errorlevel 1 exit /b 1
)

"%PY%" -m app.launcher --mode server --port 8000
exit /b %ERRORLEVEL%
