@echo off
chcp 65001 >nul
title TIOKhor backend :8000
cd /d "%~dp0backend"

if exist ".venv\installed.ok" goto :run

echo ============================================================
echo  First run on this computer: installing packages, about 5-15 minutes (torch is big).
echo  This happens only once. Next starts are instant.
echo ============================================================
if exist ".venv" rmdir /s /q ".venv"
python -m venv .venv || goto :err
.venv\Scripts\python -m pip install --disable-pip-version-check -r requirements.txt || goto :err
echo ok> ".venv\installed.ok"
echo.
echo Setup finished.
echo.

:run
echo API: http://localhost:8000   docs: http://localhost:8000/docs
.venv\Scripts\python -m uvicorn main:app --port 8000
pause
exit /b

:err
echo.
echo SETUP FAILED: check that Python 3.11+ is installed (with "Add to PATH") and there is internet.
echo Just run this file again to retry.
pause
