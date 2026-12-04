@echo off
chcp 65001 >nul
cd /d "%~dp0"

set "PY=%CD%\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"

"%PY%" -m app.launcher --mode stop --port 8000
exit /b %ERRORLEVEL%
