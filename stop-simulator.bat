@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run install.bat first.
  pause
  exit /b 1
)
call ".venv\Scripts\activate.bat"
set "PYTHONUTF8=1"
set "MEUC_SIMULATOR=1"
python manage.py stop
if errorlevel 1 (
  echo NVR Watch command failed. Check the message above.
  if not defined MEUC_UNATTENDED pause
  exit /b 1
)
